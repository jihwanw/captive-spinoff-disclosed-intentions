#!/usr/bin/env python3
"""make_tables_mde.py — tables and prose macros for the MDE manuscript (Managerial and Decision Economics; realignment plan
docs/MDE_REALIGNMENT_PLAN_20261124.md, step 3).

Runs make_tables_jifma.py first (which runs make_tables_cgir.py): every published table and macro is inherited unchanged, because the
base results did not move. Then adds the one exhibit the MDE design section needs and the JIFMA manuscript did not have:

  paper/tables/T_identification_mde.tex   one row per headline coefficient — estimate (s.e.), source of variation and sample, what absorbs
                                          common variation, the rival account's sign, the minimum detectable effect (2.8 x analytic s.e.,
                                          80 percent power at the 5 percent level, two-sided), and p-values: analytic / wild cluster
                                          bootstrap or within-year permutation / Holm within the hypothesis family.

Rule unchanged: no number is typed into the manuscript. Every cell below is formatted here (decimal ROUND_HALF_UP) from a results file:
  results/nested_models_20261110.json                ladder_pooled.increments (H1 increment and paired-bootstrap interval), lr_tests_full_sample
  results/cox_time_to_disposal_20261110.json         models.A.cox_strata_period (HR per s.d. via expectation_check.HR_S_per_sd), control_permuted_S
  results/auc_by_horizon_20261116.json               auc.early_vs_never, auc.late_vs_never, auc.difference_early_minus_late_vs_never
  results/governance_cross_section_20261025.json     T2_score_on_block.block_controls.block, T4_post_return.rank_on_block.block (coef, se_hc1, p_hc1, n)
  results/governance_cross_section_20261116.json     T1_early_disposal_on_block.any_disposal_block_score_controls.block (block given signal)
  results/industry_fe_firm_clusters_20261110.json    table6_returns_on_signal.ann_car.yearFE_published.p_llm (announcement slope, se_hc1)
  results/bhar_controls_20261025.json                specs.bhar1y_rank.3_plus_filing_controls.p_llm (rank slope, se_hc1)
  results/matched_benchmark_selection_20261113.json  by_benchmark.market_adjusted_paper (early - never gap, Mann-Whitney p, n)
  results/equity_did_appraisal_put_20261114b.json    did.2017_2026_car3_yearFE_logme_kosdaq.cxp, did.placebo_2017_2022sep_cut_2019_10, appraisal.*_ctrl_prereturns
  results/regulation_2022_20261025.json              pre_post (mean S and early share before/after; via inherited macros MDEScore, MDEEarlyPP)
  results/filing_counts_by_type_20261116.json        filed_listed_parents_2017_2026.ratio_of_rate_ratios, fisher_p
  results/wild_bootstrap_mde.json                    specs.A/C/D/E (p_wild by cluster level; D: soft - none gap and its analytic s.e.)
  results/permutation_mde.json                       auc_increment.p_perm_one_sided, rank_return_slope.p_perm_two_sided, announcement_car_slope.p_perm_two_sided
  results/multiple_testing_mde.json                  families.*.tests[*].p_holm
  results/model_check_mde.json                       scenarios.pre / post_review_q0.6 mean_pi_text (H4a row: the review's simulated fall); base_parameters, checks (SI tables)
  results/model_check_history_mde.json               runs (SI Table S13)
  results/protection_exclusive_mde.json              contrasts.soft_vs_none / binding_vs_soft (H4c rows; code/46, added 2026-11-27 r1)
Macros added for the manuscript text on 2026-11-27 (focused review r2) live in make_numbers_rigor_mde.py (results/common_horizon_auc_mde.json from code/47;
confidence intervals of the block coefficients from governance_cross_section_20261116.json) and in make_tables_cgir.py (ScorePrePost* interval) and
make_tables_jifma.py (DiDCxPTwentyOneSE, PutPlaceboEquity*).
The inherited `nums` dict (the macros of numbers.tex, produced in this same run from the files above) supplies the formatted strings where a
macro already exists, so that the table and the prose cannot disagree.
"""
import os, re, json, math, datetime as dt
from decimal import Decimal, ROUND_HALF_UP

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(f"{P}/code/make_tables_jifma.py", encoding="utf-8").read()
ns = {"__file__": f"{P}/code/make_tables_jifma.py", "__name__": "jifma_tables"}
exec(compile(src, "make_tables_jifma", "exec"), ns)           # regenerates every inherited table and numbers.tex
nums, r, pv, OUT, R = ns["nums"], ns["r"], ns["pv"], ns["OUT"], ns["R"]
J = lambda name: json.load(open(f"{R}/{name}", encoding="utf-8"))

NM = J("nested_models_20261110.json"); CX = J("cox_time_to_disposal_20261110.json"); AH = J("auc_by_horizon_20261116.json")["auc"]
MCq = J("model_check_mde.json")   # loaded early for the identification table's H4a row (2026-11-27); MC below is the same file for the SI tables
GV = J("governance_cross_section_20261025.json"); GV16 = J("governance_cross_section_20261116.json"); IF = J("industry_fe_firm_clusters_20261110.json")
BC = J("bhar_controls_20261025.json"); MB = J("matched_benchmark_selection_20261113.json"); DP = J("equity_did_appraisal_put_20261114b.json")
FC = J("filing_counts_by_type_20261116.json"); WB = J("wild_bootstrap_mde.json"); PM = J("permutation_mde.json"); MT = J("multiple_testing_mde.json")
OS = J("oster_sensemakr_mde.json")   # oster.beta_star_delta1_rmax1.3, sensemakr.rv_q1 (robustness value, share of residual variance)
PX = J("protection_exclusive_mde.json")["contrasts"]   # H4c contrasts on the exclusive groups with their own wild bootstrap and MDE (code/46, 2026-11-27)

def holm(family, test):
    for t in MT["families"][family]["tests"]:
        if t["test"] == test: return pv(t["p_holm"]) if t["p_holm"] < 1 else "1.000"
    raise KeyError((family, test))
def mde(se, d):
    """minimum detectable effect, two-sided 5 percent, 80 percent power: (1.96 + 0.84) x s.e. = 2.8 x s.e., in the coefficient's own units"""
    return r(2.8 * se, d)
def M(name): return nums[name]                       # inherited macro string (already ROUND_HALF_UP-formatted)

# ---------------- rows: (clause, estimate (s.e.), variation and sample, absorbs, rival predicts, MDE, p analytic / bootstrap-permutation / Holm)
INC = NM["ladder_pooled"]["increments"]["M3_plus_signal-M2_plus_mentions"]
A = CX["models"]["A"]["cox_strata_period"]; a_ann = IF["table6_returns_on_signal"]["ann_car"]["yearFE_published"]["p_llm"]
sb = GV["T2_score_on_block"]["block_controls"]; rb = GV["T4_post_return"]["rank_on_block"]; bgs = GV16["T1_early_disposal_on_block"]["any_disposal_block_score_controls"]
rk = BC["specs"]["bhar1y_rank"]["3_plus_filing_controls"]["p_llm"]; did = DP["did"]["2017_2026_car3_yearFE_logme_kosdaq"]; plc = DP["did"]["placebo_2017_2022sep_cut_2019_10"]
put3 = DP["appraisal"]["car3_on_moneyness_post_captive_stated_ctrl_prereturns"]; put21 = DP["appraisal"]["car21_on_moneyness_post_captive_stated_ctrl_prereturns"]
pre3 = DP["appraisal"]["placebo_car3_on_proxy_pre_captive_2017_2022_ctrl_prereturns"]; wd = WB["specs"]["D_protection_block_signal"]
assert abs(sb["block"]["coef"] - float(M("ScoreOnBlock").replace("$-$", "-"))) <= 5.01e-4 and abs(rk["coef"] - float(M("RankSpecThreeCoef").replace("$-$", "-"))) <= 5.01e-4
assert abs(did["cxp"]["coef_pp"] - float(M("DiDCxP"))) <= 5.01e-3 and abs(a_ann["coef"] - float(M("AnnSYearFE"))) <= 5.01e-4

rows = [
 ("H1: legibility", f"$\\Delta$AUC of $S$ over M2: {M('NestedIncMThreeMTwo')} [{M('NestedIncMThreeMTwoLo')}, {M('NestedIncMThreeMTwoHi')}]",
  f"{M('NGateOne')} clean-label divisions; stratified and parent-grouped CV", "financials, seven purpose categories, five mention flags (M2)",
  "boilerplate, form-only: 0", "--- (interval)", f"LR {M('NestedLRpMThree')} / permutation {pv(PM['auc_increment']['p_perm_one_sided'])} / ---"),
 ("H1: hazard", f"HR per s.d.\\ of $S$: {M('CoxHRSD')} [{M('CoxHRSDLo')}, {M('CoxHRSDHi')}]", f"{M('CoxN')} divisions, time to first disposal, period strata",
  "filing controls, block, period baseline hazard", "1", "--- (interval)", f"{pv(A['hr']['S']['p'])} / permuted $S$: HR {M('CoxPermHR')}, covers 1 / ---"),
 ("H1: timing", f"AUC vs retained: early {M('AUCEarlyVsNever')}, late {M('AUCLateVsNever')}; difference {M('AUCHorizonDiff')} [{M('AUCHorizonDiffLo')}, {M('AUCHorizonDiffHi')}]",
  f"{M('NHorizonEarly')} early, {M('NHorizonLate')} late, {M('NHorizonNever')} retained", "same retained group in both comparisons",
  "late plans forecastable: 0", "--- (interval)", "--- / interval excludes 0 / ---"),
 ("H2: signal on block", f"{M('ScoreOnBlock')} ({r(sb['block']['se_hc1'], 3)}) per unit of the block", f"{sb['n']} listed parents with an ownership record",
  "year effects, controls", "efficiency account: 0", mde(sb["block"]["se_hc1"], 3), f"{M('ScoreOnBlockP')} / year clusters {M('ScoreOnBlockClP')} / {holm('H2_ownership', 'signal on block')}"),
 ("H2: block given signal", f"{M('BlockOnDisposedWithScore')} ({M('BlockOnDisposedWithScoreSE')}) on the disposal indicator", f"{M('BlockOnDisposedWithScoreN')} labelled listed parents",
  "year effects, controls and $S$", "wedge $<0$; legibility $>0$; model: undetermined", mde(bgs["block"]["se_hc1"], 3), f"{M('BlockOnDisposedWithScoreP')} / --- / {holm('H2_ownership', 'disposal on block given signal')}"),
 ("H3(a): reception", f"{M('AnnSYearFE')} ({M('AnnSYearFESE')}), three-day CAR on $S$", f"{M('AnnCarSampleN')} listed parents with a three-day return",
  "year effects, controls", "efficient reading: $<0$ (growth term below prior loss)", mde(a_ann["se_hc1"], 3), f"{M('AnnSYearFEP')} / permutation {pv(PM['announcement_car_slope']['p_perm_two_sided'])}; two-way {M('AnnSTwowayP')} / {holm('H3_market', 'announcement slope b_A')}"),
 ("H3(b): drift (rank)", f"{M('RankSpecThreeCoef')} ({r(rk['se_hc1'], 3)}), within-year rank of the one-year return on $S$ (ordinal counterpart of $b_Y$)", f"{M('NScoreOneY')} listed parents with a full one-year window",
  f"year effects, controls; Oster $\\beta^{{*}}$ {r(OS['oster']['beta_star_delta1_rmax1.3'], 3)}, RV {r(OS['sensemakr']['rv_q1'] * 100, 1)}\\%", "efficient reading: 0", mde(rk["se_hc1"], 3),
  f"{M('RankSpecThreeP')} / wild: year {pv(WB['specs']['E_rank_return_on_signal_spec3']['year_clusters']['p_wild'])}, parent {pv(WB['specs']['E_rank_return_on_signal_spec3']['firm_clusters']['p_wild'])}; permutation {pv(PM['rank_return_slope']['p_perm_two_sided'])} / {holm('H3_market', 'rank slope b_Y (spec 3, column 1, HC1)')}"),
 ("H3(b): early disposal", f"{M('BenchMarketAdjustedPaperEarlyNever')} pp, mean one-year return, early-disposed minus retained", f"{M('BenchMarketAdjustedPaperNEarly')} early-disposed, {M('BenchMarketAdjustedPaperNNever')} retained parents",
  "market benchmark; common period", "benign dominate: $\\ge 0$", "--- (rank test)", f"Mann--Whitney {M('BenchMarketAdjustedPaperEarlyNeverP')}, Welch {M('TimingEarlyNeverMktWelchP')} / --- / {holm('H3_market', 'early − never, MW')}"),
 ("H3(c): small blocks", f"{M('RankOnBlockThree')} ({M('RankOnBlockSE')}), return rank on the block", f"{rb['n']} listed parents with an ownership record", "year effects, controls",
  "efficiency account: 0", mde(rb["block"]["se_hc1"], 3), f"{M('RankOnBlockP')} / year clusters {pv(rb['block']['p_cluster_year'])} / {holm('H3_market', 'rank on block (H3c)')}"),
 ("H4a: reception (estimated)", f"{M('DiDCxP')} pp ({M('DiDCxPSE')}), captive $\\times$ post", f"{M('DiDN')} announcements ({M('DiDNCaptive')} captive, {M('DiDNEquity')} equity; {M('DiDNPost')} post)",
  f"year effects, form, post, size, KOSDAQ; placebo 2019: {M('DiDPlacebo')} ($p$ = {M('DiDPlaceboP')})", "common market shift: 0", f"{mde(did['cxp']['se_hc1_pp'], 2)} pp",
  f"{M('DiDCxPP')} / wild: year {pv(WB['specs']['A_did_2017_2026']['year_clusters']['p_wild'])}, parent {pv(WB['specs']['A_did_2017_2026']['firm_clusters']['p_wild'])} / {holm('H4_reform', 'DiD captive × post (reception)')}"),
 ("H4a: forecast unchanged (mandate alone; tested on the empirical $S$, whose readers see the block)", f"mean $S$ {M('ScorePre')} before vs {M('ScorePost')} after; difference [{M('ScorePrePostCILo')}, {M('ScorePrePostCIHi')}]", f"{M('ScorePreN')} and {M('ScorePostN')} pure captive filings",
  "none (filings still made)", "review: $-${0} (simulation); division cost: either sign; deterrence: fall".format(r(MCq["scenarios"]["pre"]["mean_pi_text"] - MCq["scenarios"]["post_review_q0.6"]["mean_pi_text"], 2)), f"{M('MDEScore')} in $S$", f"{M('ScorePrePostP')} / --- / {holm('H4_reform', 'mean S before vs after')}"),
 ("Supplementary: early share", f"early share {M('EarlyPre')} vs {M('EarlyPost')} percent", f"{M('EarlyPreN')} and {M('EarlyPostN')} divisions with two years of reports",
  "none (filings still made)", "deterrence: fall", f"{M('MDEEarlyPP')} points", f"Fisher {M('EarlyPrePostP')} / --- / {holm('H4_reform', 'early share before vs after')}"),
 ("H4a: fewer filings", f"ratio of post-to-pre filing rates, captive over equity: {M('FilRRR')} [{M('FilRRRLo')}, {M('FilRRRHi')}]", "listed parents' filings, 2017--2026",
  "equity spin-offs untreated", "mandate alone: 1 (model); other relative-cost changes: $<1$", "--- (interval)", f"Fisher {M('FilFisherP')} / --- / {holm('H4_reform', 'filing counts by type, Fisher')}"),
 ("H4b: put pricing, 3-day", f"{M('PutSlopeThreeCtrl')} ({M('PutSlopeThreeCtrlSE')}) pp of CAR per pp of moneyness", f"{M('PutSlopeThreeN')} post-reform captives with a stated price",
  f"one-week and one-month pre-returns; placebos estimated separately: pre-reform {M('PutPlaceboPreCtrl')} ({M('PutPlaceboPreCtrlSE')}), equity {M('PutPlaceboEquity')} ({M('PutPlaceboEquitySE')})", "unpriced right: 0; reversal: 0 after controls (rule imposed)", mde(put3["se"], 2),
  f"{M('PutSlopeThreeCtrlP')} / wild {pv(WB['specs']['C_moneyness_post_captive']['with_prereturn_controls']['p_wild'])} / {holm('H4_reform', 'put slope, 3-day, reversal controls')}"),
 ("H4b: put pricing, 21-day", f"{M('PutSlopeTwentyOneCtrl')} ({M('PutSlopeTwentyOneCtrlSE')}) pp of CAR per pp of moneyness", f"{M('PutSlopeTwentyOneN')} filings with a 21-day return",
  "one-week and one-month pre-returns", "reversal: 0 after controls", mde(put21["se"], 2), f"{M('PutSlopeTwentyOneCtrlP')} / --- / {holm('H4_reform', 'put slope, 21-day, reversal controls')}"),
 ("H4c: soft below recital", f"{r(PX['soft_vs_none']['coef'], 3)} ({r(PX['soft_vs_none']['se_analytic'], 3)}) in mean $S$; disposals {M('ProtSoftOnlyDisposed')} vs {M('ProtNoneXDisposed')} percent",
  f"{PX['soft_vs_none']['n_a']} soft-only vs {PX['soft_vs_none']['n_b']} recital filings with a signal; {M('ProtSoftOnlyNLab')} vs {M('ProtNoneXNLab')} labelled", "none (models read the block); listing undertaking, none observed",
  "cheap talk: 0; model: $<0$ in scope (untested)", r(PX['soft_vs_none']['mde_2p8_se'], 2), f"MW {M('ProtSoftNoneMWP')}, Fisher {M('ProtSoftNoneFisherP')} / wild {pv(PX['soft_vs_none']['p_wild'])} / {holm('H4_reform', 'soft vs none, MW')} (MW), {holm('H4_reform', 'soft vs none, Fisher')} (Fisher)"),
 ("H4c: binding below soft", f"{r(PX['binding_vs_soft']['coef'], 3)} ({r(PX['binding_vs_soft']['se_analytic'], 3)}) in mean $S$; disposals {M('ProtBindDisposed')} vs {M('ProtSoftOnlyDisposed')} percent",
  f"{PX['binding_vs_soft']['n_a']} binding vs {PX['binding_vs_soft']['n_b']} soft-only filings with a signal; {M('ProtBindNLab')} vs {M('ProtSoftOnlyNLab')} labelled", "none; unequal follow-up; listing undertaking, none observed", "cheap talk: 0; model: $<0$ in scope (untested)",
  r(PX['binding_vs_soft']['mde_2p8_se'], 2), f"MW {M('ProtBindSoftMWP')}, Fisher {M('ProtBindSoftFisherP')} / wild {pv(PX['binding_vs_soft']['p_wild'])} / {holm('H4_reform', 'binding vs soft, MW')}"),
]

# column widths sum to 20.5 cm: the table is set as a sidewaystable (landscape; text height 21.9 cm on letter paper with 3 cm margins)
head = ("\\begin{tabular}{>{\\raggedright\\arraybackslash}p{2.4cm}>{\\raggedright\\arraybackslash}p{3.7cm}>{\\raggedright\\arraybackslash}p{3.4cm}"
        ">{\\raggedright\\arraybackslash}p{3.3cm}>{\\raggedright\\arraybackslash}p{2.3cm}>{\\raggedright\\arraybackslash}p{1.3cm}>{\\raggedright\\arraybackslash}p{4.0cm}}\n\\toprule\n"
        "Clause & Estimate (s.e.) & Variation and sample & Absorbs & Rival predicts & MDE & $p$: analytic / bootstrap or permutation / Holm \\\\\n\\midrule")
body = [head] + [" & ".join(c) + " \\\\" for c in rows] + ["\\bottomrule", "\\end{tabular}"]
src_note = ("results/{nested_models_20261110, cox_time_to_disposal_20261110, auc_by_horizon_20261116, governance_cross_section_20261025, governance_cross_section_20261116, "
            "industry_fe_firm_clusters_20261110, bhar_controls_20261025, matched_benchmark_selection_20261113, equity_did_appraisal_put_20261114b, regulation_2022_20261025, "
            "filing_counts_by_type_20261116, wild_bootstrap_mde, permutation_mde, multiple_testing_mde}.json; MDE = 2.8 x analytic s.e.")
open(f"{OUT}/T_identification_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: {src_note}\n" + "\n".join(body) + "\n")
print("MDE tables written: T_identification_mde.tex; inherited macros:", len(nums))

# ---------------- per-standard-deviation reading of the rank slope (cross-review round 1, 2026-11-25: the 19.5-percentile figure compares S = 0 with S = 1;
# a reader also needs the association per s.d. of S in the return sample). Appended to numbers.tex so that one macro file carries the inherited and the derived value.
_ev = ns["_ev"]; _sd_S = float(_ev.p_llm.astype(float).std(ddof=1))      # the s.d. behind \DescPLlmSD (make_tables_jifma.py, DESC block)
assert abs(_sd_S - float(M("DescPLlmSD"))) <= 5.01e-4
_per_sd = r(abs(rk["coef"]) * _sd_S * 100, 1)
with open(f"{OUT}/numbers.tex", "a", encoding="utf-8") as fh:
    fh.write("% added by code/make_tables_mde.py — rank slope (results/bhar_controls_20261025.json, spec 3) x s.d. of S in the return sample, in percentiles\n")
    fh.write(f"\\newcommand{{\\RankSlopePerSDPctl}}{{{_per_sd}}}\n")
print("appended RankSlopePerSDPctl =", _per_sd)

# ---------------- SI tables added 2026-11-27 (MDE focused review r1, MUST-FIX 6 and (D)7): the numerical check of the model in full, and the Holm families
MC = J("model_check_mde.json"); MH = J("model_check_history_mde.json")
def tex_esc(s):
    for a_, b_ in (("\\", "\\textbackslash{}"), ("_", "\\_"), ("%", "\\%"), ("&", "\\&"), ("#", "\\#"), ("^", "\\^{}"), ("<", "$<$"), (">", "$>$"), ("|", "$|$"), ("~", "$\\sim$"),
                   ("−", "$-$"), ("≥", "$\\ge$"), ("≤", "$\\le$"), ("→", "$\\rightarrow$"), ("²", "$^2$"), ("θ", "$\\theta$"), ("κ", "$\\kappa$"), ("λ", "$\\lambda$"), ("δ", "$\\delta$"), ("α", "$\\alpha$"), ("π", "$\\pi$")):
        s = s.replace(a_, b_)
    return s
PARAM_DESC = {   # meanings read from code/44_model_check_mde.py simulate(); each row names the distribution or role the code gives the parameter
 "N": "controllers simulated per scenario", "alpha_lo": "cash-flow stake $\\alpha_i$: uniform, lower bound", "alpha_hi": "cash-flow stake $\\alpha_i$: uniform, upper bound",
 "harmful_share": "share of divisions whose disposal would cost the parent ($L_i>0$)", "L_mu": "$|L_i|$ lognormal, log-mean", "L_sigma": "$|L_i|$ lognormal, log-s.d.",
 "phi_lo": "transfer share $\\varphi_i$: uniform, lower bound", "phi_hi": "transfer share $\\varphi_i$: uniform, upper bound", "g0_mu": "outside gain unrelated to the transfer: lognormal, log-mean", "g0_sigma": "same, log-s.d.",
 "R_mu": "value of restructuring while keeping the subsidiary $R_i$: normal mean", "R_sigma": "same, s.d.", "p0": "execution probability at zero specificity $p_0$", "p1": "execution probability at full specificity $p_1$",
 "eta_late": "probability that an executed planned disposal is first shown late", "k_zeta": "drafting and commitment cost per unit of specificity $k$", "theta": "share of the disposal implication impounded at the announcement (base case)",
 "gamma": "return per unit of salient growth story $\\gamma$", "Lbar": "investors' prior loss from a disposal $\\bar L$", "lambda_a": "exposure to a later forced disposal $\\lambda_i$: beta, first shape", "lambda_b": "same, second shape",
 "text_noise": "s.d. of the noise with which a reader observes $\\zeta_i$", "kappa_s": "cost of a contradicted soft statement $\\kappa_{\\mathrm S}$", "kappa_b": "cost of a contradicted binding statement $\\kappa_{\\mathrm B}$",
 "beta_S": "benefit of a soft statement at the vote $\\beta_{\\mathrm S}$", "beta_B": "benefit of a binding statement $\\beta_{\\mathrm B}$", "delta": "discount factor per year $\\delta$", "W": "listing-review window in years $W$",
 "q": "probability the exchange refuses a listing within the window (base case)", "F": "division-level compliance cost (base case)", "s": "share of the minority that dissents (base case)", "sale_share": "share of planned disposals by sale rather than listing", "mandate": "protection block mandated (base case)"}
assert set(PARAM_DESC) == set(MC["base_parameters"]), set(MC["base_parameters"]) ^ set(PARAM_DESC)
bodyA = ["\\begin{tabular}{llp{9.2cm}}", "\\toprule", "Parameter & Value & Role in the simulation \\\\", "\\midrule"]
for k, v in MC["base_parameters"].items(): bodyA.append(f"\\texttt{{{tex_esc(k)}}} & {tex_esc(str(v))} & {PARAM_DESC[k]} \\\\")
bodyA += ["\\bottomrule", "\\end{tabular}"]
def detail_str(d):
    if not isinstance(d, dict): return tex_esc(str(d))
    parts = []
    for k, v in d.items():
        if isinstance(v, (int, float)): parts.append(f"{tex_esc(k)} = {tex_esc(str(round(v, 3)))}")
        elif isinstance(v, dict) and all(isinstance(x, (int, float, type(None))) for x in v.values()): parts.append(tex_esc(k) + ": " + ", ".join(f"{tex_esc(str(a))} {('' if b is None else round(b, 3))}" for a, b in v.items()))
        elif isinstance(v, list) and len(v) <= 8: parts.append(tex_esc(k) + " = " + tex_esc(json.dumps([round(x, 3) if isinstance(x, float) else x for x in v])))
        else: parts.append(tex_esc(k) + ": see archive")
    return "; ".join(parts)
bodyB = ["\\begin{tabular}{p{7.4cm}cp{7.0cm}}", "\\toprule", "Prediction scored & Result & Values in the final run \\\\", "\\midrule"]
PMAP = {"P1": "H1", "P2": "H2", "P3": "H3", "P4a": "H4a", "P4b": "H4b", "P4c": "H4c", "P5": "timing prediction (stated, untested)"}
for c in MC["checks"]:
    tag = c["prediction"].split()[0]; clause = PMAP.get(tag, "")
    bodyB.append(f"{tex_esc(c['prediction'])} ({clause}) & {'pass' if c['pass'] else 'fail'} & {detail_str(c['detail'])} \\\\")
bodyB += ["\\bottomrule", "\\end{tabular}"]
bodyC = ["\\begin{tabular}{clp{11.0cm}}", "\\toprule", "Run & Predictions reproduced & Changes made after the run \\\\", "\\midrule"]
for run in MH["runs"]: bodyC.append(f"{run['version']} & {run['n_pass']} of {run['n_checks']} & {tex_esc('; '.join(run['changes_after'])) if run['changes_after'] else 'final run'} \\\\")
bodyC += ["\\bottomrule", "\\end{tabular}"]
# Table S11 Panel B (focused review r5 advisory): the harmful-share scan behind the composition condition of Section 3.1 and the sign of b_Y in Section 3.4
bodyD = ["\\begin{tabular}{rrrr}", "\\toprule", "Harmful share & $E[L\\mid\\text{signalled}]$ & slope of disposal on the stake & $b_Y$ \\\\", "\\midrule"]
for k_, v_ in sorted(((float(k[len("harmful"):]), v) for k, v in MC["scenarios"].items() if k.startswith("harmful"))):
    bodyD.append(f"{k_:.2f} & {r(v_['mean_L_signalled'], 3)} & {r(v_['slope_D_on_alpha'], 3)} & {r(v_['b_Y'], 3)} \\\\")
bodyD += ["\\bottomrule", "\\end{tabular}"]
open(f"{OUT}/S_model_check_params_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: results/model_check_mde.json (base_parameters; scenarios harmful*)\n" + "\\emph{Panel A. Base-case parameters}\\par\\smallskip\n" + "\n".join(bodyA) + "\n\\par\\medskip\\emph{Panel B. The harmful-share scan (all other parameters at the base case)}\\par\\smallskip\n" + "\n".join(bodyD) + "\n")
open(f"{OUT}/S_model_check_predictions_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: results/model_check_mde.json (checks)\n" + "\n".join(bodyB) + "\n")
# 2026-11-28 (focused review r10): the runs panel is its own table (SI Table S13) because the two dominance diagnostics made the joint table too tall for a page
open(f"{OUT}/S_model_check_runs_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: results/model_check_history_mde.json (runs)\n" + "\n".join(bodyC) + "\n")
# 2026-11-28 (focused review r10, MUST-FIX 4; author approval): SI Table S15 — the block-redacted re-reading (results/block_redacted_mde.json, code/51)
BR = J("block_redacted_mde.json")
bodyR = ["\\begin{tabular}{lrrrr}", "\\toprule", "Group (exclusive, Table 9 Panel B) & Filings & First identified run & Block removed & Difference \\\\", "\\midrule"]
for g, lab in (("binding", "Binding commitment"), ("soft_only", "Soft statement only"), ("payout_only", "Payout policy only"), ("none", "No ownership undertaking (recital)")):
    if g in BR["by_group"]:
        v = BR["by_group"][g]; bodyR.append(f"{lab} & {v['n']} & {r(v['mean_first_run'], 3)} & {r(v['mean_blind'], 3)} & {r(v['mean_diff'], 3)} \\\\")
bodyR.append(f"All scored post-reform filings & {BR['n_paired']} & {r(BR['first_run_mean'], 3)} & {r(BR['blind_mean'], 3)} & {r(BR['paired_diff_mean'], 3)} [{r(BR['paired_diff_ci95'][0], 3)}, {r(BR['paired_diff_ci95'][1], 3)}] \\\\")
bodyR += ["\\bottomrule", "\\end{tabular}"]
ma = BR["mandate_alone_blind_minus_pre_first_run"]; hb = BR["h4c_blind"]
bodyQ = ["\\begin{tabular}{lrrrr}", "\\toprule", "Comparison & First identified run & Block removed & 95\\% interval (block removed) & Mann--Whitney $p$ \\\\", "\\midrule",
         f"Post-reform mean minus pre-reform mean ({BR['pre_reform']['n_first_run']} pre-reform filings, first run) & {r(BR['first_run_mean'] - BR['pre_reform']['mean_first_run'], 3)} & {r(ma['diff'], 3)} & [{r(ma['ci95'][0], 3)}, {r(ma['ci95'][1], 3)}] & {pv(ma['mannwhitney_p'])} \\\\",
         f"Soft only minus recital (H4c, second inequality) & {r(hb['soft_vs_none']['gap_first_run'], 3)} & {r(hb['soft_vs_none']['gap'], 3)} & [{r(hb['soft_vs_none']['ci95'][0], 3)}, {r(hb['soft_vs_none']['ci95'][1], 3)}] & {pv(hb['soft_vs_none']['mannwhitney_p'])} \\\\",
         f"Binding minus soft only (H4c, first inequality) & {r(hb['binding_vs_soft']['gap_first_run'], 3)} & {r(hb['binding_vs_soft']['gap'], 3)} & [{r(hb['binding_vs_soft']['ci95'][0], 3)}, {r(hb['binding_vs_soft']['ci95'][1], 3)}] & {pv(hb['binding_vs_soft']['mannwhitney_p'])} \\\\",
         f"Binding minus recital & {r(hb['binding_vs_none']['gap_first_run'], 3)} & {r(hb['binding_vs_none']['gap'], 3)} & [{r(hb['binding_vs_none']['ci95'][0], 3)}, {r(hb['binding_vs_none']['ci95'][1], 3)}] & {pv(hb['binding_vs_none']['mannwhitney_p'])} \\\\",
         "\\bottomrule", "\\end{tabular}"]
open(f"{OUT}/S_block_redacted_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: results/block_redacted_mde.json\n" + "\\emph{Panel A. Mean two-model score by group}\\par\\smallskip\n" + "\n".join(bodyR) + "\n\\par\\medskip\\emph{Panel B. The comparisons the block-blind score enters}\\par\\smallskip\n" + "\n".join(bodyQ) + "\n")
bodyH = ["\\begin{tabular}{llrrrc}", "\\toprule", "Family & Test & Printed $p$ & Holm $p$ & BH $q$ & Survives Holm at 5 percent \\\\", "\\midrule"]
for fam, fv in MT["families"].items():
    if "tests" not in fv: bodyH.append(f"{tex_esc(fam.replace('_', ' '))} & \\multicolumn{{5}}{{l}}{{{tex_esc(fv.get('note', ''))}}} \\\\"); continue
    for t in fv["tests"]: bodyH.append(f"{tex_esc(fam.replace('_', ' '))} ($m$ = {fv['m']}) & {tex_esc(t['test'])} & {pv(t['p_printed']) if not t['upper_bound_input'] else '$<$' + r(t['p_printed'], 3)} & {pv(t['p_holm']) if t['p_holm'] < 1 else '1.000'} & {pv(t['q_bh']) if t['q_bh'] < 1 else '1.000'} & {'yes' if t['survives_holm_5pct'] else 'no'} \\\\")
bodyH += ["\\bottomrule", "\\end{tabular}"]
open(f"{OUT}/S_holm_families_mde.tex", "w", encoding="utf-8").write(f"% generated by code/make_tables_mde.py on {dt.date.today()} — source: results/multiple_testing_mde.json (families)\n" + "\n".join(bodyH) + "\n")
print("SI tables written: S_model_check_params_mde.tex, S_model_check_predictions_mde.tex, S_model_check_runs_mde.tex, S_holm_families_mde.tex, S_block_redacted_mde.tex")

# ---------------- definitions tables for the MDE table order (focused review r1, (D)8: "Applied in Tables 8–7" — the JIFMA fragments list the
# return table before the block table, the MDE document numbers them the other way round). Rewrite every "Tables~\ref{..}, \ref{..}" and
# "Tables~\ref{a}--\ref{b}" cell in MDE order; no text or number changes.
MDE_ORDER = ["tab:sample", "tab:defs", "tab:theory", "tab:hyp", "tab:ident", "tab:gate1", "tab:block", "tab:returns", "tab:reform", "tab:ledger", "tab:ledgerB"]
def _mde_refs(m):
    refs = re.findall(r"\\ref\{([^}]+)\}", m.group(0)); refs = sorted(set(refs), key=lambda k: MDE_ORDER.index(k) if k in MDE_ORDER else 99)
    return ("Tables~" if len(refs) > 1 else "Table~") + ", ".join("\\ref{" + k + "}" for k in refs)
for name in ("T_defs_short_jifma", "S_defs_full_jifma"):
    t = open(f"{OUT}/{name}.tex", encoding="utf-8").read()
    t = re.sub(r"Tables~\\ref\{[^}]+\}(?:(?:, |--)\\ref\{[^}]+\})+", _mde_refs, t)
    open(f"{OUT}/{name.replace('_jifma', '_mde')}.tex", "w", encoding="utf-8").write(t.replace("labels remapped by make_tables_jifma.py", "labels remapped by make_tables_jifma.py; table references ordered by make_tables_mde.py"))
print("definitions tables written for the MDE order: T_defs_short_mde.tex, S_defs_full_mde.tex")
