#!/usr/bin/env python3
"""38_auc_by_horizon_bootstrap.py — H1's timing clause with an interval (JIFMA review round 3, MUST-FIX 6, 2026-11-15/16).

The manuscript quoted two AUCs from results/bhar_controls_20261025.json (code/19): "early_vs_never" 0.780 and "late_vs_never" 0.708, and
graded the gap "difference in discrimination" without an interval. Reading code/19 (lines 75 and 115-118) shows that the key named
"early_vs_never" is in fact early (first change in the division's fiscal year or the next, timing early_le1y) against ALL other divisions
with a known timing (retained AND disposed two or more fiscal years later): the indicator maps late_ge2y to 0, and the entry equals
"early_vs_late_or_never" (same n 412, same AUC). The text's "against the retained" was therefore wrong for 0.780. This script computes,
on the same sample (listed parents in the return-controls event file with a signal and a recorded timing):
  (1) AUC early vs late-or-never  — identity check, must reproduce 0.780 (n 412);
  (2) AUC late vs never           — identity check, must reproduce 0.708 (n 216);
  (3) AUC early vs never          — the comparison the text should quote beside (2), same negatives;
  (4) the difference (3) - (2) with a bootstrap 95% percentile interval (divisions resampled with replacement, 4,000 draws, seed 20261116;
      both AUCs recomputed on each draw, so the shared negatives are handled);
  (5) AUC early vs late           — does the signal separate the two disposal horizons directly.
Timing rule: code/18 timing(): lag = first_change_fy - division_year; early_le1y if lag <= 1, late_ge2y otherwise; never = retained_100.
Pre-registered expectations (2026-11-16, before running): (1) = 0.780 and (2) = 0.708 exactly; (3) in [0.78, 0.88] (removing the late
disposals from the negatives, which the signal partly ranks high, should raise it); difference (4) between +0.05 and +0.15 with a 95%
interval whose lower bound is above 0 given n_early 196, n_late 71, n_never 145; (5) above 0.5. If the interval covers 0 the ledger
grade becomes "direction only".
Outputs: results/auc_by_horizon_<stamp>.json
"""
import os, json, datetime as dt, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); STAMP = os.environ.get("RUN_STAMP", dt.date.today().strftime("%Y%m%d"))
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("Pre-registered expectations")[1].split("Outputs:")[0].strip(),
     "source": "data/processed/bhar_controls_events_20261025.csv (code/19); timing from code/18 timing()"}
co = pd.read_csv(f"{P}/data/processed/bhar_controls_events_20261025.csv", dtype={"rcept_no": str})
d = co.dropna(subset=["p_llm"]); d = d[d.timing.isin(["early_le1y", "late_ge2y", "never"])].copy()
R["sample"] = {"n": int(len(d)), "by_timing": d.timing.value_counts().to_dict()}
def auc(df, pos, neg):
    s = df[df.timing.isin(pos + neg)]; return float(roc_auc_score(s.timing.isin(pos).astype(int), s.p_llm)), int(len(s))
a_e_ln, n_e_ln = auc(d, ["early_le1y"], ["late_ge2y", "never"]); a_l_n, n_l_n = auc(d, ["late_ge2y"], ["never"]); a_e_n, n_e_n = auc(d, ["early_le1y"], ["never"]); a_e_l, n_e_l = auc(d, ["early_le1y"], ["late_ge2y"])
ref = json.load(open(f"{P}/results/bhar_controls_20261025.json"))["score_predicts_early_disposal"]
# tolerance 0.0015: the in-memory run of code/19 and the CSV round trip differ in a few floating-point ties (e.g. 0.5549999999999999 vs 0.555), which moves
# an AUC by about 0.5 / (n_pos * n_neg) per pair; observed 0.77947 here against 0.780 (rounded) in the JSON, late vs never identical at 3 decimals.
R["identity_control"] = {"early_vs_late_or_never": {"auc_raw": round(a_e_ln, 5), "n": n_e_ln, "reference_key_early_vs_never": ref["early_vs_never"], "within_0.0015": bool(abs(a_e_ln - ref["early_vs_never"]["auc"]) <= 0.0015 and n_e_ln == ref["early_vs_never"]["n"])},
                         "late_vs_never": {"auc_raw": round(a_l_n, 5), "n": n_l_n, "reference": ref["late_vs_never"], "within_0.0015": bool(abs(a_l_n - ref["late_vs_never"]["auc"]) <= 0.0015 and n_l_n == ref["late_vs_never"]["n"])}}
assert R["identity_control"]["early_vs_late_or_never"]["within_0.0015"] and R["identity_control"]["late_vs_never"]["within_0.0015"], R["identity_control"]
rng = np.random.default_rng(20261116); B = 4000; diffs = []; e_n = []; l_n = []
idx = np.arange(len(d)); tim = d.timing.values; sc = d.p_llm.values
for _ in range(B):
    b = rng.choice(idx, size=len(idx), replace=True); t = tim[b]; s = sc[b]
    me = t == "early_le1y"; ml = t == "late_ge2y"; mn = t == "never"
    if me.sum() == 0 or ml.sum() == 0 or mn.sum() == 0: continue
    ae = roc_auc_score(np.r_[np.ones(me.sum()), np.zeros(mn.sum())], np.r_[s[me], s[mn]]); al = roc_auc_score(np.r_[np.ones(ml.sum()), np.zeros(mn.sum())], np.r_[s[ml], s[mn]])
    diffs.append(ae - al); e_n.append(ae); l_n.append(al)
diffs = np.array(diffs)
R["auc"] = {"early_vs_never": {"auc": round(a_e_n, 3), "n": n_e_n, "n_pos": int((d.timing == "early_le1y").sum()), "n_neg": int((d.timing == "never").sum()), "boot_ci95": [round(float(np.percentile(e_n, 2.5)), 3), round(float(np.percentile(e_n, 97.5)), 3)]},
            "late_vs_never": {"auc": round(a_l_n, 3), "n": n_l_n, "n_pos": int((d.timing == "late_ge2y").sum()), "n_neg": int((d.timing == "never").sum()), "boot_ci95": [round(float(np.percentile(l_n, 2.5)), 3), round(float(np.percentile(l_n, 97.5)), 3)]},
            "early_vs_late_or_never": {"auc": round(a_e_ln, 3), "n": n_e_ln}, "early_vs_late": {"auc": round(a_e_l, 3), "n": n_e_l},
            "difference_early_minus_late_vs_never": {"point": round(a_e_n - a_l_n, 3), "boot_mean": round(float(diffs.mean()), 3), "boot_ci95": [round(float(np.percentile(diffs, 2.5)), 3), round(float(np.percentile(diffs, 97.5)), 3)], "share_le_0": round(float((diffs <= 0).mean()), 4), "draws": int(len(diffs)), "seed": 20261116}}
dd = R["auc"]["difference_early_minus_late_vs_never"]
R["expectation_check"] = {"identity_both_within_0.0015": True, "early_vs_never_in_0.78_0.88": bool(0.78 <= a_e_n <= 0.88), "difference_in_0.05_0.15": bool(0.05 <= dd["point"] <= 0.15), "ci_lower_above_0": bool(dd["boot_ci95"][0] > 0), "early_vs_late_above_0.5": bool(a_e_l > 0.5)}
print(json.dumps({k: R[k] for k in ("sample", "identity_control", "auc", "expectation_check")}, indent=1))
json.dump(R, open(f"{P}/results/auc_by_horizon_{STAMP}.json", "w"), ensure_ascii=False, indent=1, default=str)
print("wrote", f"results/auc_by_horizon_{STAMP}.json")
