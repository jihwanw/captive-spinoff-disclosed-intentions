# Multiple-testing adjustment of the verdict ledger (MDE step 2, R4)

Generated 2026-11-28T12:18:51 by `code/43_multiple_testing.py` → `results/multiple_testing_mde.json`. Inputs: paper/tables/numbers.tex (generated from results/*.json by make_tables_jifma.py); printed p-values (3 d.p.; '<0.001' entered as 0.001) → adjusted values are upper bounds.

## H2_ownership (m = 3)

| Test | source | p (printed) | Holm p | BH q | survives Holm 5 % |
|---|---|---|---|---|---|
| signal on block | `\ScoreOnBlockP` | 0.013 | 0.039 | 0.039 | yes |
| disposal on block | `\BlockOnDisposedP` | 0.474 | 0.948 | 0.588 | no |
| disposal on block given signal | `\BlockOnDisposedWithScoreP` | 0.588 | 0.948 | 0.588 | no |

## H3_market (m = 10)

| Test | source | p (printed) | Holm p | BH q | survives Holm 5 % |
|---|---|---|---|---|---|
| announcement slope b_A | `\AnnSYearFEP` | 0.041 | 0.287 | 0.1025 | no |
| rank slope b_Y (spec 3, column 1, HC1) | `\RankSpecThreeP` | 0.004 | 0.032 | 0.0133 | yes |
| level slope (market-adjusted BHAR) | `\BenchMarketAdjustedPaperLevelP` | 0.283 | 0.78 | 0.3144 | no |
| early − never, MW | `\BenchMarketAdjustedPaperEarlyNeverP` | 0.001 | 0.01 | 0.005 | yes |
| early − never, Welch | `\TimingEarlyNeverMktWelchP` | 0.091 | 0.455 | 0.1517 | no |
| early − late, MW | `\TimingEarlyLateP` | 0.143 | 0.572 | 0.2043 | no |
| late − never, MW | `\TimingLateNeverP` | 0.26 | 0.78 | 0.3144 | no |
| rank on block (H3c) | `\RankOnBlockP` | 0.062 | 0.372 | 0.124 | no |
| low vs high block return distributions, MW (H3c) | `\LowHighMWP` | 0.001 (≤) | 0.01 | 0.005 | yes |
| S × low block interaction | `\ScoreXLowP` | 0.517 | 0.78 | 0.517 | no |

## H4_reform (m = 10)

| Test | source | p (printed) | Holm p | BH q | survives Holm 5 % |
|---|---|---|---|---|---|
| DiD captive × post (reception) | `\DiDCxPP` | 0.003 | 0.027 | 0.015 | yes |
| mean S before vs after | `\ScorePrePostP` | 0.616 | 1.0 | 0.6844 | no |
| early share before vs after | `\EarlyPrePostP` | 1.0 | 1.0 | 1.0 | no |
| filing counts by type, Fisher | `\FilFisherP` | 0.001 (≤) | 0.01 | 0.01 | yes |
| put slope, 3-day, reversal controls | `\PutSlopeThreeCtrlP` | 0.141 | 0.705 | 0.235 | no |
| put slope, 21-day, reversal controls | `\PutSlopeTwentyOneCtrlP` | 0.033 | 0.198 | 0.066 | no |
| binding vs soft, MW | `\ProtBindSoftMWP` | 0.611 | 1.0 | 0.6844 | no |
| binding vs soft, Fisher | `\ProtBindSoftFisherP` | 0.603 | 1.0 | 0.6844 | no |
| soft vs none, MW | `\ProtSoftNoneMWP` | 0.02 | 0.14 | 0.05 | no |
| soft vs none, Fisher | `\ProtSoftNoneFisherP` | 0.016 | 0.128 | 0.05 | no |

## H1_legibility

graded by bootstrap confidence intervals (increment and horizon difference); no p-value adjustment

## Checks

| Check | Result | Detail |
|---|---|---|
| Holm on a single p returns it | PASS | `null` |
| Holm on (0.01, 0.02, 0.03) = (0.03, 0.04, 0.04) | PASS | `[0.03, 0.04, 0.04]` |
| BH on (0.01, 0.02, 0.03) = (0.03, 0.03, 0.03) | PASS | `[0.03, 0.03, 0.03]` |
| H3: rank slope, early−never MW, low-vs-high medians survive Holm | PASS | `{"rank slope b_Y (spec 3, column 1, HC1)": 0.032, "early \u2212 never, MW": 0.01, "low vs high block return distributions, MW (H3c)": 0.01}` |
| H3: announcement slope b_A does not survive (adjusted p > 0.10) | PASS | `{"p_holm": 0.287}` |
| H2: signal on block survives Holm | PASS | `{"p_holm": 0.039}` |
| H4: filing counts and DiD survive Holm | PASS | `{"fisher": 0.01, "did": 0.027}` |
| H4: soft vs none Fisher adjusted in [0.04, 0.10] (2026-11-24 expectation for the 2026-11-10 classification; after the 2026-11-28 correction of code/33 the printed Fisher p is 0.016 and the adjusted value 0.128 — kept as written, fails by construction) | FAIL | `{"p_holm": 0.128}` |
| H4: soft vs none MW and 21-day put slope do not survive | PASS | `{"mw": 0.14, "put21": 0.198}` |

**8 / 9 checks pass.** Reading rule: the ledger gains a 'Holm p' column; a clause whose printed p < 0.05 but Holm p ≥ 0.05 is graded 'conventional precision (unadjusted); direction only after family-wise adjustment'.
