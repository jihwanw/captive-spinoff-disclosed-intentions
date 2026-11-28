#!/usr/bin/env python3
"""45_nested_single_source_flags.py — does the M3 − M2 increment of the legibility ladder depend on how the purpose categories and
mention flags are formed? (MDE focused review r1, MUST-FIX 5: the published M1/M2 use the majority vote of all identified-condition
judgments of both models; the two models agree weakly on some flags (kappa 0.01 listing, 0.24 protection, 0.46 investor), so the
"form-only" rival should also be tested with flags from a single consistent source.)

Same Gate-1 sample, design, CV protocol and ladder as code/27 (which executes code/15's construction; RepeatedStratifiedKFold 5x50,
logistic C = 1, median imputation + missing flags, 1-99% clipping). Flag sources:
  all_majority   majority of all identified-condition judgments, both models (= code/27; identity control)
  model_a        majority of Model A's identified judgments only (us.anthropic.claude-fable-5-1)
  model_b        majority of Model B's identified judgments only (us.openai.gpt-6.1-sol)
  any_judgment   a category or flag is on if any identified judgment of either model records it (union)
For each source: M0 (financials; identical across sources), M1 (+7 purpose dummies), M2 (+5 mention flags), M3 (+logit S), the paired
bootstrap of M3 − M2 on the out-of-fold predictions (2,000 resamples, seed 7). The hand-coded Kang & Lee categories cannot be used:
their filing-level codes are not published (only Table 1 shares).

Pre-registered expectations (written 2026-11-27 before the first run; a value outside its range is checked for a bug before it is used):
  identity   all_majority reproduces results/nested_models_20261110.json ladder_pooled within 0.005 on M0..M3 (same seed, same n = 579)
  single     M2 under model_a and model_b each in [0.63, 0.72]; any_judgment M2 in [0.63, 0.74]
  increment  M3 − M2 in [0.05, 0.13] under every source; the 95% interval excludes 0 under every source
  if the increment falls below 0.03 under a single-model source, the result is reported as a failure of the H1 robustness, not as a bug
Output: results/nested_single_source_flags_mde.json
"""
import os, json, glob, datetime as dt, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
     "expectations_preregistered": __doc__.split("Pre-registered expectations")[1].split("Output:")[0].strip()}

# ---------------- A. the Gate-1 sample, by executing 15's own construction code (as code/27 does)
src = open(f"{P}/code/15_gate1_pooled.py", encoding="utf-8").read()
head = src.split("\ndef panel(")[0]
ns = {"__file__": f"{P}/code/15_gate1_pooled.py", "__name__": "gate1_sample"}
exec(compile(head, "15_gate1_pooled_head", "exec"), ns)
df, FIN, design, cv_auc = ns["df"], ns["FIN"], ns["design"], ns["cv_auc"]
y = df.y.values
assert len(df) == 579, len(df)

# ---------------- B. fact dummies by source
PURP = ["specialization", "efficiency", "sale_or_disposal", "fundraising_or_investment_attraction", "holding_company_or_group_restructuring", "regulatory_or_legal", "other"]
MENT = ["mentions_listing_or_ipo", "mentions_external_investment_or_strategic_investor", "mentions_sale_or_buyer", "mentions_shareholder_protection_measures", "appraisal_rights_mentioned"]
MODEL_A, MODEL_B = "us.anthropic.claude-fable-5-1", "us.openai.gpt-6.1-sol"
judg = []   # one row per identified-condition judgment with facts
for f in glob.glob(f"{P}/results/llm_judge/*identified*.jsonl") + glob.glob(f"{P}/results/llm_judge_2001_2016/*identified*.jsonl"):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l); fa = (r.get("parsed") or {}).get("facts")
        if not isinstance(fa, dict): continue
        cats = fa.get("stated_purpose_categories") or []
        judg.append({"rcept_no": r["rcept_no"], "model": r.get("model"), **{f"p_{c}": int(c in cats) for c in PURP}, **{f"m_{m}": int(bool(fa.get(m))) for m in MENT}})
J = pd.DataFrame(judg)
assert set(J.model.unique()) == {MODEL_A, MODEL_B}, J.model.unique()
R["judgments"] = {"n_judgments": int(len(J)), "by_model": J.model.value_counts().to_dict(), "filings": int(J.rcept_no.nunique())}
PD = [f"d_{c}" for c in PURP]; MD = [f"d_{m}" for m in MENT]
def dummies(sub, rule):
    g = sub.groupby("rcept_no")[[f"p_{c}" for c in PURP] + [f"m_{m}" for m in MENT]]
    agg = g.mean() if rule == "majority" else g.max()
    out = pd.DataFrame(index=agg.index)
    for c in PURP: out[f"d_{c}"] = (agg[f"p_{c}"] >= 0.5).astype(int) if rule == "majority" else agg[f"p_{c}"].astype(int)
    for m in MENT: out[f"d_{m}"] = (agg[f"m_{m}"] >= 0.5).astype(int) if rule == "majority" else agg[f"m_{m}"].astype(int)
    return out.reset_index()
SOURCES = {"all_majority": dummies(J, "majority"), "model_a": dummies(J[J.model == MODEL_A], "majority"), "model_b": dummies(J[J.model == MODEL_B], "majority"), "any_judgment": dummies(J, "any")}

# ---------------- C. the ladder under each source
df["logit_S"] = np.log(df.p_llm.clip(0.01, 0.99) / (1 - df.p_llm.clip(0.01, 0.99)))
X0 = design(df, FIN); auc_M0, oof_M0 = cv_auc(X0, y)
R["ladders"] = {}
rng_seed = 7
for name, facts in SOURCES.items():
    d = df.merge(facts, on="rcept_no", how="left")
    assert d[PD + MD].notna().all().all(), f"{name}: a Gate-1 filing lacks facts"
    ladder = {"M0_financial": FIN, "M1_plus_purpose": FIN + PD, "M2_plus_mentions": FIN + PD + MD, "M3_plus_signal": FIN + PD + MD + ["logit_S"]}
    out, oofs = {}, {}
    for k, cols in ladder.items():
        X = design(d, cols); auc, oof = cv_auc(X, y); oofs[k] = oof; out[k] = {"n_features": int(X.shape[1]), "cv_auc": round(float(auc), 4)}
    rng = np.random.default_rng(rng_seed); deltas = []
    for _ in range(2000):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i])) < 2: continue
        deltas.append(roc_auc_score(y[i], oofs["M3_plus_signal"][i]) - roc_auc_score(y[i], oofs["M2_plus_mentions"][i]))
    out["increment_M3_M2"] = {"point": round(out["M3_plus_signal"]["cv_auc"] - out["M2_plus_mentions"]["cv_auc"], 4), "ci95": [round(float(np.percentile(deltas, 2.5)), 4), round(float(np.percentile(deltas, 97.5)), 4)]}
    out["share_flagged"] = {c: round(float(d[c].mean()), 3) for c in PD + MD}
    R["ladders"][name] = out
    print(f"[{name}] " + " | ".join(f"{k}={v['cv_auc']}" for k, v in out.items() if isinstance(v, dict) and "cv_auc" in v) + f" | M3-M2 {out['increment_M3_M2']}", flush=True)

# ---------------- D. checks against the pre-registered ranges
pub = json.load(open(f"{P}/results/nested_models_20261110.json", encoding="utf-8"))["ladder_pooled"]
am = R["ladders"]["all_majority"]
checks = [{"check": "identity: all_majority reproduces nested_models_20261110 ladder within 0.005", "pass": all(abs(am[k]["cv_auc"] - pub[k]["cv_auc"]) <= 0.005 for k in ("M0_financial", "M1_plus_purpose", "M2_plus_mentions", "M3_plus_signal")),
           "detail": {k: [am[k]["cv_auc"], pub[k]["cv_auc"]] for k in ("M0_financial", "M1_plus_purpose", "M2_plus_mentions", "M3_plus_signal")}}]
for name in ("model_a", "model_b"):
    checks.append({"check": f"single-model M2 in [0.63, 0.72] ({name})", "pass": 0.63 <= R["ladders"][name]["M2_plus_mentions"]["cv_auc"] <= 0.72, "detail": R["ladders"][name]["M2_plus_mentions"]["cv_auc"]})
checks.append({"check": "any_judgment M2 in [0.63, 0.74]", "pass": 0.63 <= R["ladders"]["any_judgment"]["M2_plus_mentions"]["cv_auc"] <= 0.74, "detail": R["ladders"]["any_judgment"]["M2_plus_mentions"]["cv_auc"]})
for name, out in R["ladders"].items():
    inc = out["increment_M3_M2"]
    checks.append({"check": f"M3 - M2 in [0.05, 0.13] and interval excludes 0 ({name})", "pass": 0.05 <= inc["point"] <= 0.13 and inc["ci95"][0] > 0, "detail": inc})
R["checks"] = checks; R["n_pass"] = sum(c["pass"] for c in checks); R["n_checks"] = len(checks)
out = f"{P}/results/nested_single_source_flags_mde.json"; json.dump(R, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"checks {R['n_pass']}/{R['n_checks']} -> {out}")
for c in checks: print(("PASS " if c["pass"] else "FAIL ") + c["check"], c["detail"])
