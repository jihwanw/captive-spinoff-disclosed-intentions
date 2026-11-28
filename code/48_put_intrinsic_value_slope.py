#!/usr/bin/env python3
"""48_put_intrinsic_value_slope.py — H4b: the announcement return on the put's intrinsic value max(m, 0) (focused review r3, MUST-FIX 2).

Why: the imposed pricing rule of Section 3.5 (and the simulation, code/44) puts a term in the put's intrinsic value max(m_i, 0) into the
announcement return, while Table 9, Panel C, regresses the CAR linearly on m_i over a sample of which about 40 percent is out of the money.
Here the same sample and controls as the linear test (results/equity_did_appraisal_put_20261114b.json,
appraisal.car3_on_moneyness_post_captive_stated_ctrl_prereturns; per-event file data/processed/division_announcement_cars_20261114b.csv)
are used to estimate (a) the slope on max(m, 0) and (b) a piecewise fit with separate slopes out of and in the money, each with the
one-week and one-month pre-announcement returns as controls and HC1 errors, for the three-day and the 21-day windows.

PRE-REGISTERED EXPECTATIONS (2026-11-27, written before the run; outside = bug first):
  (1) identity: the linear three-day slope with controls on the reconstructed sample equals the JSON value (0.5895, n 33) within 1e-3, and
      the 21-day one equals 0.4472 (n 25) within 1e-3;
  (2) the three-day slope on max(m, 0) is positive and lies in [0, 2.5] (CAR and m both in decimals; the linear slope is 0.59);
  (3) in the piecewise fit the in-the-money slope is positive; the out-of-the-money slope is of undetermined sign with |slope| < 3;
  (4) the in-the-money cell has between 15 and 25 filings of the 33 (the moneyness summary gives 60 percent in the money on 40 filings).
Outputs: results/put_intrinsic_value_mde.json
"""
import os, json, datetime as dt, numpy as np, pandas as pd, statsmodels.api as sm

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = json.load(open(f"{P}/results/equity_did_appraisal_put_20261114b.json"))["appraisal"]
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
     "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(),
     "source": "data/processed/division_announcement_cars_20261114b.csv (code/32); sample and controls as appraisal.*_ctrl_prereturns"}
d = pd.read_csv(f"{P}/data/processed/division_announcement_cars_20261114b.csv", dtype={"rcept_no": str})
post_cap = d[(d.type == "captive") & (d.post == 1) & d.p_app.notna() & d.close_m1.notna()].copy()
CTRL = ["ret_pre_1w", "ret_pre_1m"]

def fit(dd, y, xcols):
    X = sm.add_constant(dd[xcols + CTRL].astype(float)); m = sm.OLS(dd[y].astype(float), X).fit(cov_type="HC1")
    return m, {c: {"coef": round(float(m.params[c]), 4), "se": round(float(m.bse[c]), 4), "p": round(float(m.pvalues[c]), 3)} for c in xcols}

R["windows"] = {}
for y, key, nm in (("car_mm_m1_p1", "car3_on_moneyness_post_captive_stated_ctrl_prereturns", "3day"), ("car_mm_0_p20", "car21_on_moneyness_post_captive_stated_ctrl_prereturns", "21day")):
    dd = post_cap.dropna(subset=["m_app", y] + CTRL); dd = dd[dd.m_app.abs() <= 0.5].copy()
    dd["m_pos"] = np.maximum(dd.m_app, 0.0); dd["m_otm"] = np.where(dd.m_app < 0, dd.m_app, 0.0); dd["m_itm"] = np.where(dd.m_app >= 0, dd.m_app, 0.0)
    _, lin = fit(dd, y, ["m_app"]); _, intr = fit(dd, y, ["m_pos"]); _, pw = fit(dd, y, ["m_otm", "m_itm"])
    R["windows"][nm] = {"n": int(len(dd)), "n_in_the_money": int((dd.m_app >= 0).sum()), "n_out_of_the_money": int((dd.m_app < 0).sum()),
                        "linear_slope_on_m": lin["m_app"], "reference_linear_slope_json": {"slope": REF[key]["slope"], "n": REF[key]["n"]},
                        "slope_on_intrinsic_value_max_m_0": intr["m_pos"], "piecewise": {"out_of_the_money_slope": pw["m_otm"], "in_the_money_slope": pw["m_itm"]}}

W3, W21 = R["windows"]["3day"], R["windows"]["21day"]
R["expectation_check"] = {
    "identity_3day_within_1e-3_same_n": bool(abs(W3["linear_slope_on_m"]["coef"] - W3["reference_linear_slope_json"]["slope"]) <= 1e-3 and W3["n"] == W3["reference_linear_slope_json"]["n"]),
    "identity_21day_within_1e-3_same_n": bool(abs(W21["linear_slope_on_m"]["coef"] - W21["reference_linear_slope_json"]["slope"]) <= 1e-3 and W21["n"] == W21["reference_linear_slope_json"]["n"]),
    "intrinsic_3day_in_0_2.5": bool(0 <= W3["slope_on_intrinsic_value_max_m_0"]["coef"] <= 2.5),
    "piecewise_3day_itm_positive": bool(W3["piecewise"]["in_the_money_slope"]["coef"] > 0),
    "piecewise_3day_otm_abs_below_3": bool(abs(W3["piecewise"]["out_of_the_money_slope"]["coef"]) < 3),
    "n_itm_3day_in_15_25": bool(15 <= W3["n_in_the_money"] <= 25),
}
R["n_pass"] = int(sum(R["expectation_check"].values())); R["n_checks"] = len(R["expectation_check"])
out = f"{P}/results/put_intrinsic_value_mde.json"; json.dump(R, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps(R["windows"], indent=1)); print(R["expectation_check"]); print(f"{R['n_pass']}/{R['n_checks']} checks pass -> {out}")
