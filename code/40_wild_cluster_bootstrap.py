#!/usr/bin/env python3
"""
40_wild_cluster_bootstrap.py — small-sample-robust inference for the headline coefficients (MDE realignment, step 2, R1).

Why: the equity-spin-off difference-in-differences has 65 post-reform observations and, when clustered by calendar year, only 10 clusters
(2017–2026); the moneyness slope has n = 33; the protection-block contrast has n = 66. Cluster-robust t-tests over-reject with few clusters.
The wild cluster bootstrap-t (Cameron, Gelbach & Miller 2008; Webb six-point weights for few clusters, MacKinnon & Webb 2018) imposes the
null, resamples cluster-level residual signs, and compares the observed t to the bootstrap distribution of t.

Specifications (each re-estimated here from the per-event files the published tables use; the point estimates must reproduce them —
identity control — before any bootstrap p is reported):
  A  DiD 2017–2026: CAR[-1,+1] ~ captive + captive×post + post + year FE + log ME (median-imputed) + KOSDAQ   [code/32 did(), 20261114b]
     clusters: calendar year (G = 10) and parent stock_code.                                         coefficient: captive×post
  B  DiD 2001–2026, same design (G = 26 years).
  C  Appraisal put: CAR[-1,+1] ~ moneyness + ret_pre_1w + ret_pre_1m, post-reform captive filings with a stated price, |m| <= 0.5, n = 33
     [code/32 slope_ctrl]; no clusters -> heteroskedasticity-robust wild bootstrap by observation (Rademacher).   coefficient: m_app
  D  Protection block: S ~ 1[soft] + 1[binding] (vs recital/none) on post-reform filings with a signal [code/33 / make_tables_jifma Prot*];
     wild bootstrap by observation.                                                                      coefficient: soft (soft vs none)
  E  Returns: within-year rank of 1-year BHAR ~ S + log ME + log BM + mom6 + KOSDAQ + rel_size + surv_lev + relisting (+ missing flags,
     median imputation, 1–99 % clipping as in code/19 spec 3) + year FE, n = 559; clusters: year (G = 26) and stock_code.  coefficient: S
Weights: Webb six-point when G < 13, Rademacher otherwise; B = 9,999; two-sided p = share of |t*| >= |t|.
Known-answer control (size): 300 simulated datasets under the null with design A's X and year clusters, errors with a cluster component;
  the wild bootstrap (B = 399) must reject at the 5 % level between 2 % and 9 % of the time; the analytic CR1 t-test's rejection rate is
  reported beside it (expected >= the bootstrap's).
Identity control: unrestricted coefficients and CR1 standard errors reproduce the published values within rounding
  (A: +6.449 pp; E: -0.195; C: 0.5928; D: soft-vs-none difference equals the mean gap of code/33's by_strength table).

PRE-REGISTERED EXPECTATIONS (written 2026-11-25 before the first run; a value outside its range is investigated before use, not reported as a finding):
  size check   rejection rate in [0.02, 0.09] (Webb, G = 10)
  A            p_wild(year) in [0.001, 0.10]; p_wild(firm) in [0.001, 0.05]   (analytic: HC1 .003, firm .003, year < .001)
  B            p_wild(year) <= 0.02
  C            p_wild in [0.08, 0.40] (stays non-significant; HC1 p .141)
  D            p_wild(soft vs none) in [0.005, 0.10]   (Mann–Whitney .023)
  E            p_wild(year) <= 0.02 and p_wild(firm) <= 0.02   (analytic HC1 .004; year-cluster < .001)
Outputs: results/wild_bootstrap_mde.json, docs/WILD_BOOTSTRAP_NOTE_mde.md
"""
from __future__ import annotations
import json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "wild_bootstrap_mde.json"
NOTE = ROOT / "docs" / "WILD_BOOTSTRAP_NOTE_mde.md"
B = 9999
rng = np.random.default_rng(20261125)
WEBB = np.array([-np.sqrt(1.5), -1.0, -np.sqrt(0.5), np.sqrt(0.5), 1.0, np.sqrt(1.5)])


def ols(X: np.ndarray, y: np.ndarray):
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    return beta, u, XtX_inv


def cr1_se(X: np.ndarray, u: np.ndarray, XtX_inv: np.ndarray, groups: np.ndarray, j: int) -> float:
    """cluster-robust (CR1) standard error of coefficient j with the G/(G-1)·(n-1)/(n-k) correction; groups = integer codes"""
    n, k = X.shape
    G = len(np.unique(groups))
    meat = np.zeros((k, k))
    for g in np.unique(groups):
        idx = groups == g
        s = X[idx].T @ u[idx]
        meat += np.outer(s, s)
    V = XtX_inv @ meat @ XtX_inv * (G / (G - 1)) * ((n - 1) / (n - k))
    return float(np.sqrt(V[j, j]))


def hc1_se(X: np.ndarray, u: np.ndarray, XtX_inv: np.ndarray, j: int) -> float:
    n, k = X.shape
    V = XtX_inv @ (X.T @ (X * (u ** 2)[:, None])) @ XtX_inv * (n / (n - k))
    return float(np.sqrt(V[j, j]))


def wild_boot_t(X: np.ndarray, y: np.ndarray, j: int, groups: np.ndarray | None, nboot: int = B, seed: int = 0) -> dict:
    """wild (cluster) bootstrap-t p-value for H0: beta_j = 0, null imposed through the restricted residuals"""
    r = np.random.default_rng(seed)
    n, k = X.shape
    beta, u, XtX_inv = ols(X, y)
    if groups is None:
        groups_eff = np.arange(n); se = hc1_se(X, u, XtX_inv, j); se_fn = lambda Xm, um, inv: hc1_se(Xm, um, inv, j); weights = "Rademacher (by observation)"
    else:
        groups_eff = groups; se = cr1_se(X, u, XtX_inv, groups, j); se_fn = lambda Xm, um, inv: cr1_se(Xm, um, inv, groups, j)
        weights = "Webb six-point" if len(np.unique(groups)) < 13 else "Rademacher"
    t_obs = beta[j] / se
    Xr = np.delete(X, j, axis=1)
    beta_r, u_r, _ = ols(Xr, y)
    yhat_r = Xr @ beta_r
    ug = np.unique(groups_eff); gi = np.searchsorted(ug, groups_eff)
    ts = np.empty(nboot)
    for b in range(nboot):
        if weights.startswith("Webb"):
            w = WEBB[r.integers(0, 6, len(ug))]
        else:
            w = r.choice([-1.0, 1.0], len(ug))
        ystar = yhat_r + w[gi] * u_r
        bs, us, inv = ols(X, ystar)
        ts[b] = bs[j] / se_fn(X, us, inv)
    p = float(np.mean(np.abs(ts) >= abs(t_obs)))
    return {"coef": float(beta[j]), "se_analytic": se, "t": float(t_obs), "p_wild": p, "G": int(len(ug)), "weights": weights, "B": nboot,
            "p_analytic_normal": float(2 * (1 - 0.5 * (1 + __import__("math").erf(abs(t_obs) / np.sqrt(2)))))}


def design_from_frame(d: pd.DataFrame, cols: list[str], year_fe: bool = True) -> tuple[np.ndarray, list[str]]:
    X = d[cols].astype(float).copy()
    if year_fe:
        X = pd.concat([X, pd.get_dummies(d.year, prefix="y", drop_first=True, dtype=float)], axis=1)
    X = X.loc[:, X.nunique() > 1]
    X.insert(0, "const", 1.0)
    return X.values, list(X.columns)


def run() -> dict:
    R = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(), "specs": {}, "checks": []}

    # ---------------- A, B: DiD (code/32 design, per-event file 20261114b)
    cars = pd.read_csv(ROOT / "data/processed/division_announcement_cars_20261114b.csv", dtype={"rcept_no": str, "stock_code": str})
    ok = cars[cars.status == "ok"].copy(); ok["event_date"] = pd.to_datetime(ok.event_date)
    ok["cxp"] = ok.captive * ok.post
    def did_frame(d):
        d = d.dropna(subset=["car_mm_m1_p1"]).copy(); d["log_me"] = d.log_me.fillna(d.log_me.median())
        X, names = design_from_frame(d, ["captive", "cxp", "post", "log_me", "kosdaq"]); return d, X, names
    for key, sub in (("A_did_2017_2026", ok[ok.src == "2017+"]), ("B_did_2001_2026", ok)):
        d, X, names = did_frame(sub); y = d.car_mm_m1_p1.values.astype(float); j = names.index("cxp")
        yr = pd.factorize(d.year)[0]; fm = pd.factorize(d.stock_code)[0]
        a = wild_boot_t(X, y, j, yr, seed=1); f = wild_boot_t(X, y, j, fm, seed=2)
        R["specs"][key] = {"n": int(len(d)), "n_post": int(d.post.sum()), "coef_pp": round(a["coef"] * 100, 3), "year_clusters": a, "firm_clusters": f}
        print(key, "coef_pp", round(a["coef"] * 100, 3), "| year G", a["G"], "p_wild", a["p_wild"], "| firm G", f["G"], "p_wild", f["p_wild"], flush=True)
    pub = json.load(open(ROOT / "results/equity_did_appraisal_put_20261114b.json"))["did"]["2017_2026_car3_yearFE_logme_kosdaq"]["cxp"]["coef_pp"]
    R["checks"].append({"check": "identity A: coefficient reproduces code/32 (+6.449 pp)", "pass": bool(abs(R["specs"]["A_did_2017_2026"]["coef_pp"] - pub) < 0.01), "detail": {"here": R["specs"]["A_did_2017_2026"]["coef_pp"], "published": pub}})

    # ---------------- size check on design A (null imposed; cluster-correlated errors)
    d, X, names = did_frame(ok[ok.src == "2017+"]); j = names.index("cxp"); yr = pd.factorize(d.year)[0]
    Xr = np.delete(X, j, axis=1); beta_r, u_r, _ = ols(Xr, d.car_mm_m1_p1.values.astype(float)); sig = u_r.std()
    rej_w, rej_a = 0, 0; NSIM = 300
    for s in range(NSIM):
        rs = np.random.default_rng(1000 + s)
        eps = rs.normal(0, sig * 0.8, len(d)) + rs.normal(0, sig * 0.6, len(np.unique(yr)))[yr]
        ysim = Xr @ beta_r + eps
        res = wild_boot_t(X, ysim, j, yr, nboot=399, seed=5000 + s)
        rej_w += res["p_wild"] < 0.05; rej_a += res["p_analytic_normal"] < 0.05
    R["size_check"] = {"n_sim": NSIM, "rejection_rate_wild_5pct": rej_w / NSIM, "rejection_rate_analytic_cr1_normal_5pct": rej_a / NSIM, "G": int(len(np.unique(yr)))}
    R["checks"].append({"check": "size: wild bootstrap rejects 2–9 % under the null (G = 10)", "pass": 0.02 <= rej_w / NSIM <= 0.09, "detail": R["size_check"]})
    print("size check:", R["size_check"], flush=True)

    # ---------------- C: moneyness slope with pre-return controls (code/32 slope_ctrl), post-reform captive with stated price
    pc = ok[(ok.type == "captive") & (ok.post == 1) & ok.m_app.notna() & ok.car_mm_m1_p1.notna()].dropna(subset=["ret_pre_1w", "ret_pre_1m"]).copy()
    pc = pc[pc.m_app.abs() <= 0.5]
    X, names = design_from_frame(pc, ["m_app", "ret_pre_1w", "ret_pre_1m"], year_fe=False); y = pc.car_mm_m1_p1.values.astype(float)
    c = wild_boot_t(X, y, names.index("m_app"), None, seed=3)
    Xn, nn = design_from_frame(pc, ["m_app"], year_fe=False); c0 = wild_boot_t(Xn, y, nn.index("m_app"), None, seed=4)
    R["specs"]["C_moneyness_post_captive"] = {"n": int(len(pc)), "with_prereturn_controls": c, "no_controls": c0}
    pubc = json.load(open(ROOT / "results/equity_did_appraisal_put_20261114b.json"))["appraisal"]["car3_on_moneyness_post_captive_stated_ctrl_prereturns"]
    R["checks"].append({"check": "identity C: slope reproduces code/32 (0.5928, n 33)", "pass": bool(abs(c["coef"] - pubc["slope"]) < 0.001 and len(pc) == pubc["n"]), "detail": {"here": round(c["coef"], 4), "published": pubc["slope"], "n": int(len(pc))}})
    print("C moneyness: n", len(pc), "slope", round(c["coef"], 4), "p_wild", c["p_wild"], "| no controls p_wild", c0["p_wild"], flush=True)

    # ---------------- D: protection block content vs the signal (post-reform filings with a signal)
    pb = pd.read_csv(ROOT / "data/processed/protection_block_20261128.csv", dtype={"rcept_no": str})
    post = pb[(pb.post == 1) & pb.S.notna()].copy()
    post["soft"] = (post.strength == 1).astype(float); post["binding"] = (post.strength >= 2).astype(float)   # strength 1 = soft/payout; 2–3 = horizon / charter (code/33)
    X, names = design_from_frame(post, ["soft", "binding"], year_fe=False); y = post.S.values.astype(float)
    dsoft = wild_boot_t(X, y, names.index("soft"), None, seed=6); dbind = wild_boot_t(X, y, names.index("binding"), None, seed=7)
    gap = post[post.strength == 1].S.mean() - post[post.strength == 0].S.mean()
    R["specs"]["D_protection_block_signal"] = {"n": int(len(post)), "n_by_group": {"none_or_recital": int((post.strength == 0).sum()), "soft": int(post.soft.sum()), "binding": int(post.binding.sum())}, "soft_vs_none": dsoft, "binding_vs_none": dbind, "mean_gap_soft_minus_none": float(gap)}
    R["checks"].append({"check": "identity D: soft-vs-none coefficient equals the mean gap of the strength groups", "pass": bool(abs(dsoft["coef"] - gap) < 1e-9), "detail": {"coef": round(dsoft["coef"], 4), "gap": round(float(gap), 4)}})
    print("D protection: n", len(post), "soft-none", round(dsoft["coef"], 3), "p_wild", dsoft["p_wild"], "| binding-none", round(dbind["coef"], 3), "p_wild", dbind["p_wild"], flush=True)

    # ---------------- E: rank regression spec 3 (code/19), year FE, clusters year / stock_code
    ev = pd.read_csv(ROOT / "data/processed/bhar_controls_events_20261025.csv", dtype={"rcept_no": str, "stock_code": str})
    d = ev.dropna(subset=["p_llm", "bhar1y_rank_in_year"]).copy()
    BASE = ["log_me", "log_bm", "mom6", "kosdaq"]; FIL = ["rel_size", "surv_lev", "relisting"]; IMP = ["log_me", "log_bm", "mom6", "rel_size", "surv_lev"]
    Xd = d[["p_llm"] + BASE + FIL].astype(float).copy()
    for cc in IMP:
        if Xd[cc].isna().any(): Xd[cc + "_miss"] = Xd[cc].isna().astype(float); Xd[cc] = Xd[cc].fillna(Xd[cc].median())
    for cc in Xd.columns:
        if cc not in ("kosdaq", "relisting") and not cc.endswith("_miss"): Xd[cc] = Xd[cc].clip(Xd[cc].quantile(0.01), Xd[cc].quantile(0.99))
    Xd = pd.concat([Xd, pd.get_dummies(d.year, prefix="y", drop_first=True, dtype=float)], axis=1); Xd = Xd.loc[:, Xd.nunique() > 1]; Xd.insert(0, "const", 1.0)
    X = Xd.values; names = list(Xd.columns); y = d.bhar1y_rank_in_year.values.astype(float); j = names.index("p_llm")
    yr = pd.factorize(d.year)[0]; fm = pd.factorize(d.stock_code)[0]
    e_y = wild_boot_t(X, y, j, yr, seed=8); e_f = wild_boot_t(X, y, j, fm, seed=9); e_h = wild_boot_t(X, y, j, None, seed=10)
    R["specs"]["E_rank_return_on_signal_spec3"] = {"n": int(len(d)), "coef": round(e_y["coef"], 4), "year_clusters": e_y, "firm_clusters": e_f, "hc_wild_by_observation": e_h}
    pube = json.load(open(ROOT / "results/bhar_controls_20261025.json"))["specs"]["bhar1y_rank"]["3_plus_filing_controls"]["p_llm"]["coef"]
    R["checks"].append({"check": "identity E: coefficient reproduces code/19 spec 3 (-0.195)", "pass": bool(abs(e_y["coef"] - pube) < 0.0015), "detail": {"here": round(e_y["coef"], 4), "published": pube, "n": int(len(d))}})
    print("E rank: n", len(d), "coef", round(e_y["coef"], 4), "| year G", e_y["G"], "p_wild", e_y["p_wild"], "| firm G", e_f["G"], "p_wild", e_f["p_wild"], "| HC wild", e_h["p_wild"], flush=True)

    # ---------------- expectation checks
    A = R["specs"]["A_did_2017_2026"]; Bq = R["specs"]["B_did_2001_2026"]; C = R["specs"]["C_moneyness_post_captive"]; D = R["specs"]["D_protection_block_signal"]; E = R["specs"]["E_rank_return_on_signal_spec3"]
    exp = {"A_year_in_[0.001,0.10]": 0.001 <= A["year_clusters"]["p_wild"] <= 0.10, "A_firm_in_[0.001,0.05]": 0.001 <= A["firm_clusters"]["p_wild"] <= 0.05,
           "B_year_le_0.02": Bq["year_clusters"]["p_wild"] <= 0.02, "C_in_[0.08,0.40]": 0.08 <= C["with_prereturn_controls"]["p_wild"] <= 0.40,
           "D_soft_in_[0.005,0.10]": 0.005 <= D["soft_vs_none"]["p_wild"] <= 0.10, "E_year_le_0.02": E["year_clusters"]["p_wild"] <= 0.02, "E_firm_le_0.02": E["firm_clusters"]["p_wild"] <= 0.02}
    R["expectation_check"] = {k: bool(v) for k, v in exp.items()}
    for k, v in exp.items(): R["checks"].append({"check": "expectation " + k, "pass": bool(v), "detail": None})
    R["n_pass"] = sum(c["pass"] for c in R["checks"]); R["n_checks"] = len(R["checks"])
    return R


def note(R: dict) -> None:
    L = [f"# Wild cluster bootstrap-t for the headline coefficients (MDE step 2, R1)\n", f"Generated {R['generated']} by `code/40_wild_cluster_bootstrap.py` → `results/wild_bootstrap_mde.json`. B = {B}.\n",
         "| Spec | n | Coefficient | Clusters (G) | Weights | analytic p (normal, CR1/HC1) | **wild bootstrap p** |", "|---|---|---|---|---|---|---|"]
    def row(lab, n, coef, r):
        L.append(f"| {lab} | {n} | {coef} | {r['G']} | {r['weights']} | {r['p_analytic_normal']:.3f} | **{r['p_wild']:.3f}** |")
    A = R["specs"]["A_did_2017_2026"]; row("A DiD 2017–2026, captive×post (pp)", A["n"], A["coef_pp"], A["year_clusters"]); row("A, firm clusters", A["n"], A["coef_pp"], A["firm_clusters"])
    Bq = R["specs"]["B_did_2001_2026"]; row("B DiD 2001–2026, captive×post (pp)", Bq["n"], Bq["coef_pp"], Bq["year_clusters"]); row("B, firm clusters", Bq["n"], Bq["coef_pp"], Bq["firm_clusters"])
    C = R["specs"]["C_moneyness_post_captive"]; row("C CAR on moneyness + pre-returns", C["n"], round(C["with_prereturn_controls"]["coef"], 3), C["with_prereturn_controls"]); row("C, no controls", C["n"], round(C["no_controls"]["coef"], 3), C["no_controls"])
    D = R["specs"]["D_protection_block_signal"]; row("D signal: soft − none", D["n"], round(D["soft_vs_none"]["coef"], 3), D["soft_vs_none"]); row("D signal: binding − none", D["n"], round(D["binding_vs_none"]["coef"], 3), D["binding_vs_none"])
    E = R["specs"]["E_rank_return_on_signal_spec3"]; row("E rank return on S, spec 3", E["n"], E["coef"], E["year_clusters"]); row("E, firm clusters", E["n"], E["coef"], E["firm_clusters"]); row("E, HC wild by observation", E["n"], E["coef"], E["hc_wild_by_observation"])
    L += ["", f"Size check (design A, null imposed, cluster-correlated errors, {R['size_check']['n_sim']} simulations): wild bootstrap rejects {R['size_check']['rejection_rate_wild_5pct']:.3f} at the 5 % level; analytic CR1 normal test rejects {R['size_check']['rejection_rate_analytic_cr1_normal_5pct']:.3f}.", "", "## Checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    for c in R["checks"]: L.append(f"| {c['check']} | {'PASS' if c['pass'] else 'FAIL'} | `{json.dumps(c['detail'])}` |")
    L.append(f"\n**{R['n_pass']} / {R['n_checks']} checks pass.** Reading rule: the manuscript reports the wild bootstrap p beside the analytic p for A, C, D and E; where they disagree on the 5 % verdict the text says so.")
    NOTE.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    R = run()
    OUT.write_text(json.dumps(R, indent=1, default=float), encoding="utf-8"); note(R)
    print(f"{R['n_pass']}/{R['n_checks']} checks pass; wrote {OUT.name}, {NOTE.name}")
