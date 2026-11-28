#!/usr/bin/env python3
"""50_followup_horizon.py — the actual follow-up window of the disposal labels (focused review r10, MUST-FIX 7 / D3).

Why: the manuscript said the new companies were traced "for up to six fiscal years, to fiscal 2025 at the latest" and that the
follow-up "ranges from one to six fiscal years". That sentence was inferred from one code path (code/02b_track_carveout_disposal_v3.py
reads the holdings schedule for fiscal years division_year .. division_year+6, capped at 2025). The other label path, the annual-
report extraction (code/09a_annual_report_subsidiary_passages.py, annual_reports(): every 사업보고서 from the division year to fiscal
2025 — the docstring says +6 but the code applies no such cap) and the 2001-2016 labels built on it (code/12d), has no six-year cap,
and the Gate-1 label (code/15_gate1_pooled.py) applies no horizon: a disposal first recorded in any tracked year counts as disposed,
and a subsidiary counts as retained when the latest report read still shows 100 percent. This script measures the follow-up actually
behind the labels, from the tracking files the Gate-1 sample is built from, so that Section 4.1, Table S9 (D2) and every sentence that
states the follow-up can be generated from a result and not from a reading of one script.

Definitions: follow-up of a disposed division = first_change_fy - division_year (years from the division's fiscal year to the first
fiscal year in which an ownership change is recorded); follow-up of a retained division = last tracked fiscal year - division_year
(the latest report that still showed 100 percent). Both are in fiscal years; 0 means the division's own fiscal year.

PRE-REGISTERED EXPECTATIONS (2026-11-28 00:57 KST, written before the run; the full tracking files' distributions were inspected
first — first changes up to 13 years after the division, last reports up to 21 years after — so these are expectations for the
Gate-1 subsample, not blind):
  (1) the Gate-1 sample reproduces the manuscript's count of labelled divisions with two scores (the ValN macro, 579 in paper/tables/numbers.tex; outside = bug);
  (2) the longest follow-up of a disposed division exceeds six years (some first changes are recorded 7-13 years after the division);
  (3) the longest follow-up of a retained division is at least 15 years (2001-2010 divisions retained through reports to fiscal 2025);
  (4) at least 85 percent of disposed divisions have a first change within six fiscal years of the division (the tail beyond six is small);
  (5) the median follow-up of retained divisions exceeds the median follow-up of disposed divisions (retained ones are followed to
      the latest report; disposed ones stop at the change).
Outputs: results/followup_horizon_mde.json (counts and quantiles by outcome and by period; the sentence-ready numbers).
"""
import os, json, glob, re, datetime as dt, collections

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the DISPOSED set is read from code/15_gate1_pooled.py below so that this script cannot define it differently


def scores(pattern):
    out = {}
    for fn in sorted(glob.glob(pattern)):
        for l in open(fn, encoding="utf-8"):
            r = json.loads(l); p = (r.get("parsed") or {}).get("p_disposal")
            if isinstance(p, (int, float)) and r["rcept_no"] not in out: out[r["rcept_no"]] = float(p)
    return out


def last_fy(rec):
    """Latest fiscal year with an observation: from the annual-report extraction (by_fiscal_year) or, for records labelled by the
    holdings tracker (label_source v3_tracker; code/02b reads fiscal years division_year..division_year+6, capped at 2025), from the
    last holdings period of the matched new company (per_new_company[].last_period, e.g. '2020FY')."""
    fys = []
    for it in rec.get("by_fiscal_year") or []:
        m = re.search(r"\d{4}", str(it.get("fy") if isinstance(it, dict) else it))
        if m: fys.append(int(m.group()))
    for pnc in rec.get("per_new_company") or []:
        m = re.search(r"\d{4}", str(pnc.get("last_period") or ""))
        if m and pnc.get("class") == rec.get("outcome"): fys.append(int(m.group()))
    return max(fys) if fys else None


src15 = open(f"{P}/code/15_gate1_pooled.py", encoding="utf-8").read()
m = re.search(r"^DISPOSED\s*=\s*(\{[^}]*\})", src15, flags=re.M)
assert m, "DISPOSED not found in 15_gate1_pooled.py"
DISPOSED = eval(m.group(1))   # {"ipo_listed", "majority_disposed", "partial_sale"} at the time of writing; read, not retyped
rows = []
for fn, src, pat in [("carveout_disposal_tracking_v4.json", "2017+", "llm_judge"), ("carveout_disposal_tracking_2001_2016.json", "2001-2016", "llm_judge_2001_2016")]:
    recs = json.load(open(f"{P}/data/processed/{fn}", encoding="utf-8"))
    cl = scores(f"{P}/results/{pat}/anthropic__identified*.jsonl"); gp = scores(f"{P}/results/{pat}/openai__identified*.jsonl")
    for r in recs:
        k = r["rcept_no"]
        if r["outcome"] not in DISPOSED | {"retained_100"} or k not in cl or k not in gp: continue
        y0 = int(r["division_year"]); disposed = r["outcome"] in DISPOSED
        fc = int(r["first_change_fy"]) - y0 if (disposed and r.get("first_change_fy")) else None
        lf = (last_fy(r) - y0) if last_fy(r) is not None else None
        # a disposed record from the holdings tracker has no first_change_fy; its change lies at or before the last holdings period read,
        # so the last period is an upper bound on its follow-up (recorded as such)
        rows.append({"rcept_no": k, "period_src": src, "disposed": disposed, "followup": fc if (disposed and fc is not None) else lf,
                     "followup_is_upper_bound": bool(disposed and fc is None and lf is not None), "first_change_gap": fc, "last_report_gap": lf, "division_year": y0, "label_source": r.get("label_source")})



def q(xs, p):
    xs = sorted(xs); 
    if not xs: return None
    i = (len(xs) - 1) * p; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def summ(sub):
    f = [r["followup"] for r in sub if r["followup"] is not None]
    return {"n": len(sub), "n_with_followup": len(f), "n_upper_bound_only": sum(r.get("followup_is_upper_bound", False) for r in sub), "min": min(f) if f else None, "median": q(f, 0.5), "p90": q(f, 0.9), "max": max(f) if f else None,
            "share_within_6": (sum(x <= 6 for x in f) / len(f)) if f else None, "n_beyond_6": sum(x > 6 for x in f), "distribution": dict(sorted(collections.Counter(f).items()))}


R = {"generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
     "expectations_preregistered": __doc__.split("PRE-REGISTERED EXPECTATIONS")[1].split("Outputs:")[0].strip(),
     "definitions": "disposed: first_change_fy - division_year; retained: last tracked fiscal year - division_year; fiscal years",
     "n_sample": len(rows), "n_disposed": sum(r["disposed"] for r in rows), "n_retained": sum(not r["disposed"] for r in rows),
     "disposed": summ([r for r in rows if r["disposed"]]), "retained": summ([r for r in rows if not r["disposed"]]), "all": summ(rows),
     "by_period": {p: {"disposed": summ([r for r in rows if r["disposed"] and r["period_src"] == p]), "retained": summ([r for r in rows if not r["disposed"] and r["period_src"] == p])} for p in ("2001-2016", "2017+")},
     "latest_fiscal_year_tracked": max((r["division_year"] + r["last_report_gap"]) for r in rows if r["last_report_gap"] is not None)}
d, t = R["disposed"], R["retained"]
checks = [("(1) sample count equals the manuscript's labelled-with-two-scores count (ValN = 579)", R["n_sample"] == 579, R["n_sample"]),
          ("(2) longest disposed follow-up > 6", d["max"] is not None and d["max"] > 6, d["max"]),
          ("(3) longest retained follow-up >= 15", t["max"] is not None and t["max"] >= 15, t["max"]),
          ("(4) >= 85% of disposed first changes within 6 fiscal years", d["share_within_6"] is not None and d["share_within_6"] >= 0.85, round(d["share_within_6"], 3) if d["share_within_6"] is not None else None),
          ("(5) median retained follow-up > median disposed follow-up", t["median"] is not None and d["median"] is not None and t["median"] > d["median"], (t["median"], d["median"]))]
R["checks"] = [{"expectation": a, "pass": bool(b), "value": c} for a, b, c in checks]
R["n_pass"] = sum(c["pass"] for c in R["checks"]); R["n_checks"] = len(R["checks"])
os.makedirs(f"{P}/results", exist_ok=True)
json.dump(R, open(f"{P}/results/followup_horizon_mde.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"{R['n_pass']}/{R['n_checks']} expectations met; n = {R['n_sample']} (disposed {R['n_disposed']}, retained {R['n_retained']})")
for c in R["checks"]: print(("PASS " if c["pass"] else "FAIL ") + c["expectation"], "|", c["value"])
print("disposed:", {k: v for k, v in d.items() if k != "distribution"}); print("retained:", {k: v for k, v in t.items() if k != "distribution"})
print("disposed distribution:", d["distribution"]); print("retained distribution:", t["distribution"])
