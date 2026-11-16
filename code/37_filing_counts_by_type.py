#!/usr/bin/env python3
"""37_filing_counts_by_type.py — the deterrence rival's most direct trace: did captive spin-offs by listed parents become rarer after the
1 October 2022 cutoff relative to equity spin-offs, which the reform did not touch? (JIFMA review round 3, MUST-FIX 2, 2026-11-15.)

The paper's before/after description (code/23: 39.0 -> 16.4 captive filings a year, all parents incl. unlisted) was reported only as a
comparability threat. The equity spin-off is the untreated form, so the count comparison is a difference in counts: the share of captives
among listed parents' division filings before and after the cutoff, tested with Fisher's exact test on the 2 x 2 table (type x period).
Exposure (calendar time) is common to both types within a period, so the 2 x 2 test needs no denominator; per-year rates are descriptive.

Population and typing follow code/32 exactly so that the counts match Table 9 Panel A's sample: 2017+ structured division-resolution record
(data/raw/dart_division_decisions_2017_2026.json), carve_out and mixed = captive, spin_off = equity, 'other' dropped; the parent is "listed"
when its six-digit stock code matches the Compustat Global universe of Korean common stocks (data/processed/universe_common_securities.parquet);
event date = min(rcept_no date, text_rcept_no date) as in code/13 and code/32. Two bases are reported: (i) all such events ("filed"), and
(ii) the events with a usable three-day CAR (the DiD sample, read from data/processed/division_announcement_cars_20261114b.csv, src 2017+).
Periods: pre = 2017-01-01 .. 2022-09-30 (5.75 years); post = 2022-10-01 .. the last filing date in the record (the convention of code/23).

Pre-registered expectations (2026-11-15, from the half-year counts of CAR events already in results/equity_did_appraisal_put_20261114b.json,
filings_by_halfyear_type): captive filings per year after the cutoff between 0.35 and 0.55 of the pre rate; equity filings per year between
0.7 and 1.5 of the pre rate; captive share of filings falls from about 0.85-0.90 to about 0.60-0.70; Fisher p < 0.01 on the 2 x 2 table.
Outputs: results/filing_counts_by_type_<stamp>.json
"""
import os, json, datetime as dt, numpy as np, pandas as pd
from scipy import stats

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = f"{P}/data/processed"; STAMP = os.environ.get("RUN_STAMP", dt.date.today().strftime("%Y%m%d"))
CUT = pd.Timestamp("2022-10-01"); START = pd.Timestamp("2017-01-01")
R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "expectations_preregistered": __doc__.split("Pre-registered expectations")[1].split("Outputs:")[0].strip()}

uni = pd.read_parquet(f"{OUT}/universe_common_securities.parquet")[["gvkey", "iid", "stock_code"]]
idx_new = json.load(open(f"{OUT}/disclosure_text_index.json", encoding="utf-8"))
ev = []
for r in json.load(open(f"{P}/data/raw/dart_division_decisions_2017_2026.json", encoding="utf-8")):
    typ = {"carve_out": "captive", "mixed": "captive", "spin_off": "equity"}.get(r["type"])
    if not typ: continue
    rn = r["rcept_no"]; trn = (idx_new.get(rn) or {}).get("text_rcept_no") or rn
    ev.append({"rcept_no": rn, "corp_name": r["corp_name"], "corp_cls": r["corp_cls"], "stock_code": str(r.get("stock_code") or "").zfill(6), "type": typ, "raw_type": r["type"], "event_date": pd.Timestamp(min(rn[:8], trn[:8]))})
ev = pd.DataFrame(ev); n_all = len(ev)
ev = ev[ev.stock_code.str.fullmatch(r"\d{6}")].merge(uni, on="stock_code", how="inner").drop_duplicates("rcept_no").reset_index(drop=True)
R["population"] = {"structured_record_captive_or_equity": int(n_all), "listed_parents_matched_to_universe": int(len(ev)), "by_type": ev.type.value_counts().to_dict(), "by_raw_type": ev.raw_type.value_counts().to_dict(),
                   "last_filing_date_in_record": str(ev.event_date.max().date())}
# identity control against code/32: the 2017+ listed-parent events it built (results/equity_did_appraisal_put_20261114b.json -> events.by_type_src)
ref = json.load(open(f"{P}/results/equity_did_appraisal_put_20261114b.json"))["events"]["by_type_src"]
assert R["population"]["by_type"]["captive"] == ref["('2017+', 'captive')"] and R["population"]["by_type"]["equity"] == ref["('2017+', 'equity')"], (R["population"]["by_type"], ref)
R["identity_control"] = {"matches_code32_event_counts": True, "code32": {k: v for k, v in ref.items() if "2017+" in k}}

def table(d, label, end):
    d = d.copy(); d["post"] = d.event_date >= CUT
    pre_years = (CUT - START).days / 365.25; post_years = (end - CUT).days / 365.25
    ct = pd.crosstab(d.type, d.post).reindex(index=["captive", "equity"], columns=[False, True], fill_value=0)
    out = {"n": int(len(d)), "counts": {t: {"pre": int(ct.loc[t, False]), "post": int(ct.loc[t, True])} for t in ("captive", "equity")},
           "exposure_years": {"pre": round(pre_years, 2), "post": round(post_years, 2), "post_end": str(end.date())}}
    for t in ("captive", "equity"):
        a, b = out["counts"][t]["pre"], out["counts"][t]["post"]; rp, rq = a / pre_years, b / post_years
        out["counts"][t].update({"per_year_pre": round(rp, 1), "per_year_post": round(rq, 1), "rate_ratio_post_over_pre": round(rq / rp, 3) if rp else None})
    tot_pre = sum(out["counts"][t]["pre"] for t in out["counts"]); tot_post = sum(out["counts"][t]["post"] for t in out["counts"])
    out["captive_share"] = {"pre": round(out["counts"]["captive"]["pre"] / tot_pre, 3), "post": round(out["counts"]["captive"]["post"] / tot_post, 3)}
    tab = [[out["counts"]["captive"]["pre"], out["counts"]["captive"]["post"]], [out["counts"]["equity"]["pre"], out["counts"]["equity"]["post"]]]
    odds, pf = stats.fisher_exact(tab); out["fisher_2x2"] = {"table_rows_captive_equity_cols_pre_post": tab, "odds_ratio": round(float(odds), 3), "p": round(float(pf), 4)}
    # ratio of rate ratios (the count difference-in-differences) with a log-linear Poisson standard error: var(log RR) = sum of 1/count
    rr_c = out["counts"]["captive"]["rate_ratio_post_over_pre"]; rr_e = out["counts"]["equity"]["rate_ratio_post_over_pre"]
    cells = [out["counts"][t][p_] for t in ("captive", "equity") for p_ in ("pre", "post")]
    if all(c > 0 for c in cells) and rr_c and rr_e:
        se = float(np.sqrt(sum(1 / c for c in cells))); lr = float(np.log(rr_c / rr_e))
        out["ratio_of_rate_ratios"] = {"captive_over_equity": round(rr_c / rr_e, 3), "log": round(lr, 3), "se_log_poisson": round(se, 3), "ci95": [round(float(np.exp(lr - 1.96 * se)), 3), round(float(np.exp(lr + 1.96 * se)), 3)], "p_wald": round(float(2 * (1 - stats.norm.cdf(abs(lr) / se))), 4)}
    out["by_calendar_year"] = {int(y): {t: int(c) for t, c in g.type.value_counts().items()} for y, g in d.groupby(d.event_date.dt.year)}
    print(f"[{label}] n {out['n']} | captive {out['counts']['captive']} | equity {out['counts']['equity']} | captive share {out['captive_share']} | Fisher p {out['fisher_2x2']['p']} | ratio of rate ratios {out.get('ratio_of_rate_ratios')}", flush=True)
    return out

end_all = ev.event_date.max()
R["filed_listed_parents_2017_2026"] = table(ev, "filed", end_all)
cars = pd.read_csv(f"{OUT}/division_announcement_cars_20261114b.csv", dtype={"rcept_no": str}, parse_dates=["event_date"]); c17 = cars[(cars.src == "2017+") & cars.car_mm_m1_p1.notna()]
R["with_three_day_car_2017_2026"] = table(c17, "with CAR", end_all)
assert R["with_three_day_car_2017_2026"]["n"] == len(c17)
# the DiD regression sample of Table 9 Panel A also needs log market cap; report its counts for reference
ref_did = json.load(open(f"{P}/results/equity_did_appraisal_put_20261114b.json"))["did"]["2017_2026_car3_yearFE_logme_kosdaq"]
R["did_sample_reference"] = {k: ref_did[k] for k in ("n", "n_captive", "n_equity", "n_post")}
f = R["filed_listed_parents_2017_2026"]
R["expectation_check"] = {"captive_rate_ratio_in_0.35_0.55": bool(0.35 <= f["counts"]["captive"]["rate_ratio_post_over_pre"] <= 0.55), "equity_rate_ratio_in_0.7_1.5": bool(0.7 <= f["counts"]["equity"]["rate_ratio_post_over_pre"] <= 1.5),
                          "captive_share_pre_in_0.85_0.90": bool(0.85 <= f["captive_share"]["pre"] <= 0.90), "captive_share_post_in_0.60_0.70": bool(0.60 <= f["captive_share"]["post"] <= 0.70), "fisher_p_lt_0.01": bool(f["fisher_2x2"]["p"] < 0.01)}
print("expectation check:", R["expectation_check"], flush=True)
json.dump(R, open(f"{P}/results/filing_counts_by_type_{STAMP}.json", "w"), ensure_ascii=False, indent=1, default=str)
print("wrote", f"results/filing_counts_by_type_{STAMP}.json")
