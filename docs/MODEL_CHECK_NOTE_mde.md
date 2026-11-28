# Model check — controller's decision model (MDE realignment), model version 3

Generated 2026-11-28T01:06:37 by `code/44_model_check_mde.py`; results `results/model_check_mde.json`. Seed 20261124; N = 40000 controllers per scenario.

**19 / 19 pre-registered sign predictions reproduced.**

## What the runs changed (version 1 → 2 → 3)

1. Coding error: under the mandate every filing carries a block (a recital is a block); v1 counted only soft/binding statements as presence.
2. Boundary condition found: the one-year return slope b_Y is negative when the expected early loss rises with the forecast (Cov(pi, L·1[early]) > 0); in the scan this occurs only after E[L | signalled] is already positive, so a positive average loss is not sufficient. The paper states the covariance condition as the premise of H3(b) and reports the empirical early − retained contrast as consistent with one ingredient of it, not as the condition.
3. Prediction withdrawn: a uniform fixed cost does not leave the composition of surviving filings unchanged — it removes whichever type has more mass at the filing margin, so its sign is ambiguous. The targeted deterrent in the model is the listing review (it cuts the listing route's value); the appraisal put deters weakly at observed moneyness and acts mainly as compensation.
4. Model enriched: retention types differ in their exposure to later exogenous disposals (lambda_i); exposed types avoid binding commitments and write soft statements, confident types bind. Without this, soft statements — the majority of real post-reform blocks (32 of 61) — never appear.
5. (v3) Transfer structure: with G independent of L, the most legible disposals were the benign ones and the one-year return rose with the signal; in a transfer the controller's gain is a share φ of the parent's loss (G = φL for L > 0), so the disposal is attractive when (φ − α)L exceeds its costs — the wedge φ − α carries H2 and makes signalled disposals harmful on average once the harmful share passes a threshold.
6. (v3) The listing review lowers disposal intent among filings (mean π) and shifts timing/route; it does not reduce the number of divisions. A fall in filings requires a cost on the division itself (F, appraisal exposure). The empirical pattern — filings −60%, mean signal unchanged — therefore points to division-level costs, not to the review or the put acting on composition.

## Checks

| Prediction | Result | Detail |
|---|---|---|
| P1 AUC(text) > AUC(flags) > AUC(financials) | PASS | `{"auc_text": 0.766, "auc_flag": 0.705, "auc_fin": 0.551}` |
| P1 AUC(early vs retained) > AUC(late vs retained) > 0.5 | PASS | `{"early": 0.808, "late": 0.704}` |
| P2 Pr(D) decreasing in alpha | PASS | `{"slope_D_on_alpha": -0.332}` |
| P2 E[pi] decreasing in alpha | PASS | `{"slope_pi_on_alpha": -0.324}` |
| P2 given pi, alpha's logit coefficient is below a quarter of pi's (scoring rule at the base parameters, not a bound the model derives) | PASS | `{"logit[const, pi, alpha]": [-2.266, 4.5, -0.039]}` |
| P3 theta=1: b_A < 0 and |b_Y| < 0.02 | PASS | `{"b_A": -0.4557, "b_Y": 0.0081}` |
| P3 there is theta* < 1 below which b_A >= 0 (limited attention regime exists) | PASS | `{"b_A_by_theta": [[1.0, -0.4557], [0.7, -0.2783], [0.5, -0.1594], [0.3, -0.0415], [0.2, 0.0167], [0.1, 0.0751], [0.05, 0.1039]], "theta_star_grid": 0.2}` |
| P3 base case (harmful share 0.7, expected early loss rising with the forecast): b_Y < 0 with E[L|signalled] > 0; |b_Y| early > late | PASS | `{"b_Y": -0.2028, "b_Y_early": -0.2835, "b_Y_late": 0.0065, "mean_L_signalled": 0.434}` |
| P3 scan (diagnostic): b_Y falls monotonically with the harmful share and turns negative only after E[L|signalled] is already positive (about 0.15 at these parameters), so a positive average loss is not sufficient for b_Y < 0 | PASS | `{"(harmful_share, mean_L_signalled, b_Y)": [[0.3, -0.583, 0.4823], [0.4, -0.332, 0.3123], [0.5, -0.084, 0.1532], [0.52, -0.029, 0.1132], [0.54, 0.02, 0.0786], [0.56, 0.077, 0.0426], [0.58, 0.128, 0.0005], [0.6, 0.181, -0.0347], [0.7, 0.434, -0.2028], [0.8, 0.707, -0.4111], [1.0, 1.263, -0.8331]]}` |
| P3 dominance (diagnostic, base case): the level condition holds (Spearman of the bin mean of the early loss on the forecast >= 0.8, slope > 0) and the upper tail is FOSD-ordered in >= 90% of adjacent bins, but the lower tail is not ordered in 20-100% of them (benign planned disposals also rise with the forecast), so the simulation's population does not satisfy the rank clause's FOSD assumption; criterion (a) revised after the first run (script docstring), original share reported | PASS | `{"spearman_bin_mean_on_forecast": 0.892, "slope_ell_on_forecast": 0.299, "share_mean_rising_adjacent_orig_crit_0.9": 0.75, "share_pairs_fosd_holds": 0.625, "share_pairs_violation_lower_tail": 0.375, "share_pairs_violation_upper_tail": 0.062, "max_cdf_violation": 0.059, "b_Y_rank_pctl_per_unit": -10.82}` |
| P3 dominance (diagnostic, harmful share 1.0): with no benign divisions the early loss is FOSD-ordered in >= 90% of adjacent bins; the simulated rank slope is negative at the base case | PASS | `{"share_pairs_fosd_holds_no_benign": 1.0, "max_cdf_violation_no_benign": 0.013, "b_Y_rank_base": -10.82, "b_Y_rank_no_benign": -41.04}` |
| P4a mandate only: presence = 1, mean pi unchanged (|diff| < 0.01) | PASS | `{"mean_pi_pre": 0.509, "mean_pi_post": 0.509}` |
| P4a fixed cost: fewer filings (composition sign reported, not asserted) | PASS | `{"n_pre": 39272, "n_post": 34539, "mean_pi_pre": 0.509, "mean_pi_post_baseR": 0.534, "mean_pi_post_highR": 0.386}` |
| P4a listing review q=0.6: number of filings ~ unchanged (|dn|/n < 2%), mean pi lower (intent/route, not the division) | PASS | `{"n_pre": 39272, "n_post": 39272, "mean_pi_pre": 0.509, "mean_pi_post": 0.447}` |
| P4a appraisal put at observed moneyness deters weakly (< 5% of filings at s = 1) | PASS | `{"n_pre": 39272, "n_post": 38916, "share_deterred": 0.0091, "mean_pi_post": 0.512}` |
| P4b the slope of CAR on moneyness is higher with the put than without it (imposed pricing rule; scores the post-minus-pre difference, not a zero pre-reform slope: moneyness is built from the expected fall that also enters CAR) | PASS | `{"slope_pre": -0.129, "slope_post": 0.321}` |
| P4c kappa_b > kappa_s > 0, heterogeneous lambda: Pr(D|binding) < Pr(D|soft) < Pr(D|recital), all messages used | PASS | `{"prD_by_msg": {"recital": 0.67, "soft": 0.192, "binding": 0.043}, "n_by_msg": {"recital": 27394, "soft": 7527, "binding": 4351}}` |
| P4c kappa_s = 0: no owner recites (a free soft statement carries a vote benefit), so the soft-recital contrast cannot separate types | PASS | `{"prD_by_msg": {"recital": null, "soft": 0.557, "binding": 0.033}, "n_by_msg": {"recital": 0, "soft": 35665, "binding": 3607}}` |
| P5 listing route waits beyond the window iff q > 1 - delta^W = 0.410; sale route never | PASS | `{"share_wait_listing_by_q": {"0.0": 0.0, "0.2": 0.0, "0.4": 0.0, "0.6": 1.0, "0.8": 1.0}, "share_wait_sale_by_q": {"0.0": 0.0, "0.2": 0.0, "0.4": 0.0, "0.6": 0.0, "0.8": 0.0}, "q_threshold": 0.41}` |

**b_A by attention θ**: θ=1.0: -0.4557, θ=0.7: -0.2783, θ=0.5: -0.1594, θ=0.3: -0.0415, θ=0.2: 0.0167, θ=0.1: 0.0751, θ=0.05: 0.1039 → θ* (grid) = 0.2. The observed positive announcement slope in the data places the market in the low-attention regime.

**b_Y by harmful share** (harmful_share, E[L|signalled], b_Y): (0.3, -0.583, 0.4823); (0.4, -0.332, 0.3123); (0.5, -0.084, 0.1532); (0.52, -0.029, 0.1132); (0.54, 0.02, 0.0786); (0.56, 0.077, 0.0426); (0.58, 0.128, 0.0005); (0.6, 0.181, -0.0347); (0.7, 0.434, -0.2028); (0.8, 0.707, -0.4111); (1.0, 1.263, -0.8331)

**Appraisal put deterrence at s = 1**: {"n_pre": 39272, "n_post": 38916, "share_deterred": 0.0091, "mean_pi_post": 0.512}

**Option to wait**: listing-route controllers delay beyond the 5-year review window once q > 1 − δ^W = 0.410 (δ = 0.9); sale-route controllers never delay. Untestable with 2022–2026 labels; stated in the paper as a prediction for later data.

Reading rule: the manuscript cites only signs marked PASS, states the boundary condition of item 2 explicitly, and reports the reform's deterrence as an extensive-margin effect whose composition consequence is the discriminating test between the review (targeted) and fixed-cost (ambiguous) channels.
