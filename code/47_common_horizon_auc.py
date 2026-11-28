#!/usr/bin/env python3
"""47_common_horizon_auc.py — discrimination of the disposal signal at a common forecast horizon (focused review r2, MUST-FIX 3).

Why: the binary labels of the legibility ladder (Table 6, Panel A) record whether a disposal was observed during a follow-up that
runs from one to six fiscal years, so the pooled AUC is discrimination of disposal within heterogeneous follow-up, not at a fixed
horizon. The reviewer asked for a common-horizon or censoring-adjusted evaluation. Here, for each horizon h in report years after
the division (0 = the division fiscal year, as in code/28), a division counts as
  positive  if its first change is shown by report year h (event with T <= h);
  negative  if no change is shown by report year h AND the subsidiary is observed at least through report year h
            (censored with T >= h, or an event with T > h);
and divisions censored before h without an event are dropped (their status at h is unknown). The AUC of the two-model signal S
for positives against negatives is reported with a stratified bootstrap 95 percent interval (2,000 resamples), together with
the sample sizes and the share disposed by h. Sample A of code/28 (annual-report-labelled events, 484 divisions, 324 events).

PRE-REGISTERED EXPECTATIONS (2026-11-27, written before the run; outside = bug first):
  (1) identity: AUC of S for early events (T <= 1) against all censored divisions on sample A equals the value in
      results/cox_time_to_disposal_20261110.json control_identity_early_auc (0.793) within 0.002;
  (2) h = 1: AUC in [0.74, 0.84] (the published early-vs-late-or-never AUC on the return sample is 0.779);
  (3) h = 2 and h = 3: AUC in [0.70, 0.84], each within 0.06 of the h = 1 value (adding the year-2 and year-3 disposals to the
      positives and removing them from the negatives should move the AUC little);
  (4) n falls with h (divisions censored before h are dropped) and the share disposed by h rises with h;
  (5) every bootstrap interval has a lower bound above 0.60.
Outputs: results/common_horizon_auc_mde.json
"""
import os, json, datetime as dt, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
     "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(),
     "definition": "T = report years from the division fiscal year to the first report showing the subsidiary sold, listed or diluted (0 = the division year); "
                   "positive at h: event with T <= h; negative at h: no event by h and observed through h (censored T >= h or event T > h); unknown at h dropped.",
     "source": "sample A of code/28_cox_time_to_disposal.py (annual-report-labelled events); signal S as in code/15"}

# ---- reuse the event table and sample builder of code/28 without running its models
src = open(f"{P}/code/28_cox_time_to_disposal.py", encoding="utf-8").read()
head = src.split("\ndef covariates(")[0]
ns = {"__file__": f"{P}/code/28_cox_time_to_disposal.py", "__name__": "cox_sample"}
exec(compile(head, "28_head", "exec"), ns)
dA = ns["build"]("A")
R["sample_A"] = {"n": int(len(dA)), "events": int(dA.event.sum())}

# ---- identity control (same definition as code/28)
early = dA[(dA.event == 1) & (dA["T"] <= 1)]; never = dA[dA.event == 0]
auc_id = float(roc_auc_score(np.r_[np.ones(len(early)), np.zeros(len(never))], np.r_[early.S.values, never.S.values]))
ref = json.load(open(f"{P}/results/cox_time_to_disposal_20261110.json"))["control_identity_early_auc"]
R["identity_control"] = {"auc": round(auc_id, 3), "n_early": int(len(early)), "n_never": int(len(never)), "reference": ref, "within_0.002": bool(abs(auc_id - ref["auc"]) <= 0.002)}

# ---- common-horizon AUC
rng = np.random.default_rng(20261127)
def boot_auc(y, s, B=2000):
    pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]; out = np.empty(B)
    for b in range(B):
        ip, ineg = rng.choice(pos, len(pos)), rng.choice(neg, len(neg))
        out[b] = roc_auc_score(np.r_[np.ones(len(ip)), np.zeros(len(ineg))], np.r_[s[ip], s[ineg]])
    return out

R["by_horizon"] = {}
for h in (1, 2, 3):
    pos = dA[(dA.event == 1) & (dA["T"] <= h)]
    neg = dA[((dA.event == 0) & (dA["T"] >= h)) | ((dA.event == 1) & (dA["T"] > h))]
    unknown = len(dA) - len(pos) - len(neg)
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]; s = np.r_[pos.S.values, neg.S.values]
    auc = float(roc_auc_score(y, s)); bb = boot_auc(y, s)
    R["by_horizon"][str(h)] = {"n": int(len(y)), "n_disposed_by_h": int(len(pos)), "n_retained_through_h": int(len(neg)), "n_unknown_dropped": int(unknown),
                               "share_disposed_by_h": round(float(len(pos) / len(y)), 3), "auc": round(auc, 3),
                               "boot_ci95": [round(float(np.quantile(bb, 0.025)), 3), round(float(np.quantile(bb, 0.975)), 3)], "draws": 2000, "seed": 20261127}

# ---- expectation checks
H = R["by_horizon"]
R["expectation_check"] = {
    "identity_within_0.002": R["identity_control"]["within_0.002"],
    "h1_in_0.74_0.84": bool(0.74 <= H["1"]["auc"] <= 0.84),
    "h2_in_0.70_0.84_and_within_0.06_of_h1": bool(0.70 <= H["2"]["auc"] <= 0.84 and abs(H["2"]["auc"] - H["1"]["auc"]) <= 0.06),
    "h3_in_0.70_0.84_and_within_0.06_of_h1": bool(0.70 <= H["3"]["auc"] <= 0.84 and abs(H["3"]["auc"] - H["1"]["auc"]) <= 0.06),
    "n_falls_with_h": bool(H["1"]["n"] >= H["2"]["n"] >= H["3"]["n"]),
    "share_rises_with_h": bool(H["1"]["share_disposed_by_h"] <= H["2"]["share_disposed_by_h"] <= H["3"]["share_disposed_by_h"]),
    "all_ci_lower_above_0.60": bool(all(H[k]["boot_ci95"][0] > 0.60 for k in H)),
}
R["n_pass"] = int(sum(R["expectation_check"].values())); R["n_checks"] = len(R["expectation_check"])
out = f"{P}/results/common_horizon_auc_mde.json"
json.dump(R, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({"identity": R["identity_control"], "by_horizon": R["by_horizon"], "checks": R["expectation_check"]}, indent=1))
print(f"{R['n_pass']}/{R['n_checks']} checks pass -> {out}")
