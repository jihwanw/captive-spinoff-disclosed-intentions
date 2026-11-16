#!/usr/bin/env python3
"""39_nested_grouped_cv.py — the nested ladder M0–M3 with parent-grouped folds and fold-contained preprocessing (JIFMA focused review
rounds 7–8, MUST-FIX: the published ladder of code/27 stratifies folds at the division level, so a parent with several divisions can sit in
both the training and the held-out fold, and median imputation / 1–99 percent clipping are fitted on the full sample before splitting).

Same Gate-1 sample, features and model as code/27 (its data construction is executed, not re-implemented): logistic regression C = 1 on
standardised features; M0 financial baseline, M1 + purpose categories, M2 + mention flags, M3 + logit(S). Changes here only:
  (a) folds: StratifiedGroupKFold(5), groups = the parent's DART corp_code (from the two tracking files), 50 repeats with different shuffles;
  (b) preprocessing inside the training fold: medians for imputation, missing indicators, and the 1st/99th-percentile clipping bounds are
      fitted on the training fold and applied to the held-out fold; standardisation inside the pipeline as before;
  (c) uncertainty: the M3 - M2 (and other) increments get a cluster bootstrap by parent (2,000 resamples of parents with replacement) on
      the repeat-averaged out-of-fold predictions, beside the division-level bootstrap of code/27.
Generalisation target stated: a division by a parent not in the training data (grouped folds) rather than a division of a possibly
already-seen parent (division-level folds).
Pre-registered expectations (2026-11-16, before running): grouped, fold-contained M3 - M2 increment within +-0.02 of the published +0.091 and
its cluster-bootstrap 95% interval excluding zero; cv AUCs of every rung within +-0.02 of code/27's (M0 0.587, M1 0.667, M2 0.680, M3 0.770);
the repeated-parent share is about 20 percent of events, so grouping should move little.
Outputs: results/nested_grouped_cv_<stamp>.json
"""
import os, json, datetime as dt, numpy as np, pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); STAMP = os.environ.get("RUN_STAMP", dt.date.today().strftime("%Y%m%d"))
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("Pre-registered expectations")[1].split("Outputs:")[0].strip()}

# ---- data: execute code/27 up to its ladder (which itself executes code/15's sample construction)
src = open(f"{P}/code/27_nested_models_signal_decomposition.py", encoding="utf-8").read()
head = src.split("\n# ---------------- D. the ladder")[0]
ns = {"__file__": f"{P}/code/27_nested_models_signal_decomposition.py", "__name__": "nested_head"}
exec(compile(head, "27_head", "exec"), ns)
df, FIN, PD, MD = ns["df"].copy(), ns["FIN"], ns["PD"], ns["MD"]
df["logit_S"] = np.log(df.p_llm.clip(0.01, 0.99) / (1 - df.p_llm.clip(0.01, 0.99)))
corp = {}
for f in (f"{P}/data/processed/carveout_disposal_tracking_2001_2016.json", f"{P}/data/processed/carveout_disposal_tracking_v4.json"):
    for r in json.load(open(f, encoding="utf-8")):
        if r.get("corp_code"): corp[r["rcept_no"]] = str(r["corp_code"])
df["parent"] = df.rcept_no.map(corp)
assert df.parent.notna().all(), f"{int(df.parent.isna().sum())} divisions without a parent id"
y = df.y.values; groups = df.parent.values
vc = df.parent.value_counts()
R["sample"] = {"n": int(len(df)), "parents": int(vc.size), "parents_with_2plus": int((vc >= 2).sum()), "events_of_parents_with_2plus": int(vc[vc >= 2].sum()), "share_events_repeated_parent": round(float(vc[vc >= 2].sum() / len(df)), 3)}
print("sample:", R["sample"], flush=True)

LADDER = {"M0_financial": FIN, "M1_plus_purpose": FIN + PD, "M2_plus_mentions": FIN + PD + MD, "M3_plus_signal": FIN + PD + MD + ["logit_S"]}

def fit_fold(Xtr_raw, Xte_raw):
    """fold-contained preprocessing: medians, missing indicators and clipping bounds from the training fold only"""
    Xtr = Xtr_raw.astype(float).copy(); Xte = Xte_raw.astype(float).copy()
    for c in list(Xtr.columns):
        if Xtr[c].isna().any() or Xte[c].isna().any():
            med = Xtr[c].median(); Xtr[c + "_miss"] = Xtr[c].isna().astype(int); Xte[c + "_miss"] = Xte[c].isna().astype(int); Xtr[c] = Xtr[c].fillna(med); Xte[c] = Xte[c].fillna(med)
    keep = [c for c in Xtr.columns if Xtr[c].nunique(dropna=False) > 1]; Xtr, Xte = Xtr[keep], Xte[keep]
    lo, hi = Xtr.quantile(0.01), Xtr.quantile(0.99); Xtr = Xtr.clip(lower=lo, upper=hi, axis=1); Xte = Xte.clip(lower=lo, upper=hi, axis=1)
    return Xtr, Xte

def grouped_cv(cols, n_rep=50):
    oof = np.full((n_rep, len(y)), np.nan)
    for rep in range(n_rep):
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=rep)
        for tr, te in sgkf.split(df[cols], y, groups):
            Xtr, Xte = fit_fold(df.iloc[tr][cols], df.iloc[te][cols])
            mdl = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(Xtr, y[tr]); oof[rep, te] = mdl.predict_proba(Xte)[:, 1]
    assert not np.isnan(oof).any()
    avg = oof.mean(axis=0); return float(roc_auc_score(y, avg)), avg

out, oofs = {}, {}
for name, cols in LADDER.items():
    auc, oof = grouped_cv(cols); oofs[name] = oof; out[name] = {"cv_auc_grouped": round(auc, 4)}; print(f"{name}: grouped cv AUC {auc:.4f}", flush=True)
pairs = [("M1_plus_purpose", "M0_financial"), ("M2_plus_mentions", "M1_plus_purpose"), ("M3_plus_signal", "M2_plus_mentions"), ("M3_plus_signal", "M0_financial")]
rng = np.random.default_rng(7); parents = df.parent.unique(); idx_by_parent = {p_: np.where(groups == p_)[0] for p_ in parents}
d_cluster = {f"{a}-{b}": [] for a, b in pairs}; d_division = {f"{a}-{b}": [] for a, b in pairs}
for _ in range(2000):
    ps = rng.choice(parents, size=len(parents), replace=True); i = np.concatenate([idx_by_parent[p_] for p_ in ps])
    j = rng.integers(0, len(y), len(y))
    for a, b in pairs:
        if len(set(y[i])) > 1: d_cluster[f"{a}-{b}"].append(roc_auc_score(y[i], oofs[a][i]) - roc_auc_score(y[i], oofs[b][i]))
        if len(set(y[j])) > 1: d_division[f"{a}-{b}"].append(roc_auc_score(y[j], oofs[a][j]) - roc_auc_score(y[j], oofs[b][j]))
out["increments"] = {k: {"point": round(out[k.split("-")[0]]["cv_auc_grouped"] - out[k.split("-")[1]]["cv_auc_grouped"], 4),
                         "ci95_cluster_bootstrap_by_parent": [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)],
                         "ci95_division_bootstrap": [round(float(np.percentile(d_division[k], 2.5)), 4), round(float(np.percentile(d_division[k], 97.5)), 4)]} for k, v in d_cluster.items()}
ref = json.load(open(f"{P}/results/nested_models_20261110.json"))["ladder_pooled"]
out["published_division_level"] = {k: {"cv_auc": ref[k]["cv_auc"]} for k in LADDER} | {"increment_M3_M2": ref["increments"]["M3_plus_signal-M2_plus_mentions"]}
inc = out["increments"]["M3_plus_signal-M2_plus_mentions"]
R["ladder_grouped"] = out
R["expectation_check"] = {"m3_m2_within_0.02_of_published": bool(abs(inc["point"] - ref["increments"]["M3_plus_signal-M2_plus_mentions"]["point"]) <= 0.02),
                          "m3_m2_cluster_ci_excludes_zero": bool(inc["ci95_cluster_bootstrap_by_parent"][0] > 0),
                          "rungs_within_0.02": {k: bool(abs(out[k]["cv_auc_grouped"] - ref[k]["cv_auc"]) <= 0.02) for k in LADDER},
                          "repeated_parent_share_about_0.2": bool(0.1 <= R["sample"]["share_events_repeated_parent"] <= 0.3)}
print(json.dumps({"increments": out["increments"], "expectation_check": R["expectation_check"]}, indent=1), flush=True)
json.dump(R, open(f"{P}/results/nested_grouped_cv_{STAMP}.json", "w"), ensure_ascii=False, indent=1, default=str)
print("wrote", f"results/nested_grouped_cv_{STAMP}.json")
