#!/usr/bin/env python3
"""
41_oster_sensemakr_bounds.py — sensitivity of the headline return coefficient to unobserved confounding (MDE realignment, step 2, R2).

Headline: within-year percentile rank of the one-year market-adjusted BHAR on the disposal signal S with code/19's spec-3 controls
(log ME, log BM, 6-month momentum, KOSDAQ, relative size, surviving-company leverage, relisting flag; median imputation + missing flags;
1–99 % clipping) and year fixed effects; n = 559; published coefficient -0.195 (HC1 s.e. 0.068). Uncontrolled (year FE only): -0.191, R² 0.017.

Two complementary devices, both computed on the same regression:
  (1) Oster (2019, JBES) bias-adjusted coefficient, the closed form of her equation (8) — beta* = beta_tilde - delta (beta_o - beta_tilde)(Rmax - R_tilde)/(R_tilde - R_o)
      — with delta = 1 and Rmax in {1.3 R_tilde (Oster's suggested bound), 1}; and delta* = the proportional selection that would set beta to zero,
      delta* = beta_tilde (R_tilde - R_o) / ((beta_o - beta_tilde)(Rmax - R_tilde)). Labelled as the approximation; the exact cubic solution is not used.
  (2) Cinelli & Hazlett (2020, JRSS-B) robustness values via PySensemakr: partial R² of S with the outcome, RV_q=1 (minimum confounder strength,
      as partial R² with both S and the outcome, that would bring the point estimate to zero), RV_{q=1, alpha=0.05} (…to lose significance at 5 %),
      and bounds on the adjusted estimate for a confounder 1x, 2x, 3x as strong as the strongest observed covariate.
Known-answer control: sensemakr's Darfur example must reproduce the published values (RV_q=1 = 0.139, RV_q=1,alpha=0.05 = 0.076, partial R² 0.022;
  Cinelli & Hazlett 2020, Table 1 / package documentation).
Identity control: the regression reproduces code/19 spec 3 (coefficient -0.195 ± 0.0015, n 559).

PRE-REGISTERED EXPECTATIONS (written 2026-11-25 before the first run):
  Oster   controls moved the coefficient away from zero (beta_o = -0.191 -> beta_tilde = -0.195), so delta* is negative or |delta*| > 1;
          beta*(delta=1, Rmax=1.3 R_tilde) in [-0.21, -0.17]; beta*(delta=1, Rmax=1) in [-0.26, -0.13] (same sign as beta_tilde in both)
  RV      partial R²(S, outcome | X) in [0.008, 0.025]; RV_q=1 in [0.06, 0.18]; RV_q=1,alpha=0.05 in [0.01, 0.12]
  bounds  a confounder as strong as the strongest observed covariate (kd = ky = 1) leaves the adjusted estimate with the same sign and at least half its size;
          at kd = ky = 3 the sign may or may not survive (reported)
Outputs: results/oster_sensemakr_mde.json, docs/OSTER_SENSEMAKR_NOTE_mde.md
"""
from __future__ import annotations
import json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import sensemakr as smk

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "oster_sensemakr_mde.json"
NOTE = ROOT / "docs" / "OSTER_SENSEMAKR_NOTE_mde.md"


def spec3_frame() -> tuple[pd.DataFrame, list[str]]:
    ev = pd.read_csv(ROOT / "data/processed/bhar_controls_events_20261025.csv", dtype={"rcept_no": str, "stock_code": str})
    d = ev.dropna(subset=["p_llm", "bhar1y_rank_in_year"]).copy()
    BASE = ["log_me", "log_bm", "mom6", "kosdaq"]; FIL = ["rel_size", "surv_lev", "relisting"]; IMP = ["log_me", "log_bm", "mom6", "rel_size", "surv_lev"]
    X = d[["p_llm"] + BASE + FIL].astype(float).copy()
    for c in IMP:
        if X[c].isna().any(): X[c + "_miss"] = X[c].isna().astype(float); X[c] = X[c].fillna(X[c].median())
    for c in X.columns:
        if c not in ("kosdaq", "relisting") and not c.endswith("_miss"): X[c] = X[c].clip(X[c].quantile(0.01), X[c].quantile(0.99))
    X = pd.concat([X, pd.get_dummies(d.year, prefix="y", drop_first=True, dtype=float)], axis=1); X = X.loc[:, X.nunique() > 1]
    X["rank_y"] = d.bhar1y_rank_in_year.values.astype(float)
    return X.reset_index(drop=True), [c for c in X.columns if c != "rank_y"]


def run() -> dict:
    R = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(), "checks": []}
    # ---- known-answer: Darfur
    d = smk.load_darfur()
    m = smf.ols("peacefactor ~ directlyharmed + age + farmer_dar + herder_dar + pastvoted + hhsize_darfur + female + village", data=d).fit()
    s = smk.Sensemakr(model=m, treatment="directlyharmed", benchmark_covariates=["female"], kd=[1, 2, 3])
    st = s.sensitivity_stats
    R["known_answer_darfur"] = {k: float(st[k]) for k in ("estimate", "se", "t_statistic", "r2yd_x", "rv_q", "rv_qa", "dof")}
    R["checks"].append({"check": "known answer: Darfur RV 0.139 / 0.076, partial R² 0.022", "pass": bool(abs(st["rv_q"] - 0.139) < 0.002 and abs(st["rv_qa"] - 0.076) < 0.002 and abs(st["r2yd_x"] - 0.022) < 0.001), "detail": {k: round(float(st[k]), 4) for k in ("rv_q", "rv_qa", "r2yd_x")}})

    # ---- the regression
    X, xcols = spec3_frame()
    y = X["rank_y"]
    full = sm.OLS(y, sm.add_constant(X[xcols])).fit(cov_type="HC1")
    yr_cols = [c for c in xcols if c.startswith("y_")]
    short = sm.OLS(y, sm.add_constant(X[["p_llm"] + yr_cols])).fit(cov_type="HC1")
    b_t, r_t = float(full.params["p_llm"]), float(full.rsquared); b_o, r_o = float(short.params["p_llm"]), float(short.rsquared)
    R["regression"] = {"n": int(full.nobs), "beta_tilde": round(b_t, 4), "se_hc1": round(float(full.bse["p_llm"]), 4), "r2_tilde": round(r_t, 4), "beta_o_yearFE_only": round(b_o, 4), "r2_o": round(r_o, 4), "controls": [c for c in xcols if not c.startswith("y_")]}
    pub = json.load(open(ROOT / "results/bhar_controls_20261025.json"))["specs"]["bhar1y_rank"]["3_plus_filing_controls"]
    R["checks"].append({"check": "identity: spec 3 reproduces code/19 (-0.195, n 559)", "pass": bool(abs(b_t - pub["p_llm"]["coef"]) < 0.0015 and int(full.nobs) == pub["n"]), "detail": {"here": round(b_t, 4), "published": pub["p_llm"]["coef"], "n": int(full.nobs)}})

    # ---- Oster (2019) eq. (8) approximation
    def beta_star(rmax, delta=1.0): return b_t - delta * (b_o - b_t) * (rmax - r_t) / (r_t - r_o)
    def delta_star(rmax): return b_t * (r_t - r_o) / ((b_o - b_t) * (rmax - r_t))
    rmax13 = min(1.0, 1.3 * r_t)
    R["oster"] = {"formula": "beta* = beta_tilde - delta (beta_o - beta_tilde)(Rmax - R_tilde)/(R_tilde - R_o); delta* = beta_tilde (R_tilde - R_o)/((beta_o - beta_tilde)(Rmax - R_tilde)); Oster (2019) eq. (8) approximation",
                  "rmax_1.3": round(rmax13, 4), "beta_star_delta1_rmax1.3": round(beta_star(rmax13), 4), "beta_star_delta1_rmax1": round(beta_star(1.0), 4),
                  "delta_star_rmax1.3": round(delta_star(rmax13), 3), "delta_star_rmax1": round(delta_star(1.0), 3),
                  "reading": "controls moved the coefficient away from zero (beta_o -> beta_tilde), so proportional selection on unobservables would move it further from zero; delta* < 0 means no positive degree of proportional selection sets it to zero"}
    bs13, bs1, ds13 = R["oster"]["beta_star_delta1_rmax1.3"], R["oster"]["beta_star_delta1_rmax1"], R["oster"]["delta_star_rmax1.3"]
    R["checks"].append({"check": "Oster: delta* negative or |delta*| > 1", "pass": bool(ds13 < 0 or abs(ds13) > 1), "detail": {"delta_star_rmax1.3": ds13}})
    R["checks"].append({"check": "Oster: beta*(Rmax=1.3R) in [-0.21, -0.17]", "pass": bool(-0.21 <= bs13 <= -0.17), "detail": {"beta_star": bs13}})
    R["checks"].append({"check": "Oster: beta*(Rmax=1) in [-0.26, -0.13]", "pass": bool(-0.26 <= bs1 <= -0.13), "detail": {"beta_star": bs1}})

    # ---- Cinelli & Hazlett robustness values (sensemakr needs a statsmodels fit with named params; non-robust OLS fit for its formulas)
    fit = sm.OLS(y, sm.add_constant(X[xcols])).fit()
    # strongest observed covariate: largest partial R² with the treatment among the non-FE controls
    ctrl = [c for c in xcols if not c.startswith("y_") and c != "p_llm" and not c.endswith("_miss")]
    # partial R² of each control with the treatment in the treatment regression S ~ all other covariates (sensemakr's own function;
    # a first version partialled the treatment itself out of the control and understated every value — fixed 2026-11-25 after the first run)
    tmod = sm.OLS(X["p_llm"], sm.add_constant(X[[k for k in xcols if k != "p_llm"]])).fit()
    pr2 = {c: float(smk.partial_r2(model=tmod, covariates=c)) for c in ctrl}
    bench = max(pr2, key=pr2.get)
    sk = smk.Sensemakr(model=fit, treatment="p_llm", benchmark_covariates=[bench], kd=[1, 2, 3], ky=[1, 2, 3], q=1.0, alpha=0.05)
    st = sk.sensitivity_stats; bd = sk.bounds
    R["sensemakr"] = {"estimate_ols": float(st["estimate"]), "se_ols": float(st["se"]), "t": float(st["t_statistic"]), "dof": int(st["dof"]), "partial_r2_yd_x": float(st["r2yd_x"]),
                      "rv_q1": float(st["rv_q"]), "rv_q1_alpha05": float(st["rv_qa"]), "benchmark_covariate": bench, "partial_r2_treatment_with_controls": {k: round(v, 4) for k, v in pr2.items()},
                      "bounds": [{"label": str(r.bound_label), "r2dz_x": float(r.r2dz_x), "r2yz_dx": float(r.r2yz_dx), "adjusted_estimate": float(r.adjusted_estimate), "adjusted_t": float(r.adjusted_t)} for r in bd.itertuples()]}
    rv, rva, p2 = R["sensemakr"]["rv_q1"], R["sensemakr"]["rv_q1_alpha05"], R["sensemakr"]["partial_r2_yd_x"]
    R["checks"].append({"check": "RV: partial R² in [0.008, 0.025]", "pass": bool(0.008 <= p2 <= 0.025), "detail": {"partial_r2": round(p2, 4)}})
    R["checks"].append({"check": "RV_q=1 in [0.06, 0.18]", "pass": bool(0.06 <= rv <= 0.18), "detail": {"rv_q1": round(rv, 4)}})
    R["checks"].append({"check": "RV_q=1,alpha=0.05 in [0.01, 0.12]", "pass": bool(0.01 <= rva <= 0.12), "detail": {"rv_q1_alpha05": round(rva, 4)}})
    b1 = next(b for b in R["sensemakr"]["bounds"] if b["label"].startswith("1x"))
    R["checks"].append({"check": f"bounds: 1x {bench} confounder keeps the sign and >= half the estimate", "pass": bool(np.sign(b1["adjusted_estimate"]) == np.sign(b_t) and abs(b1["adjusted_estimate"]) >= 0.5 * abs(b_t)), "detail": b1})
    R["n_pass"] = sum(c["pass"] for c in R["checks"]); R["n_checks"] = len(R["checks"])
    return R


def note(R: dict) -> None:
    o, s = R["oster"], R["sensemakr"]
    L = [f"# Sensitivity to unobserved confounding — headline return coefficient (MDE step 2, R2)\n", f"Generated {R['generated']} by `code/41_oster_sensemakr_bounds.py` → `results/oster_sensemakr_mde.json`.\n",
         f"Regression: {R['regression']}\n", "## Oster (2019), eq. (8) approximation", "",
         f"- Rmax = 1.3 R̃ = {o['rmax_1.3']}: β* (δ = 1) = {o['beta_star_delta1_rmax1.3']}; δ* for β = 0: {o['delta_star_rmax1.3']}",
         f"- Rmax = 1: β* (δ = 1) = {o['beta_star_delta1_rmax1']}; δ* = {o['delta_star_rmax1']}", f"- {o['reading']}", "", "## Cinelli & Hazlett (2020) robustness values (PySensemakr)", "",
         f"- OLS estimate {s['estimate_ols']:.4f} (s.e. {s['se_ols']:.4f}, t {s['t']:.2f}, dof {s['dof']}); partial R² of S with the outcome {s['partial_r2_yd_x']:.4f}",
         f"- RV_q=1 = {s['rv_q1']:.3f}: a confounder would need to explain {100*s['rv_q1']:.1f} % of the residual variance of both S and the return rank to bring the coefficient to zero",
         f"- RV_q=1,α=0.05 = {s['rv_q1_alpha05']:.3f}: … {100*s['rv_q1_alpha05']:.1f} % to make it insignificant at 5 %",
         f"- Benchmark covariate (largest partial R² with S among the controls): {s['benchmark_covariate']} — partial R² with S of each control: {s['partial_r2_treatment_with_controls']}", "",
         "| Bound | R²(S~Z|X) | R²(Y~Z|X,S) | adjusted estimate | adjusted t |", "|---|---|---|---|---|"]
    for b in s["bounds"]: L.append(f"| {b['label']} | {b['r2dz_x']:.4f} | {b['r2yz_dx']:.4f} | {b['adjusted_estimate']:.4f} | {b['adjusted_t']:.2f} |")
    L += ["", "## Checks", "", "| Check | Result | Detail |", "|---|---|---|"] + [f"| {c['check']} | {'PASS' if c['pass'] else 'FAIL'} | `{json.dumps(c['detail'], default=str)}` |" for c in R["checks"]]
    L.append(f"\n**{R['n_pass']} / {R['n_checks']} checks pass.**")
    NOTE.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    R = run(); OUT.write_text(json.dumps(R, indent=1, default=float), encoding="utf-8"); note(R)
    print(json.dumps({k: R[k] for k in ("regression", "oster")}, indent=1)); print("sensemakr:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in R["sensemakr"].items() if k != "bounds"}); print("bounds:", R["sensemakr"]["bounds"])
    print(f"{R['n_pass']}/{R['n_checks']} checks pass")
    for c in R["checks"]: print(("PASS " if c["pass"] else "FAIL ") + c["check"], "|", json.dumps(c["detail"], default=str))
