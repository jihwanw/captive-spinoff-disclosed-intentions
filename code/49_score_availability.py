#!/usr/bin/env python3
"""49_score_availability.py — why some filings have no two-model signal, by period and by protection-block group (focused review r4, MUST-FIX 4).

The language models read only filings with a resolved outcome label and a fetched text (code/04_llm_judge.py, docstring and
load rule), so a filing without a signal is one whose outcome could not be labelled when the models ran: too recent for a report to
show the outcome, a new company that could not be traced in the parent's later reports ("unmatched"), or an outcome outside the
disposed/retained classes (merged back, liquidated, unresolved). This script counts, for the 2017+ captive filings of the protection-
block file (data/processed/protection_block_20261128.csv; outcomes from data/processed/carveout_disposal_tracking_v4.json), how many
have a signal and, for those without one, the outcome category that excluded them, by period (before/after 1 October 2022) and, after
the reform, by the exclusive protection-block group used in Table 9, Panel B (binding / soft only / payout only / none or no block).

PRE-REGISTERED EXPECTATIONS (2026-11-27, written before the run; outside = bug first):
  (1) post-reform: 66 filings, 44 with a signal (the counts the manuscript prints);
  (2) every post-reform filing without a signal has an unresolved or non-classifiable outcome in the tracking file (too_recent,
      unmatched, merged_back_into_parent, liquidated, majority_disposed_or_dropped) — none is a resolved disposed/retained case that
      the models simply did not read;
  (3) "too recent" is the largest reason after the reform (at least half of the 22);
  (4) by group: binding 8 of 10, soft only 21 of 25, none-or-no-block 13 of 29 scored (Table 9, Panel B);
      [2026-11-28: after code/33's classifier correction two filings moved from none to soft only (8/10, 23/27, 11/27); the original check is kept and fails by construction, and a second check compares the counts with the regenerated macros]
  (5) before the reform (2017-01 to 2022-09) the share with a signal exceeds 85 percent, since those filings are old enough to be labelled.
Outputs: results/score_availability_mde.json
"""
import os, json, datetime as dt, pandas as pd

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
     "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(),
     "rule": "a two-model signal exists only for filings with a resolved outcome label and a fetched text at the time of the model runs (code/04_llm_judge.py)"}
pb = pd.read_csv(f"{P}/data/processed/protection_block_20261128.csv", dtype={"rcept_no": str})
v4 = {r["rcept_no"]: r for r in json.load(open(f"{P}/data/processed/carveout_disposal_tracking_v4.json", encoding="utf-8"))}
pb["outcome"] = pb.rcept_no.map(lambda k: (v4.get(k) or {}).get("outcome"))
pb["label_source"] = pb.rcept_no.map(lambda k: (v4.get(k) or {}).get("label_source"))
RESOLVED = {"ipo_listed", "majority_disposed", "partial_sale", "retained_100"}
bind = (pb.c_charter_vote == 1) | (pb.c_no_listing_horizon == 1); soft = (pb.c_unlisted_soft == 1) & ~bind
pay = (pb.strength == 1) & (pb.c_unlisted_soft == 0) & (pb.c_payout_policy == 1); none = pb.strength == 0
pb["group"] = "none or no block"; pb.loc[pay, "group"] = "payout only"; pb.loc[soft, "group"] = "soft only"; pb.loc[bind, "group"] = "binding"

def block(d):
    miss = d[d.S.isna()]
    return {"n": int(len(d)), "with_signal": int(d.S.notna().sum()), "share_with_signal": round(float(d.S.notna().mean()), 3),
            "without_signal_by_outcome": {str(k): int(v) for k, v in miss.outcome.fillna("not in tracking").value_counts().items()},
            "without_signal_resolved_outcome": int(miss.outcome.isin(RESOLVED).sum())}

R["by_period"] = {"pre_2017_to_2022_09": block(pb[pb.post == 0]), "post_2022_10_onward": block(pb[pb.post == 1])}
import re as _re
NUM = {m.group(1): float(m.group(2)) for m in _re.finditer(r"\\newcommand\{\\(Prot[A-Za-z]+)\}\{([0-9.]+)\}", open(f"{P}/paper/tables/numbers.tex", encoding="utf-8").read())}
R["post_by_group"] = {g: block(pb[(pb.post == 1) & (pb.group == g)]) for g in ("binding", "soft only", "payout only", "none or no block")}
post = R["by_period"]["post_2022_10_onward"]; miss_post = post["without_signal_by_outcome"]
R["expectation_check"] = {
    "post_66_and_44": bool(post["n"] == 66 and post["with_signal"] == 44),
    "no_unscored_post_filing_has_a_resolved_outcome": bool(post["without_signal_resolved_outcome"] == 0),
    "too_recent_at_least_half_of_unscored_post": bool(miss_post.get("too_recent", 0) >= 0.5 * (post["n"] - post["with_signal"])),
    "groups_8of10_21of25_13of29 (2026-11-27 expectation; after the 2026-11-28 classifier correction of code/33 the groups are 8 of 10, 23 of 27, 11 of 27 — see groups_after_correction)": bool(R["post_by_group"]["binding"]["with_signal"] == 8 and R["post_by_group"]["binding"]["n"] == 10 and R["post_by_group"]["soft only"]["with_signal"] == 21 and R["post_by_group"]["soft only"]["n"] == 25 and R["post_by_group"]["none or no block"]["with_signal"] == 13 and R["post_by_group"]["none or no block"]["n"] == 29),
    "pre_share_above_0.85": bool(R["by_period"]["pre_2017_to_2022_09"]["share_with_signal"] > 0.85),
    "groups_after_correction (2026-11-28): the scored counts equal the ProtBindNS / ProtSoftOnlyNS / ProtNoneXNS macros and the totals the ProtBindN / ProtSoftOnlyN / ProtNoneXN macros": bool(all(
        R["post_by_group"][g]["with_signal"] == NUM[f"Prot{m}NS"] and R["post_by_group"][g]["n"] == NUM[f"Prot{m}N"] for g, m in (("binding", "Bind"), ("soft only", "SoftOnly"), ("none or no block", "NoneX")))),
}
R["n_pass"] = int(sum(R["expectation_check"].values())); R["n_checks"] = len(R["expectation_check"])
out = f"{P}/results/score_availability_mde.json"; json.dump(R, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: R[k] for k in ("by_period", "post_by_group", "expectation_check")}, indent=1, ensure_ascii=False)); print(f"{R['n_pass']}/{R['n_checks']} checks pass -> {out}")
