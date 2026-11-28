#!/usr/bin/env python3
"""46_protection_exclusive_groups_bootstrap.py — H4c on one grouping (MDE focused review r1, MUST-FIX 7).

The published H4c contrasts use the mutually exclusive, route-consistent groups of the model's message space (code/make_tables_jifma.py,
Panel B of the reform table): binding (charter clause or stated no-listing horizon), soft "remain unlisted" statement only, payout policy
only, none (recital of the form). The wild bootstrap of code/40 (spec D) was run on the strength-index grouping instead (strength 1 =
soft or payout vs strength 0), so Table 5 mixed two groupings. This script runs the signal contrasts of H4c on the exclusive groups with
the same wild bootstrap-t (B = 9,999, Rademacher by observation, null imposed), reports the analytic s.e., the MDE (2.8 x s.e.) and the
Fisher test on labelled disposals for each contrast:
  soft_vs_none      S(soft only) - S(recital)            H4c second inequality (predicted < 0)
  binding_vs_soft   S(binding) - S(soft only)            H4c first inequality  (predicted < 0)
  binding_vs_none   S(binding) - S(recital)              implied by both
Identity: the group means and counts must equal the macros of make_tables_jifma (ProtSoftOnlyMeanS 0.43 / 21, ProtNoneXMeanS 0.66 / 13,
ProtBindMeanS 0.48 / 8) and the Mann-Whitney p-values must reproduce (.023 soft vs none; .549 binding vs soft).

Pre-registered expectations (written 2026-11-27 before the first run; outside = check for a bug first):
  soft_vs_none    coefficient in [-0.30, -0.15]; wild p in [0.005, 0.10] (strength-index version gave -0.221, p .019)
  binding_vs_soft coefficient in [-0.10, +0.15] (point estimates were reversed: 0.48 vs 0.43); wild p > 0.20
  binding_vs_none coefficient in [-0.30, -0.05]; wild p in [0.02, 0.40]
  MDE (2.8 x s.e.) for binding_vs_soft in [0.20, 0.40] in units of S
Added 2026-11-28 12:08 KST (focused review r10 set-up; written before the run): the 'none' group is every post-reform filing with no
ownership undertaking and no payout policy — recitals of the form, disclosed sale plans, disclosure/consultation commitments, the appraisal
right alone, and filings without a block. One scored filing in it (20250318001189, S 0.97) announces a sale in the block; the 2026-11-10
sale_plan pattern had missed it ("매각 할 예정" with a space; code/33 corrected the same day as this note). Sensitivity contrast:
  soft_vs_none_excl_sale_plan   S(soft only) - S(none without the sale-plan filings)   expected coefficient in [-0.25, -0.12]
  (removing one 0.97 from a group of 13 lowers its mean by about 0.03, so the gap should move from -0.221 toward about -0.19); wild p in [0.005, 0.15].
  Note added 12:20 KST after the classifier correction of code/33 (longest block, form-change prefix stripped, 양도): the none group now holds
  two scored sale-plan filings (0.97 and 0.985) among 11, and the soft group 23; the sensitivity removes both. Ranges above left as written.
Output: results/protection_exclusive_mde.json
"""
import json, re, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "code/40_wild_cluster_bootstrap.py").read_text(encoding="utf-8")
ns = {"__file__": str(ROOT / "code/40_wild_cluster_bootstrap.py"), "__name__": "wild40"}
exec(compile(src.split("\ndef run()")[0], "wild40_head", "exec"), ns)      # ols, cr1_se, hc1_se, wild_boot_t, design_from_frame, B, WEBB
wild_boot_t, design_from_frame, B = ns["wild_boot_t"], ns["design_from_frame"], ns["B"]

R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("Pre-registered expectations")[1].split("Output:")[0].strip(), "B": B}
pb = pd.read_csv(ROOT / "data/processed/protection_block_20261128.csv", dtype={"rcept_no": str}); pb = pb[pb.post == 1].copy()
bind = (pb.c_charter_vote == 1) | (pb.c_no_listing_horizon == 1); soft = (pb.c_unlisted_soft == 1) & ~bind
pay = (pb.strength == 1) & (pb.c_unlisted_soft == 0) & (pb.c_payout_policy == 1); none = pb.strength == 0
assert int(bind.sum() + soft.sum() + pay.sum() + none.sum()) == len(pb)
pb["grp"] = np.select([bind, soft, pay, none], ["binding", "soft_only", "payout_only", "none"], default="?"); assert (pb.grp != "?").all()
R["groups"] = {g: {"n": int((pb.grp == g).sum()), "n_S": int(pb[pb.grp == g].S.notna().sum()), "mean_S": (round(float(pb[pb.grp == g].S.mean()), 4) if pb[pb.grp == g].S.notna().any() else None),
                   "n_labelled": int(pb[pb.grp == g].disposed.notna().sum()), "disposed_share": (round(float(pb[pb.grp == g].disposed.mean()), 4) if pb[pb.grp == g].disposed.notna().any() else None)} for g in ("binding", "soft_only", "payout_only", "none")}

def contrast(a, b, seed):
    d = pb[pb.grp.isin([a, b]) & pb.S.notna()].copy(); d["ind"] = (d.grp == a).astype(float)
    X, names = design_from_frame(d, ["ind"], year_fe=False); y = d.S.values.astype(float)
    w = wild_boot_t(X, y, names.index("ind"), None, seed=seed)
    sa, sb = d[d.grp == a].S, d[d.grp == b].S
    la, lb = pb[(pb.grp == a)].disposed.dropna(), pb[(pb.grp == b)].disposed.dropna()
    fisher = float(stats.fisher_exact([[int(la.sum()), int(len(la) - la.sum())], [int(lb.sum()), int(len(lb) - lb.sum())]])[1]) if len(la) and len(lb) else None
    return {"n": int(len(d)), "n_a": int((d.grp == a).sum()), "n_b": int((d.grp == b).sum()), "gap_mean_S": round(float(sa.mean() - sb.mean()), 4), **w,
            "mde_2p8_se": round(2.8 * w["se_analytic"], 4), "mannwhitney_p": float(stats.mannwhitneyu(sa, sb, alternative="two-sided").pvalue),
            "disposed_a": round(float(la.mean()), 4) if len(la) else None, "disposed_b": round(float(lb.mean()), 4) if len(lb) else None, "n_lab_a": int(len(la)), "n_lab_b": int(len(lb)), "fisher_p": fisher}
R["contrasts"] = {"soft_vs_none": contrast("soft_only", "none", 11), "binding_vs_soft": contrast("binding", "soft_only", 12), "binding_vs_none": contrast("binding", "none", 13)}
# 2026-11-28 sensitivity: the none group without the filings whose block discloses a sale plan (c_sale_plan == 1)
_pb_full = pb.copy(); pb = pb[~((pb.grp == "none") & (pb.c_sale_plan == 1))].copy()
R["contrasts"]["soft_vs_none_excl_sale_plan"] = contrast("soft_only", "none", 14); R["contrasts"]["soft_vs_none_excl_sale_plan"]["n_sale_plan_removed"] = int(((_pb_full.grp == "none") & (_pb_full.c_sale_plan == 1)).sum()); R["contrasts"]["soft_vs_none_excl_sale_plan"]["n_sale_plan_removed_scored"] = int(((_pb_full.grp == "none") & (_pb_full.c_sale_plan == 1) & _pb_full.S.notna()).sum())
pb = _pb_full
for k, v in R["contrasts"].items(): print(k, "gap", v["gap_mean_S"], "se", round(v["se_analytic"], 4), "p_wild", v["p_wild"], "MW", round(v["mannwhitney_p"], 3), "Fisher", (round(v["fisher_p"], 3) if v["fisher_p"] is not None else None), "MDE", v["mde_2p8_se"], flush=True)

c = R["contrasts"]; g = R["groups"]
# 2026-11-28: the identity constants are read from the generated macro file instead of being retyped here (the 2026-11-10 classification was corrected the same day; see code/33)
NUM = {m.group(1): float(m.group(2)) for m in re.finditer(r"\\newcommand\{\\(Prot[A-Za-z]+)\}\{([0-9.]+)\}", (ROOT / "paper/tables/numbers.tex").read_text())}
checks = [
 {"check": "identity: group means and counts match make_tables_jifma macros (ProtSoftOnlyMeanS/NS, ProtNoneXMeanS/NS, ProtBindMeanS/NS read from numbers.tex)", "pass": round(g["soft_only"]["mean_S"], 2) == NUM["ProtSoftOnlyMeanS"] and g["soft_only"]["n_S"] == NUM["ProtSoftOnlyNS"] and round(g["none"]["mean_S"], 2) == NUM["ProtNoneXMeanS"] and g["none"]["n_S"] == NUM["ProtNoneXNS"] and round(g["binding"]["mean_S"], 2) == NUM["ProtBindMeanS"] and g["binding"]["n_S"] == NUM["ProtBindNS"], "detail": {k: [g[k]["mean_S"], g[k]["n_S"]] for k in ("soft_only", "none", "binding")}},
 {"check": "identity: Mann-Whitney p reproduces the ProtSoftNoneMWP and ProtBindSoftMWP macros", "pass": round(c["soft_vs_none"]["mannwhitney_p"], 3) == NUM["ProtSoftNoneMWP"] and round(c["binding_vs_soft"]["mannwhitney_p"], 3) == NUM["ProtBindSoftMWP"], "detail": [c["soft_vs_none"]["mannwhitney_p"], c["binding_vs_soft"]["mannwhitney_p"]]},
 {"check": "identity: coefficient equals the mean gap", "pass": all(abs(v["coef"] - v["gap_mean_S"]) < 1e-3 for v in c.values()), "detail": {k: [v["coef"], v["gap_mean_S"]] for k, v in c.items()}},
 {"check": "soft_vs_none coef in [-0.30, -0.15], wild p in [0.005, 0.10]", "pass": -0.30 <= c["soft_vs_none"]["coef"] <= -0.15 and 0.005 <= c["soft_vs_none"]["p_wild"] <= 0.10, "detail": [c["soft_vs_none"]["coef"], c["soft_vs_none"]["p_wild"]]},
 {"check": "binding_vs_soft coef in [-0.10, 0.15], wild p > 0.20", "pass": -0.10 <= c["binding_vs_soft"]["coef"] <= 0.15 and c["binding_vs_soft"]["p_wild"] > 0.20, "detail": [c["binding_vs_soft"]["coef"], c["binding_vs_soft"]["p_wild"]]},
 {"check": "binding_vs_none coef in [-0.30, -0.05], wild p in [0.02, 0.40]", "pass": -0.30 <= c["binding_vs_none"]["coef"] <= -0.05 and 0.02 <= c["binding_vs_none"]["p_wild"] <= 0.40, "detail": [c["binding_vs_none"]["coef"], c["binding_vs_none"]["p_wild"]]},
 {"check": "MDE binding_vs_soft in [0.20, 0.40]", "pass": 0.20 <= c["binding_vs_soft"]["mde_2p8_se"] <= 0.40, "detail": c["binding_vs_soft"]["mde_2p8_se"]},
 {"check": "sensitivity (2026-11-28): soft_vs_none without sale-plan filings, coef in [-0.25, -0.12], wild p in [0.005, 0.15]", "pass": -0.25 <= c["soft_vs_none_excl_sale_plan"]["coef"] <= -0.12 and 0.005 <= c["soft_vs_none_excl_sale_plan"]["p_wild"] <= 0.15, "detail": [c["soft_vs_none_excl_sale_plan"]["coef"], c["soft_vs_none_excl_sale_plan"]["p_wild"], c["soft_vs_none_excl_sale_plan"]["n_sale_plan_removed_scored"]]},
]
R["checks"] = checks; R["n_pass"] = sum(x["pass"] for x in checks); R["n_checks"] = len(checks)
out = ROOT / "results/protection_exclusive_mde.json"; out.write_text(json.dumps(R, indent=1, ensure_ascii=False))
print(f"checks {R['n_pass']}/{R['n_checks']} -> {out}")
for x in checks: print(("PASS " if x["pass"] else "FAIL ") + x["check"], x["detail"])
