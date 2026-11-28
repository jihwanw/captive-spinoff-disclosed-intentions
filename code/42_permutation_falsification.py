#!/usr/bin/env python3
"""
42_permutation_falsification.py — permutation (randomisation) falsification of the two headline signal results (MDE realignment, step 2, R3).

Null: the disposal signal S carries no information about the filing it is attached to. Operationalised by permuting S across filings
WITHIN THE SAME DIVISION YEAR (so that any year-level drift in S, labels or returns is held fixed), recomputing the statistic, and
locating the observed statistic in the permutation distribution.
  (a) AUC increment M3 - M2 of the nested ladder with parent-grouped, fold-contained cross-validation (code/39's machinery, executed not
      re-implemented; n_rep = 10 repeats per permutation for tractability — the observed increment is recomputed with the same n_rep so the
      comparison is like for like, and the published n_rep = 50 value is reported beside it). 200 permutations.
  (b) Return rank slope: within-year percentile rank of the one-year BHAR on S with code/19's spec-3 controls and year FE (n = 559),
      coefficient on permuted S. 2,000 permutations.
  (c) Announcement return slope: CAR[-1,+1] on S, year FE (code/19 ann_car spec 1; n = 560), coefficient on permuted S. 2,000 permutations.
Identity control: the identity permutation reproduces the observed statistic exactly (a: within 1e-12 of the recomputed increment;
  b, c: coefficient equals code/19's published value within 0.0015).
p-values are two-sided: share of permuted |statistic| >= |observed| (a: one-sided, increment >= observed, since an increment can only be claimed in one direction).

PRE-REGISTERED EXPECTATIONS (written 2026-11-25 before the first run):
  (a) observed increment (n_rep = 10, grouped) within +-0.015 of the published 0.090; permutation null mean in [-0.03, 0.01] and sd <= 0.03;
      p_perm <= 0.01 (no more than 2 of 200 permutations reach the observed increment)
  (b) p_perm <= 0.02; permutation null sd in [0.04, 0.10] (the analytic HC1 s.e. is 0.068)
  (c) observed +0.0376 (HC1 p .045): p_perm in [0.01, 0.15] — the permutation test is expected to agree with the analytic test within a factor of about two
Outputs: results/permutation_mde.json, docs/PERMUTATION_NOTE_mde.md
"""
from __future__ import annotations
import os, json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]; P = str(ROOT)
OUT = ROOT / "results" / "permutation_mde.json"; NOTE = ROOT / "docs" / "PERMUTATION_NOTE_mde.md"
N_PERM_AUC, N_REP, N_PERM_OLS = 200, 10, 2000
rng = np.random.default_rng(20261125)


def within_year_permutation(values: np.ndarray, years: np.ndarray, r: np.random.Generator) -> np.ndarray:
    out = values.copy()
    for yv in np.unique(years):
        idx = np.where(years == yv)[0]
        out[idx] = values[r.permutation(idx)]
    return out


def run() -> dict:
    R = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(), "checks": []}

    # ---------------- (a) nested ladder with grouped CV (code/39 machinery)
    src = open(f"{P}/code/27_nested_models_signal_decomposition.py", encoding="utf-8").read(); head = src.split("\n# ---------------- D. the ladder")[0]
    ns = {"__file__": f"{P}/code/27_nested_models_signal_decomposition.py", "__name__": "nested_head"}; exec(compile(head, "27_head", "exec"), ns)
    df, FIN, PD, MD = ns["df"].copy(), ns["FIN"], ns["PD"], ns["MD"]
    df["logit_S"] = np.log(df.p_llm.clip(0.01, 0.99) / (1 - df.p_llm.clip(0.01, 0.99)))
    corp = {}
    for f in (f"{P}/data/processed/carveout_disposal_tracking_2001_2016.json", f"{P}/data/processed/carveout_disposal_tracking_v4.json"):
        for rec in json.load(open(f, encoding="utf-8")):
            if rec.get("corp_code"): corp[rec["rcept_no"]] = str(rec["corp_code"])
    df["parent"] = df.rcept_no.map(corp); assert df.parent.notna().all()
    y = df.y.values.astype(int); groups = df.parent.values; years = df.division_year.values

    def fit_fold(Xtr_raw, Xte_raw):
        Xtr = Xtr_raw.astype(float).copy(); Xte = Xte_raw.astype(float).copy()
        for c in list(Xtr.columns):
            if Xtr[c].isna().any() or Xte[c].isna().any():
                med = Xtr[c].median(); Xtr[c + "_miss"] = Xtr[c].isna().astype(int); Xte[c + "_miss"] = Xte[c].isna().astype(int); Xtr[c] = Xtr[c].fillna(med); Xte[c] = Xte[c].fillna(med)
        keep = [c for c in Xtr.columns if Xtr[c].nunique(dropna=False) > 1]; Xtr, Xte = Xtr[keep], Xte[keep]
        lo, hi = Xtr.quantile(0.01), Xtr.quantile(0.99); return Xtr.clip(lower=lo, upper=hi, axis=1), Xte.clip(lower=lo, upper=hi, axis=1)

    splits = [list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=rep).split(df[FIN], y, groups)) for rep in range(N_REP)]

    def grouped_cv_auc(frame, cols):
        oof = np.full((N_REP, len(y)), np.nan)
        for rep in range(N_REP):
            for tr, te in splits[rep]:
                Xtr, Xte = fit_fold(frame.iloc[tr][cols], frame.iloc[te][cols])
                oof[rep, te] = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(Xtr, y[tr]).predict_proba(Xte)[:, 1]
        return float(roc_auc_score(y, oof.mean(axis=0)))

    M2 = FIN + PD + MD; M3 = M2 + ["logit_S"]
    auc_m2 = grouped_cv_auc(df, M2); auc_m3 = grouped_cv_auc(df, M3); inc_obs = auc_m3 - auc_m2
    ident = df.copy(); ident["logit_S"] = within_year_permutation(df.logit_S.values, years, np.random.default_rng(0)) * 0 + df.logit_S.values   # identity
    inc_ident = grouped_cv_auc(ident, M3) - auc_m2
    print(f"(a) observed grouped increment M3-M2 (n_rep={N_REP}): {inc_obs:.4f} (M2 {auc_m2:.4f}, M3 {auc_m3:.4f}); identity {inc_ident:.4f}", flush=True)
    incs = []
    for b in range(N_PERM_AUC):
        pf = df.copy(); pf["logit_S"] = within_year_permutation(df.logit_S.values, years, np.random.default_rng(10_000 + b))
        incs.append(grouped_cv_auc(pf, M3) - auc_m2)
        if (b + 1) % 50 == 0: print(f"   permutation {b + 1}/{N_PERM_AUC}: running null mean {np.mean(incs):.4f}", flush=True)
    incs = np.array(incs)
    pub = json.load(open(f"{P}/results/nested_grouped_cv_20261116.json"))["ladder_grouped"]["increments"]["M3_plus_signal-M2_plus_mentions"]["point"]
    R["auc_increment"] = {"n": int(len(y)), "n_rep": N_REP, "n_perm": N_PERM_AUC, "auc_m2": round(auc_m2, 4), "auc_m3": round(auc_m3, 4), "increment_observed": round(inc_obs, 4), "published_n_rep50": pub,
                          "null_mean": round(float(incs.mean()), 4), "null_sd": round(float(incs.std(ddof=1)), 4), "null_max": round(float(incs.max()), 4), "null_q99": round(float(np.quantile(incs, 0.99)), 4),
                          "p_perm_one_sided": float((np.sum(incs >= inc_obs) + 1) / (N_PERM_AUC + 1)), "n_perm_ge_observed": int(np.sum(incs >= inc_obs))}
    R["checks"] += [{"check": "(a) identity permutation reproduces the increment", "pass": bool(abs(inc_ident - inc_obs) < 1e-12), "detail": {"identity": round(inc_ident, 6), "observed": round(inc_obs, 6)}},
                    {"check": "(a) observed increment within ±0.015 of published 0.090", "pass": bool(abs(inc_obs - pub) <= 0.015), "detail": {"observed": round(inc_obs, 4), "published": pub}},
                    {"check": "(a) null mean in [-0.03, 0.01], sd <= 0.03", "pass": bool(-0.03 <= incs.mean() <= 0.01 and incs.std(ddof=1) <= 0.03), "detail": {"mean": round(float(incs.mean()), 4), "sd": round(float(incs.std(ddof=1)), 4)}},
                    {"check": "(a) p_perm <= 0.01 (<= 2 of 200 reach the observed increment)", "pass": bool(R["auc_increment"]["n_perm_ge_observed"] <= 2), "detail": {"n_ge": R["auc_increment"]["n_perm_ge_observed"], "p": R["auc_increment"]["p_perm_one_sided"]}}]

    # ---------------- (b), (c) OLS slopes (code/19 designs)
    ev = pd.read_csv(f"{P}/data/processed/bhar_controls_events_20261025.csv", dtype={"rcept_no": str, "stock_code": str})
    BASE = ["log_me", "log_bm", "mom6", "kosdaq"]; FIL = ["rel_size", "surv_lev", "relisting"]; IMP = ["log_me", "log_bm", "mom6", "rel_size", "surv_lev"]
    def design(d, xs, impute, year_fe=True):
        X = d[xs].astype(float).copy()
        for c in impute:
            if c in X and X[c].isna().any(): X[c + "_miss"] = X[c].isna().astype(float); X[c] = X[c].fillna(X[c].median())
        for c in X.columns:
            if c not in ("kosdaq", "relisting") and not c.endswith("_miss"): X[c] = X[c].clip(X[c].quantile(0.01), X[c].quantile(0.99))
        if year_fe: X = pd.concat([X, pd.get_dummies(d.year, prefix="y", drop_first=True, dtype=float)], axis=1)
        X = X.loc[:, X.nunique() > 1]; X.insert(0, "const", 1.0); return X
    bc = json.load(open(f"{P}/results/bhar_controls_20261025.json"))["specs"]
    def perm_ols(d, yname, xs, impute, published, label, n_perm=N_PERM_OLS):
        d = d.dropna(subset=[yname, "p_llm"]).copy(); X = design(d, xs, impute); yv = d[yname].values.astype(float)
        j = list(X.columns).index("p_llm"); Xv = X.values.copy(); pinv = np.linalg.pinv(Xv); beta_obs = float((pinv @ yv)[j])
        # the clipping of p_llm is a monotone map applied before permutation; permuting the clipped column within year keeps the marginal distribution
        yrs = d.year.values; r = np.random.default_rng(777)
        bs = np.empty(n_perm)
        for b in range(n_perm):
            Xp = Xv.copy(); Xp[:, j] = within_year_permutation(Xv[:, j], yrs, r); bs[b] = (np.linalg.lstsq(Xp, yv, rcond=None)[0])[j]
        ident = float((np.linalg.lstsq(Xv, yv, rcond=None)[0])[j])
        out = {"n": int(len(d)), "coef_observed": round(beta_obs, 4), "published": published, "null_mean": round(float(bs.mean()), 4), "null_sd": round(float(bs.std(ddof=1)), 4),
               "p_perm_two_sided": float((np.sum(np.abs(bs) >= abs(beta_obs)) + 1) / (n_perm + 1)), "n_perm": n_perm, "identity_equals_observed": bool(abs(ident - beta_obs) < 1e-10)}
        print(f"({label}) observed {beta_obs:.4f} (published {published}) | null sd {bs.std(ddof=1):.4f} | p_perm {out['p_perm_two_sided']:.4f}", flush=True)
        return out
    R["rank_return_slope"] = perm_ols(ev, "bhar1y_rank_in_year", ["p_llm"] + BASE + FIL, IMP, bc["bhar1y_rank"]["3_plus_filing_controls"]["p_llm"]["coef"], "b")
    R["announcement_car_slope"] = perm_ols(ev, "car_mm_m1_p1", ["p_llm"], [], bc["ann_car"]["1_score_yearFE"]["p_llm"]["coef"], "c")
    b_, c_ = R["rank_return_slope"], R["announcement_car_slope"]
    R["checks"] += [{"check": "(b) identity reproduces code/19 spec 3 within 0.0015", "pass": bool(b_["identity_equals_observed"] and abs(b_["coef_observed"] - b_["published"]) < 0.0015), "detail": {"observed": b_["coef_observed"], "published": b_["published"]}},
                    {"check": "(b) p_perm <= 0.02", "pass": bool(b_["p_perm_two_sided"] <= 0.02), "detail": {"p_perm": b_["p_perm_two_sided"]}},
                    {"check": "(b) null sd in [0.04, 0.10]", "pass": bool(0.04 <= b_["null_sd"] <= 0.10), "detail": {"null_sd": b_["null_sd"]}},
                    {"check": "(c) identity reproduces code/19 ann_car spec 1 within 0.0015", "pass": bool(c_["identity_equals_observed"] and abs(c_["coef_observed"] - c_["published"]) < 0.0015), "detail": {"observed": c_["coef_observed"], "published": c_["published"]}},
                    {"check": "(c) p_perm in [0.01, 0.15]", "pass": bool(0.01 <= c_["p_perm_two_sided"] <= 0.15), "detail": {"p_perm": c_["p_perm_two_sided"]}}]
    R["n_pass"] = sum(c["pass"] for c in R["checks"]); R["n_checks"] = len(R["checks"])
    return R


def note(R: dict) -> None:
    a, b, c = R["auc_increment"], R["rank_return_slope"], R["announcement_car_slope"]
    L = [f"# Permutation falsification of the signal results (MDE step 2, R3)\n", f"Generated {R['generated']} by `code/42_permutation_falsification.py` → `results/permutation_mde.json`. Signal permuted within division year.\n",
         "| Statistic | n | Observed | Published | Null mean | Null sd | p (permutation) | permutations |", "|---|---|---|---|---|---|---|---|",
         f"| (a) AUC increment M3 − M2, grouped CV (n_rep {a['n_rep']}) | {a['n']} | {a['increment_observed']} | {a['published_n_rep50']} (n_rep 50) | {a['null_mean']} | {a['null_sd']} | {a['p_perm_one_sided']:.4f} (one-sided; {a['n_perm_ge_observed']} ≥ observed; null max {a['null_max']}) | {a['n_perm']} |",
         f"| (b) rank return on S, spec 3 | {b['n']} | {b['coef_observed']} | {b['published']} | {b['null_mean']} | {b['null_sd']} | {b['p_perm_two_sided']:.4f} | {b['n_perm']} |",
         f"| (c) announcement CAR on S, year FE | {c['n']} | {c['coef_observed']} | {c['published']} | {c['null_mean']} | {c['null_sd']} | {c['p_perm_two_sided']:.4f} | {c['n_perm']} |",
         "", "## Checks", "", "| Check | Result | Detail |", "|---|---|---|"] + [f"| {k['check']} | {'PASS' if k['pass'] else 'FAIL'} | `{json.dumps(k['detail'])}` |" for k in R["checks"]]
    L.append(f"\n**{R['n_pass']} / {R['n_checks']} checks pass.**")
    NOTE.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    R = run(); OUT.write_text(json.dumps(R, indent=1, default=float), encoding="utf-8"); note(R)
    print(f"{R['n_pass']}/{R['n_checks']} checks pass")
    for k in R["checks"]: print(("PASS " if k["pass"] else "FAIL ") + k["check"], "|", json.dumps(k["detail"]))
