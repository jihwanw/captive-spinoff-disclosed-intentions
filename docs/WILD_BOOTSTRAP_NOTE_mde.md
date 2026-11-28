# Wild cluster bootstrap-t for the headline coefficients (MDE step 2, R1)

Generated 2026-11-28T12:19:06 by `code/40_wild_cluster_bootstrap.py` → `results/wild_bootstrap_mde.json`. B = 9999.

| Spec | n | Coefficient | Clusters (G) | Weights | analytic p (normal, CR1/HC1) | **wild bootstrap p** |
|---|---|---|---|---|---|---|
| A DiD 2017–2026, captive×post (pp) | 279 | 6.449 | 10 | Webb six-point | 0.000 | **0.011** |
| A, firm clusters | 279 | 6.449 | 248 | Rademacher | 0.003 | **0.005** |
| B DiD 2001–2026, captive×post (pp) | 762 | 7.57 | 26 | Rademacher | 0.000 | **0.010** |
| B, firm clusters | 762 | 7.57 | 576 | Rademacher | 0.000 | **0.000** |
| C CAR on moneyness + pre-returns | 33 | 0.593 | 33 | Rademacher (by observation) | 0.141 | **0.292** |
| C, no controls | 33 | 0.389 | 33 | Rademacher (by observation) | 0.172 | **0.266** |
| D signal: soft − none | 44 | -0.209 | 44 | Rademacher (by observation) | 0.015 | **0.032** |
| D signal: binding − none | 44 | -0.182 | 44 | Rademacher (by observation) | 0.072 | **0.099** |
| E rank return on S, spec 3 | 559 | -0.195 | 24 | Rademacher | 0.000 | **0.001** |
| E, firm clusters | 559 | -0.195 | 443 | Rademacher | 0.004 | **0.004** |
| E, HC wild by observation | 559 | -0.195 | 559 | Rademacher (by observation) | 0.004 | **0.005** |

Size check (design A, null imposed, cluster-correlated errors, 300 simulations): wild bootstrap rejects 0.063 at the 5 % level; analytic CR1 normal test rejects 0.103.

## Checks

| Check | Result | Detail |
|---|---|---|
| identity A: coefficient reproduces code/32 (+6.449 pp) | PASS | `{"here": 6.449, "published": 6.449}` |
| size: wild bootstrap rejects 2–9 % under the null (G = 10) | PASS | `{"n_sim": 300, "rejection_rate_wild_5pct": 0.06333333333333334, "rejection_rate_analytic_cr1_normal_5pct": 0.10333333333333333, "G": 10}` |
| identity C: slope reproduces code/32 (0.5928, n 33) | PASS | `{"here": 0.5928, "published": 0.5928, "n": 33}` |
| identity D: soft-vs-none coefficient equals the mean gap of the strength groups | PASS | `{"coef": -0.2088, "gap": -0.2088}` |
| identity E: coefficient reproduces code/19 spec 3 (-0.195) | PASS | `{"here": -0.195, "published": -0.195, "n": 559}` |
| expectation A_year_in_[0.001,0.10] | PASS | `null` |
| expectation A_firm_in_[0.001,0.05] | PASS | `null` |
| expectation B_year_le_0.02 | PASS | `null` |
| expectation C_in_[0.08,0.40] | PASS | `null` |
| expectation D_soft_in_[0.005,0.10] | PASS | `null` |
| expectation E_year_le_0.02 | PASS | `null` |
| expectation E_firm_le_0.02 | PASS | `null` |

**12 / 12 checks pass.** Reading rule: the manuscript reports the wild bootstrap p beside the analytic p for A, C, D and E; where they disagree on the 5 % verdict the text says so.
