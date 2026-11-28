#!/usr/bin/env python3
"""
43_multiple_testing.py — Holm (family-wise) and Benjamini–Hochberg (FDR) adjustment of the p-values in the verdict ledger (MDE step 2, R4).

Families are the hypothesis blocks of the ledger (paper/tex_jifma/sec5_discussion.tex, Table 'Verdict ledger'); the inputs are the p-values
the manuscript prints, read from the generated macro file paper/tables/numbers.tex (so every input traces to a results JSON through the
generator). Printed values are rounded to three decimals and '<0.001' is entered as 0.001 — both make the adjusted p-values UPPER bounds.
Where the ledger prints a coefficient and a standard error instead of a p (H2 block rows), a two-sided normal p is formed from coef/se.
  H1 is graded by bootstrap intervals, not p-values; no adjustment is applied (stated).
  H2 (3 tests): signal on block; disposal on block; disposal on block given the signal.
  H3 (10 tests): announcement slope b_A; rank slope b_Y; level slope; early−never (MW, Welch); early−late (MW); late−never (MW);
                 rank on block; low vs high block medians (MW); S × low-block interaction.
  H4 (10 tests): DiD captive×post; mean S before/after; early share before/after; filing counts by type (Fisher); put slope 3-day and 21-day;
                 binding vs soft (MW, Fisher); soft vs none (MW, Fisher).
Identity control: Holm applied to a family of one returns the input; Holm on the vector (0.01, 0.02, 0.03) returns (0.03, 0.04, 0.04).

PRE-REGISTERED EXPECTATIONS (written 2026-11-25 before the first run):
  H3  survive Holm at 5 %: rank slope b_Y (0.004), early−never MW (0.001), low-vs-high medians (<0.001); the announcement slope b_A (0.041) does not
      (adjusted p > 0.10) — H3(a) then rests on its sign ('does not fall'), which is what the hypothesis states
  H2  signal on block (0.013) survives Holm within its family of three
  H4  survive: filing counts (<0.001) and the DiD (0.003); soft vs none Fisher (0.008) adjusted in [0.04, 0.10]; soft vs none MW (0.023) and the
      21-day put slope (0.033) do not survive
  [2026-11-28: the protection-block classification was corrected (code/33: longest block, form-change prefix, 양도); soft vs none Fisher is now
   0.016 printed / 0.128 adjusted and MW 0.020 / 0.14, so neither H4c contrast survives Holm; the 2026-11-24 range check is kept and fails]
Outputs: results/multiple_testing_mde.json, docs/MULTIPLE_TESTING_NOTE_mde.md
"""
from __future__ import annotations
import re, json, math, datetime as dt
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "multiple_testing_mde.json"; NOTE = ROOT / "docs" / "MULTIPLE_TESTING_NOTE_mde.md"


def macros() -> dict:
    t = (ROOT / "paper/tables/numbers.tex").read_text()
    return dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*?)\}\n", t))


def pval(s: str) -> tuple[float, bool]:
    s = s.replace("$", "").replace("\\", "").strip()
    if s.startswith("<"): return float(s[1:]), True
    return float(s), False


def normal_p(coef: str, se: str) -> float:
    c = float(coef.replace("$-$", "-").replace("$", "")); s = float(se)
    z = abs(c / s); return 2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2))))


def holm(p: np.ndarray) -> np.ndarray:
    m = len(p); order = np.argsort(p); adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * p[i]); running = max(running, val); adj[i] = running
    return adj


def bh(p: np.ndarray) -> np.ndarray:
    m = len(p); order = np.argsort(p); adj = np.empty(m); prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]; val = min(prev, p[i] * m / (rank + 1)); adj[i] = val; prev = val
    return adj


def run() -> dict:
    M = macros()
    R = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(), "source": "paper/tables/numbers.tex (generated from results/*.json by make_tables_jifma.py)", "families": {}, "checks": []}
    # identity controls for the adjustment functions
    R["checks"].append({"check": "Holm on a single p returns it", "pass": bool(abs(holm(np.array([0.037]))[0] - 0.037) < 1e-12), "detail": None})
    R["checks"].append({"check": "Holm on (0.01, 0.02, 0.03) = (0.03, 0.04, 0.04)", "pass": bool(np.allclose(holm(np.array([0.01, 0.02, 0.03])), [0.03, 0.04, 0.04])), "detail": holm(np.array([0.01, 0.02, 0.03])).round(4).tolist()})
    R["checks"].append({"check": "BH on (0.01, 0.02, 0.03) = (0.03, 0.03, 0.03)", "pass": bool(np.allclose(bh(np.array([0.01, 0.02, 0.03])), [0.03, 0.03, 0.03])), "detail": bh(np.array([0.01, 0.02, 0.03])).round(4).tolist()})

    def family(name, items):
        rows = []
        for label, macro_or_pair in items:
            if isinstance(macro_or_pair, tuple):
                p = normal_p(M[macro_or_pair[0]], M[macro_or_pair[1]]); bound = False; src = f"normal p from \\{macro_or_pair[0]} / \\{macro_or_pair[1]}"
            else:
                p, bound = pval(M[macro_or_pair]); src = f"\\{macro_or_pair}"
            rows.append({"test": label, "source_macro": src, "p_printed": p, "upper_bound_input": bound})
        p = np.array([r["p_printed"] for r in rows]); h = holm(p); q = bh(p)
        for r, hh, qq in zip(rows, h, q): r["p_holm"] = round(float(hh), 4); r["q_bh"] = round(float(qq), 4); r["survives_holm_5pct"] = bool(hh < 0.05)
        R["families"][name] = {"m": len(rows), "tests": rows}
        return {r["test"]: r for r in rows}

    H2 = family("H2_ownership", [("signal on block", "ScoreOnBlockP"), ("disposal on block", "BlockOnDisposedP"), ("disposal on block given signal", "BlockOnDisposedWithScoreP")])   # 2026-11-27 (focused review r2, D4): the printed HC1 p-values, not a normal approximation from coef/s.e.
    H3 = family("H3_market", [("announcement slope b_A", "AnnSYearFEP"), ("rank slope b_Y (spec 3, column 1, HC1)", "RankSpecThreeP"), ("level slope (market-adjusted BHAR)", "BenchMarketAdjustedPaperLevelP"),
                              ("early − never, MW", "BenchMarketAdjustedPaperEarlyNeverP"), ("early − never, Welch", "TimingEarlyNeverMktWelchP"), ("early − late, MW", "TimingEarlyLateP"), ("late − never, MW", "TimingLateNeverP"),
                              ("rank on block (H3c)", "RankOnBlockP"), ("low vs high block return distributions, MW (H3c)", "LowHighMWP"), ("S × low block interaction", "ScoreXLowP")])
    H4 = family("H4_reform", [("DiD captive × post (reception)", "DiDCxPP"), ("mean S before vs after", "ScorePrePostP"), ("early share before vs after", "EarlyPrePostP"), ("filing counts by type, Fisher", "FilFisherP"),
                              ("put slope, 3-day, reversal controls", "PutSlopeThreeCtrlP"), ("put slope, 21-day, reversal controls", "PutSlopeTwentyOneCtrlP"), ("binding vs soft, MW", "ProtBindSoftMWP"), ("binding vs soft, Fisher", "ProtBindSoftFisherP"),
                              ("soft vs none, MW", "ProtSoftNoneMWP"), ("soft vs none, Fisher", "ProtSoftNoneFisherP")])
    R["families"]["H1_legibility"] = {"note": "graded by bootstrap confidence intervals (increment and horizon difference); no p-value adjustment"}
    # expectation checks
    R["checks"] += [
        {"check": "H3: rank slope, early−never MW, low-vs-high medians survive Holm", "pass": bool(H3["rank slope b_Y (spec 3, column 1, HC1)"]["survives_holm_5pct"] and H3["early − never, MW"]["survives_holm_5pct"] and H3["low vs high block return distributions, MW (H3c)"]["survives_holm_5pct"]), "detail": {k: H3[k]["p_holm"] for k in ("rank slope b_Y (spec 3, column 1, HC1)", "early − never, MW", "low vs high block return distributions, MW (H3c)")}},
        {"check": "H3: announcement slope b_A does not survive (adjusted p > 0.10)", "pass": bool(H3["announcement slope b_A"]["p_holm"] > 0.10), "detail": {"p_holm": H3["announcement slope b_A"]["p_holm"]}},
        {"check": "H2: signal on block survives Holm", "pass": bool(H2["signal on block"]["survives_holm_5pct"]), "detail": {"p_holm": H2["signal on block"]["p_holm"]}},
        {"check": "H4: filing counts and DiD survive Holm", "pass": bool(H4["filing counts by type, Fisher"]["survives_holm_5pct"] and H4["DiD captive × post (reception)"]["survives_holm_5pct"]), "detail": {"fisher": H4["filing counts by type, Fisher"]["p_holm"], "did": H4["DiD captive × post (reception)"]["p_holm"]}},
        {"check": "H4: soft vs none Fisher adjusted in [0.04, 0.10] (2026-11-24 expectation for the 2026-11-10 classification; after the 2026-11-28 correction of code/33 the printed Fisher p is 0.016 and the adjusted value 0.128 — kept as written, fails by construction)", "pass": bool(0.04 <= H4["soft vs none, Fisher"]["p_holm"] <= 0.10), "detail": {"p_holm": H4["soft vs none, Fisher"]["p_holm"]}},
        {"check": "H4: soft vs none MW and 21-day put slope do not survive", "pass": bool(not H4["soft vs none, MW"]["survives_holm_5pct"] and not H4["put slope, 21-day, reversal controls"]["survives_holm_5pct"]), "detail": {"mw": H4["soft vs none, MW"]["p_holm"], "put21": H4["put slope, 21-day, reversal controls"]["p_holm"]}}]
    R["n_pass"] = sum(c["pass"] for c in R["checks"]); R["n_checks"] = len(R["checks"])
    return R


def note(R: dict) -> None:
    L = [f"# Multiple-testing adjustment of the verdict ledger (MDE step 2, R4)\n", f"Generated {R['generated']} by `code/43_multiple_testing.py` → `results/multiple_testing_mde.json`. Inputs: {R['source']}; printed p-values (3 d.p.; '<0.001' entered as 0.001) → adjusted values are upper bounds.\n"]
    for fam, v in R["families"].items():
        L.append(f"## {fam}" + (f" (m = {v['m']})" if "m" in v else "")); L.append("")
        if "note" in v: L.append(v["note"]); L.append(""); continue
        L += ["| Test | source | p (printed) | Holm p | BH q | survives Holm 5 % |", "|---|---|---|---|---|---|"]
        for r in v["tests"]: L.append(f"| {r['test']} | `{r['source_macro']}` | {r['p_printed']}{' (≤)' if r['upper_bound_input'] else ''} | {r['p_holm']} | {r['q_bh']} | {'yes' if r['survives_holm_5pct'] else 'no'} |")
        L.append("")
    L += ["## Checks", "", "| Check | Result | Detail |", "|---|---|---|"] + [f"| {c['check']} | {'PASS' if c['pass'] else 'FAIL'} | `{json.dumps(c['detail'])}` |" for c in R["checks"]]
    L.append(f"\n**{R['n_pass']} / {R['n_checks']} checks pass.** Reading rule: the ledger gains a 'Holm p' column; a clause whose printed p < 0.05 but Holm p ≥ 0.05 is graded 'conventional precision (unadjusted); direction only after family-wise adjustment'.")
    NOTE.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    R = run(); OUT.write_text(json.dumps(R, indent=1, default=float), encoding="utf-8"); note(R)
    for fam, v in R["families"].items():
        if "tests" in v:
            print(f"== {fam}"); [print(f"   {r['test']:42s} p {r['p_printed']:.3f}{'≤' if r['upper_bound_input'] else ' '} holm {r['p_holm']:.3f} bh {r['q_bh']:.3f} {'*' if r['survives_holm_5pct'] else ''}") for r in v["tests"]]
    print(f"{R['n_pass']}/{R['n_checks']} checks pass"); [print(("PASS " if c["pass"] else "FAIL ") + c["check"], "|", json.dumps(c["detail"])) for c in R["checks"]]
