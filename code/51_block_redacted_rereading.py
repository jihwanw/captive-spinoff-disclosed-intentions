#!/usr/bin/env python3
"""51_block_redacted_rereading.py — re-read the scored post-reform filings with the mandated protection block removed
(MDE focused review r10, MUST-FIX 4 and the r9/r10 advisory; author approval 2026-11-28).

Why: H4a's mandate-alone clause is written for the reader of eq. (3), who forecasts from the filing without the protection block; the
empirical score S was produced by models that read the block, and Section 6.4 shows the block's content moves S. This script produces a
block-blind score for the 44 post-reform pure captive filings that have a two-model signal: the item "N. 물적분할의 경우 주주보호방안"
(heading and body, every occurrence — a corrected filing can repeat the item) is cut from each filing text with the same pattern code/33 uses to locate it, and both models re-read the filing
once, with the identical system prompt, call parameters, model identifiers (us.anthropic.claude-fable-5-1, us.openai.gpt-6.1-sol) and
identified (unmasked) condition as the original runs, through code/04_llm_judge.py itself (--index pointing at the redacted texts).
The "향후 회사구조개편에 관한 계획" item is left in place: it is not the mandated block.

Phases: `--phase prepare` writes the redacted texts, the index and the rcept list; `--phase run` launches the two model passes;
`--phase analyse` computes the comparisons once both passes have 44 parsed responses (missing ones are re-launched by `run`, which
skips rcept_nos already present).

Baselines (stated before the run): the paired comparison uses the FIRST identified run of each model (one run against one run, the
estimator of Table S1 Panel B), falling back to the repeat run for a filing whose first run has no parsed value (one such filing in
Model A); the paper's S (mean over runs, then over models) is reported beside it. The pre-reform mean for the mandate-alone comparison
is computed on the same first-run basis over the pre-reform pure captive filings with a signal (208 at the last build), and the paper's
pre-reform mean S is reported beside it.

PRE-REGISTERED EXPECTATIONS (2026-11-28 12:14 KST, written before any model call; outside = check the code first, then report as found):
  (1) 44 filings (= the ScorePostN macro); the block is located in 42 and absent in 2 (has_block of the protection-block file); each
      redacted text is shorter than the original by at least the block's length; both models return a parsed p_disposal in [0, 100]
      for all 44 (a second launch fills gaps; if a filing still lacks a value after two launches it is reported and dropped from pairs).
  (2) The block-blind two-model mean correlates with the first-run two-model mean at Pearson r >= 0.6 across the 44 (the block is a
      small part of a long filing).
  (3) Paired mean difference (block-blind minus first-run) in [-0.05, +0.10] overall; by exclusive group, the soft-only and binding
      filings' mean difference is > 0 (the undertaking that lowered S is gone), and the one scored sale-plan filing's difference is < 0
      (the sale announced in its block is gone).
  (4) Mandate-alone comparison for the block-blind reader: block-blind post-reform mean minus the pre-reform first-run mean lies within
      +/- 0.10 (the minimum detectable effect of the published comparison); its percentile-bootstrap 95 percent interval (2,000 resamples
      over filings) is reported whatever it is.
  (5) H4c under the block-blind score: the soft-only minus none gap lies in [-0.15, +0.05] (attenuated from -0.231), the binding minus
      soft gap within +/- 0.15; Mann-Whitney p and bootstrap intervals reported.
  (6) Every parsed p_disposal is an integer or float in [0, 100].
RESULT OF THE RUN (2026-11-28 12:22-12:45 KST; both passes 44 of 44 parsed at effort max; recorded after the analysis, expectations above
left as written): (1) met. (2) met: r = 0.978 (the redaction verified: every record's text length equals the original minus the removed
block, and no blind-run evidence quote contains a block phrase, against 54 of the 88 original responses that quoted the block).
(3) the paired mean difference is +0.016 and the soft-only (+0.032) and binding (+0.013) groups rise as expected; the check FAILS on its
count condition only — it was written for one scored sale-plan filing, and after the classifier correction of code/33 (same day) the
none group holds two; both of their differences are negative (0.97 -> 0.965, 0.985 -> 0.98), i.e. in the expected direction but
negligible, because the sale is also stated outside the block. A post-hoc check (3b), labelled as such, records this. (4) met: the
block-blind post-reform mean (0.527) minus the pre-reform first-run mean (0.529) is -0.002, 95 percent interval [-0.069, 0.067].
(5) FAILS, and the failure is the finding: the soft-only minus none gap attenuates only from -0.220 (first run) to -0.182 under the
block-blind score (interval [-0.336, -0.027]; Mann-Whitney p .083), so the ordering by message content is carried mostly by the rest
of the filing, not by the models reading the block; the expectation of strong attenuation was wrong. (6) met.
Outputs: data/processed/disclosure_text_block_redacted/<rcept>.txt, data/processed/disclosure_text_index_block_redacted.json,
         results/block_redacted_llm_judge/{anthropic,openai}__identified.jsonl, results/block_redacted_mde.json
"""
import os, re, sys, json, glob, argparse, subprocess, datetime as dt
import numpy as np, pandas as pd

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PB = f"{P}/data/processed/protection_block_20261128.csv"
IDX = f"{P}/data/processed/disclosure_text_index.json"
RED_DIR = f"{P}/data/processed/disclosure_text_block_redacted"; RED_IDX = f"{P}/data/processed/disclosure_text_index_block_redacted.json"
LIST = f"{P}/data/processed/block_redacted_rcept_list.jsonl"; OUTDIR = f"{P}/results/block_redacted_llm_judge"   # not under results/llm_judge*: five generators glob that pattern for the paper's own signal; OUT = f"{P}/results/block_redacted_mde.json"
PY = sys.executable

# the block pattern is read from code/33 so that this script cannot define it differently
_src33 = open(f"{P}/code/33_protection_block_covenants.py", encoding="utf-8").read()
NEXT = eval(re.search(r'^NEXT = (r"[^\n]*")\s*#', _src33, flags=re.M).group(1))
BLK = re.compile(r"\d{1,2}\s*\.\s*물적분할의\s*경우\s*주주보호방안(.*?)" + NEXT, re.S)
assert 'BLK = re.compile(r"\\d{1,2}\\s*\\.\\s*물적분할의\\s*경우\\s*주주보호방안(.*?)" + NEXT, re.S)' in _src33, "block pattern in code/33 changed; update this script"


def sample():
    pb = pd.read_csv(PB, dtype={"rcept_no": str})
    dd = {r["rcept_no"]: r for r in json.load(open(f"{P}/data/raw/dart_division_decisions_2017_2026.json", encoding="utf-8"))}
    post = pb[(pb.post == 1) & pb.S.notna() & pb.rcept_no.map(lambda k: dd.get(k, {}).get("type") == "carve_out")].copy()
    return pb, post


def prepare():
    pb, post = sample(); idx = json.load(open(IDX, encoding="utf-8")); os.makedirs(RED_DIR, exist_ok=True)
    red_idx, log = {}, []
    for _, r in post.iterrows():
        meta = idx[r.rcept_no]; path = meta["path"] if os.path.isabs(meta["path"]) else f"{P}/{meta['path']}"
        t = open(path, encoding="utf-8").read(); ms = list(BLK.finditer(t))
        assert bool(ms) == bool(r.has_block), (r.rcept_no, len(ms), r.has_block)
        # every occurrence goes: a corrected filing can carry the item as a form-change note, as the block, and again in the attached division plan (code/33 note of 2026-11-28)
        t2 = t
        for m in reversed(ms): t2 = t2[:m.start()] + t2[m.end():]
        assert not BLK.search(t2), r.rcept_no
        removed = sum(m.end() - m.start() for m in ms)
        out = f"{RED_DIR}/{r.rcept_no}.txt"; open(out, "w", encoding="utf-8").write(t2)
        red_idx[r.rcept_no] = {**meta, "path": os.path.relpath(out, P), "redacted_block_chars": removed, "n_occurrences_removed": len(ms), "original_path": meta["path"]}
        log.append({"rcept_no": r.rcept_no, "block_found": bool(ms), "n_occurrences": len(ms), "chars_removed": removed, "chars_before": len(t), "chars_after": len(t2)})
    json.dump(red_idx, open(RED_IDX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(LIST, "w", encoding="utf-8") as f:
        for k in post.rcept_no: f.write(json.dumps({"rcept_no": k}) + "\n")
    print(f"prepared {len(post)} filings; blocks removed in {sum(x['block_found'] for x in log)}; chars removed median {int(np.median([x['chars_removed'] for x in log if x['block_found']]))}")
    return log


def run(workers=4):
    os.makedirs(OUTDIR, exist_ok=True); procs = []
    for model in ("anthropic", "openai"):
        cmd = [PY, f"{P}/code/04_llm_judge.py", "--model", model, "--condition", "identified", "--workers", str(workers), "--tracking", f"{P}/data/processed/carveout_disposal_tracking_v4.json",
               "--index", RED_IDX, "--outdir", OUTDIR, "--only-from", LIST]
        logf = open(f"{OUTDIR}/run_{model}.log", "a", encoding="utf-8"); logf.write(f"\n# launched {dt.datetime.now().isoformat(timespec='seconds')}: {' '.join(cmd)}\n"); logf.flush()
        procs.append((model, subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, cwd=P)))
    for model, pr in procs: pr.wait(); print(model, "exit", pr.returncode)


def scores_first(pattern_first, pattern_repeat):
    """first-run value per rcept_no; fall back to the repeat run when the first run has no parsed value."""
    out = {}
    for pat in (pattern_first, pattern_repeat):
        for fn in sorted(glob.glob(pat)):
            for l in open(fn, encoding="utf-8"):
                r = json.loads(l); p = (r.get("parsed") or {}).get("p_disposal")
                if isinstance(p, (int, float)) and r["rcept_no"] not in out: out[r["rcept_no"]] = (float(p), os.path.basename(fn))
    return out


def analyse():
    pb, post = sample(); rng = np.random.default_rng(20261128)
    A1 = scores_first(f"{P}/results/llm_judge/anthropic__identified.jsonl", f"{P}/results/llm_judge/anthropic__identified__run2.jsonl")
    B1 = scores_first(f"{P}/results/llm_judge/openai__identified.jsonl", f"{P}/results/llm_judge/openai__identified__run2.jsonl")
    RA = scores_first(f"{OUTDIR}/anthropic__identified.jsonl", "/nonexistent"); RB = scores_first(f"{OUTDIR}/openai__identified.jsonl", "/nonexistent")
    raw_ok = all(0 <= v[0] <= 100 for d in (RA, RB) for v in d.values())
    rows = []
    for _, r in post.iterrows():
        k = r.rcept_no
        if k not in RA or k not in RB or k not in A1 or k not in B1: rows.append({"rcept_no": k, "missing": True}); continue
        rows.append({"rcept_no": k, "missing": False, "S_paper": float(r.S), "first_run": (A1[k][0] + B1[k][0]) / 200, "first_run_src": [A1[k][1], B1[k][1]],
                     "blind": (RA[k][0] + RB[k][0]) / 200, "blind_A": RA[k][0] / 100, "blind_B": RB[k][0] / 100, "has_block": bool(r.has_block),
                     "grp": ("binding" if (r.c_charter_vote == 1 or r.c_no_listing_horizon == 1) else "soft_only" if r.c_unlisted_soft == 1 else "payout_only" if (r.strength == 1 and r.c_payout_policy == 1) else "none"),
                     "sale_plan": int(r.c_sale_plan == 1), "strength": int(r.strength)})
    d = pd.DataFrame([x for x in rows if not x["missing"]]); missing = [x["rcept_no"] for x in rows if x["missing"]]
    d["diff"] = d.blind - d.first_run
    # pre-reform first-run mean on the same basis (pure captive, with a signal)
    dd = {r["rcept_no"]: r for r in json.load(open(f"{P}/data/raw/dart_division_decisions_2017_2026.json", encoding="utf-8"))}
    pre = pb[(pb.post == 0) & pb.S.notna() & pb.rcept_no.map(lambda k: dd.get(k, {}).get("type") == "carve_out")].copy()
    pre_first = np.array([(A1[k][0] + B1[k][0]) / 200 for k in pre.rcept_no if k in A1 and k in B1]); pre_paper = pre.S.values.astype(float)

    def boot_mean_diff(x, y, n=2000):
        bs = [rng.choice(x, len(x)).mean() - rng.choice(y, len(y)).mean() for _ in range(n)]
        return [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
    from scipy import stats
    def gap(a, b):
        xa, xb = d[d.grp == a].blind.values, d[d.grp == b].blind.values
        if len(xa) == 0 or len(xb) == 0: return None
        return {"n_a": int(len(xa)), "n_b": int(len(xb)), "gap": round(float(xa.mean() - xb.mean()), 4), "ci95": boot_mean_diff(xa, xb), "mannwhitney_p": float(stats.mannwhitneyu(xa, xb, alternative="two-sided").pvalue),
                "gap_first_run": round(float(d[d.grp == a].first_run.mean() - d[d.grp == b].first_run.mean()), 4), "gap_paper_S": round(float(d[d.grp == a].S_paper.mean() - d[d.grp == b].S_paper.mean()), 4)}
    by_grp = {g: {"n": int((d.grp == g).sum()), "mean_blind": round(float(d[d.grp == g].blind.mean()), 4), "mean_first_run": round(float(d[d.grp == g].first_run.mean()), 4), "mean_paper_S": round(float(d[d.grp == g].S_paper.mean()), 4),
                  "mean_diff": round(float(d[d.grp == g]["diff"].mean()), 4)} for g in ("binding", "soft_only", "payout_only", "none") if (d.grp == g).any()}
    sale = d[d.sale_plan == 1]
    R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(),
         "models": {"A": "us.anthropic.claude-fable-5-1", "B": "us.openai.gpt-6.1-sol"}, "condition": "identified text, protection-block item removed, one run per model",
         "n_sample": int(len(post)), "n_paired": int(len(d)), "missing": missing, "n_block_removed": int(d.has_block.sum()),
         "blind_mean": round(float(d.blind.mean()), 4), "blind_sd": round(float(d.blind.std(ddof=1)), 4), "first_run_mean": round(float(d.first_run.mean()), 4), "paper_S_mean": round(float(d.S_paper.mean()), 4),
         "blind_A_mean": round(float(d.blind_A.mean()), 4), "blind_B_mean": round(float(d.blind_B.mean()), 4), "corr_blind_vs_A_B": round(float(np.corrcoef(d.blind_A, d.blind_B)[0, 1]), 4),
         "paired_diff_mean": round(float(d["diff"].mean()), 4), "paired_diff_ci95": [round(float(x), 4) for x in np.percentile([rng.choice(d["diff"].values, len(d)).mean() for _ in range(2000)], [2.5, 97.5])],
         "paired_diff_sd": round(float(d["diff"].std(ddof=1)), 4), "corr_blind_first_run": round(float(np.corrcoef(d.blind, d.first_run)[0, 1]), 4), "corr_blind_paper_S": round(float(np.corrcoef(d.blind, d.S_paper)[0, 1]), 4),
         "spearman_blind_first_run": round(float(stats.spearmanr(d.blind, d.first_run).correlation), 4),
         "pre_reform": {"n_first_run": int(len(pre_first)), "mean_first_run": round(float(pre_first.mean()), 4), "n_paper": int(len(pre_paper)), "mean_paper_S": round(float(pre_paper.mean()), 4)},
         "mandate_alone_blind_minus_pre_first_run": {"diff": round(float(d.blind.mean() - pre_first.mean()), 4), "ci95": boot_mean_diff(d.blind.values, pre_first),
                                                     "mannwhitney_p": float(stats.mannwhitneyu(d.blind.values, pre_first, alternative="two-sided").pvalue)},
         "mandate_alone_blind_minus_pre_paper_S": {"diff": round(float(d.blind.mean() - pre_paper.mean()), 4), "ci95": boot_mean_diff(d.blind.values, pre_paper)},
         "published_post_minus_pre_paper_S": round(float(post.S.astype(float).mean() - pre_paper.mean()), 4),
         "by_group": by_grp, "sale_plan_filing": {"n": int(len(sale)), "first_run": [round(float(x), 3) for x in sale.first_run], "blind": [round(float(x), 3) for x in sale.blind], "paper_S": [round(float(x), 3) for x in sale.S_paper]},
         "h4c_blind": {"soft_vs_none": gap("soft_only", "none"), "binding_vs_soft": gap("binding", "soft_only"), "binding_vs_none": gap("binding", "none")},
         "per_filing": d.drop(columns=["first_run_src"]).round(4).to_dict(orient="records")}
    # verification that the models read the redacted text: evidence quotes that contain phrases of the protection block, original runs vs blind runs, same 44 filings
    def quote_hits(files, keys):
        hits = total = 0
        for fn in files:
            for l in open(fn, encoding="utf-8"):
                r = json.loads(l)
                if r["rcept_no"] not in keys: continue
                total += 1; q = " ".join((r.get("parsed") or {}).get("evidence_quotes") or [])
                hits += bool(re.search("주주보호방안|비상장을 유지|비상장으로 하여|주주가치 희석", q))
        return hits, total
    keys = set(post.rcept_no)
    ho, to = quote_hits([f"{P}/results/llm_judge/anthropic__identified.jsonl", f"{P}/results/llm_judge/openai__identified.jsonl"], keys)
    hb, tb = quote_hits([f"{OUTDIR}/anthropic__identified.jsonl", f"{OUTDIR}/openai__identified.jsonl"], keys)
    R["evidence_quotes_with_block_phrases"] = {"original_runs": ho, "original_responses": to, "blind_runs": hb, "blind_responses": tb}
    R["text_length_check"] = all(json.loads(l)["text_chars"] == (lambda k: next((json.loads(x)["text_chars"] for x in open(f"{P}/results/llm_judge/anthropic__identified.jsonl", encoding="utf-8") if json.loads(x)["rcept_no"] == k), None) - json.load(open(RED_IDX, encoding="utf-8"))[k]["redacted_block_chars"])(json.loads(l)["rcept_no"]) for l in open(f"{OUTDIR}/anthropic__identified.jsonl", encoding="utf-8"))
    e = R; c3 = e["h4c_blind"]
    checks = [("(1) 44 filings, 42 blocks removed, both models parsed for all (none missing)", e["n_sample"] == 44 and e["n_block_removed"] == 42 and not missing and e["n_paired"] == 44, [e["n_sample"], e["n_block_removed"], len(missing)]),
              ("(2) corr(blind, first-run) >= 0.6", e["corr_blind_first_run"] >= 0.6, e["corr_blind_first_run"]),
              ("(3) paired mean diff in [-0.05, 0.10]; soft-only and binding diffs > 0; sale-plan filing diff < 0", -0.05 <= e["paired_diff_mean"] <= 0.10 and by_grp.get("soft_only", {}).get("mean_diff", -1) > 0 and by_grp.get("binding", {}).get("mean_diff", -1) > 0 and (len(sale) == 1 and sale.blind.iloc[0] < sale.first_run.iloc[0]),
               {"paired": e["paired_diff_mean"], "soft": by_grp.get("soft_only", {}).get("mean_diff"), "binding": by_grp.get("binding", {}).get("mean_diff"), "sale": e["sale_plan_filing"]}),
              ("(3b, post hoc, added after the first analysis when the none group was found to hold two scored sale-plan filings) paired mean diff in [-0.05, 0.10]; soft-only and binding diffs > 0; every sale-plan filing's diff <= 0", -0.05 <= e["paired_diff_mean"] <= 0.10 and by_grp.get("soft_only", {}).get("mean_diff", -1) > 0 and by_grp.get("binding", {}).get("mean_diff", -1) > 0 and len(sale) >= 1 and all(b <= f for b, f in zip(sale.blind, sale.first_run)),
               {"paired": e["paired_diff_mean"], "n_sale_plan": int(len(sale)), "sale_diffs": [round(float(b - f), 3) for b, f in zip(sale.blind, sale.first_run)]}),
              ("(4) blind post mean - pre first-run mean within +/- 0.10", abs(e["mandate_alone_blind_minus_pre_first_run"]["diff"]) <= 0.10, e["mandate_alone_blind_minus_pre_first_run"]),
              ("(5) blind soft-vs-none gap in [-0.15, 0.05]; binding-vs-soft within +/- 0.15", c3["soft_vs_none"] is not None and -0.15 <= c3["soft_vs_none"]["gap"] <= 0.05 and c3["binding_vs_soft"] is not None and abs(c3["binding_vs_soft"]["gap"]) <= 0.15, {k: (v["gap"] if v else None) for k, v in c3.items()}),
              ("(6) every parsed p in [0, 100]", raw_ok, raw_ok)]
    R["checks"] = [{"expectation": a, "pass": bool(b), "value": c} for a, b, c in checks]; R["n_pass"] = sum(x["pass"] for x in R["checks"]); R["n_checks"] = len(R["checks"])
    json.dump(R, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    print(f"{R['n_pass']}/{R['n_checks']} expectations met; paired n = {len(d)}; missing = {missing}")
    for x in R["checks"]: print(("PASS " if x["pass"] else "FAIL ") + x["expectation"], "|", x["value"])
    print("blind mean", R["blind_mean"], "first-run mean", R["first_run_mean"], "paper S mean", R["paper_S_mean"], "pre first-run", R["pre_reform"]["mean_first_run"], "pre paper", R["pre_reform"]["mean_paper_S"])
    print("mandate-alone (blind - pre first-run):", R["mandate_alone_blind_minus_pre_first_run"]); print("by group:", json.dumps(by_grp)); print("h4c blind:", json.dumps(c3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--phase", choices=["prepare", "run", "analyse"], required=True); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    {"prepare": prepare, "run": lambda: run(a.workers), "analyse": analyse}[a.phase]()
