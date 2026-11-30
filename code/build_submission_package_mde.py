#!/usr/bin/env python3
"""build_submission_package_mde.py — assemble the Managerial and Decision Economics (Wiley Research Exchange) upload set from the pipeline outputs.

MDE Author Guidelines (text pasted by the author 2026-11-24, results/journal_search/MDE_AUTHOR_GUIDELINES_pasted_20261124.md): double-blind
(anonymous main document; separate title page with authors, affiliations, correspondence, funding, conflict of interest, ethics, data availability);
Free Format at submission; abstract <= 250 words without citations; 3 cm margins; tables placed after the references in the main document;
figures as separate files; no word or page limit stated; Supporting Information as separate files. Research Exchange slots (user memory
2026-11): Main Document = LaTeX zip + PDF; Title Page; Cover Letter (editors only); Supporting Information (published); Additional File for
reviewers only (the anonymized replication archive).

Outputs (paper/submission_build_mde/):
  01_Main_Manuscript_anonymous.pdf   compiled from paper/tex_mde with \\anontrue and \\inlinefloatsfalse (tables and figures after the references, endfloat)
  01_Main_Manuscript_LaTeX.zip       flat LaTeX bundle (main.tex at the root; section files, bib, generated tables, numbers files, figures); test-compiled to the same text
  02_Title_Page.docx                 from src/cover_page.md (archive identifiers filled from paper/tex_mde/archive_ids.tex)
  03_Cover_Letter.docx               from src/cover_letter.md with {macros} filled from the three numbers files and the build
  04_Supporting_Information.pdf      compiled from paper/tex_mde/supplement.tex (anonymous; cross-references resolved against main.aux)
  05_Replication_Archive_anonymized.zip   replication_repo with author identifiers removed (for review, not for publication)
  06_Figure_1.pdf, 07_Figure_2.pdf   the two main-text figures as separate files (Free Format accepts figures in the text; the files are provided as well)
  main_author.pdf                    author copy (\\anonfalse, floats in place; carries the data availability statement and the platform identifiers) — for the archive audit only
  main_merged.tex                    sections inlined, for the submission gate
  PACKAGE_MANIFEST.md                sizes, sha256, identity-scan results, length checks
Guards: abstract <= 250 words; identity scan of every anonymous file; LaTeX bundle compiles standalone to the same text; no data availability statement in the anonymous main document.
"""
import os, re, sys, json, shutil, zipfile, hashlib, subprocess, datetime as dt, tempfile
from pathlib import Path
P = Path(__file__).resolve().parent.parent
TEX = P / "paper/tex_mde"; BIB = P / "paper/tex"; TAB = P / "paper/tables"; FIG = P / "paper/figures"; OUT = P / "paper/submission_build_mde"; SRC = OUT / "src"
OUT.mkdir(exist_ok=True)
IDENT = ["Jihwan", "Woo, J", "jihwan", "jihwanw", "Amazon Web Services", "Amazon Bedrock", "Bedrock", "us-east-1", "0000-0002-0424-0242", "Nari Kim", "Kim, N", "nari.kim", "Korea Institute of Procurement", "0009-0008-9667-622X", "김나리", "우지환", "KAIST", "Korea University", "zenodo", "captive-spinoff-disclosed-intentions"]
PDFLATEX = ["pdflatex", "-interaction=nonstopmode"]
SUBMISSION_DATE = os.environ.get("SUBMISSION_DATE", "DATE_TO_BE_SET")   # set when the user submits; the letter is not dated before that

def run(cmd, cwd=None): return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
def pdftext(p): return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout
def pdfinfo(p): return subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout
def pages(p): return int(re.search(r"Pages:\s+(\d+)", pdfinfo(p)).group(1))
def latex(stem, cwd):
    for _ in range(2): run(PDFLATEX + [f"{stem}.tex"], cwd=cwd)
    run(["bibtex", stem], cwd=cwd)
    for _ in range(2): run(PDFLATEX + [f"{stem}.tex"], cwd=cwd)
    log = (cwd / f"{stem}.log").read_text(errors="ignore")
    return log.count("\n! "), len(re.findall(r"undefined", log, re.I)), re.findall(r"File `([^']+)' not found", log)
def compile_main(anon: bool, inline: bool, out_pdf: Path, tag: str):
    main = (TEX / "main.tex").read_text()
    main2 = main.replace("\\newif\\ifanon\\anontrue", "\\newif\\ifanon" + ("\\anontrue" if anon else "\\anonfalse"))
    main2 = main2.replace("\\newif\\ifinlinefloats\\inlinefloatstrue", "\\newif\\ifinlinefloats" + ("\\inlinefloatstrue" if inline else "\\inlinefloatsfalse"))
    assert "\\newif\\ifanon" in main2 and "\\newif\\ifinlinefloats" in main2, "switches not found in main.tex"
    (TEX / "main_build.tex").write_text(main2)
    errs, und, missing = latex("main_build", TEX)
    if errs or und or missing: raise SystemExit(f"build ({tag}): {errs} errors, {und} undefined, missing {missing}")
    shutil.copy(TEX / "main_build.pdf", out_pdf); shutil.copy(TEX / "main_build.log", OUT / f"main_{tag}.log")
    for ext in (".aux", ".bbl", ".blg", ".out", ".log", ".tex", ".pdf"): (TEX / f"main_build{ext}").unlink(missing_ok=True)
    return out_pdf

# ---- 1. PDFs (main.aux of the plain compile is needed by the supplement's xr-hyper)
e, u, m = latex("main", TEX)
if e or u or m: raise SystemExit(f"main.tex: {e} errors, {u} undefined, missing {m}")
anon_pdf = compile_main(True, False, OUT / "01_Main_Manuscript_anonymous.pdf", "anon")
author_pdf = compile_main(False, True, OUT / "main_author.pdf", "author")
e, u, m = latex("supplement", TEX)
if e or u or m: raise SystemExit(f"supplement.tex: {e} errors, {u} undefined, missing {m}")
shutil.copy(TEX / "supplement.pdf", OUT / "04_Supporting_Information.pdf")
for src_fig, dst in (("F1_framework_mde.pdf", "06_Figure_1.pdf"), ("F2_signal_outcomes_jifma.pdf", "07_Figure_2.pdf")):
    if (FIG / src_fig).exists(): shutil.copy(FIG / src_fig, OUT / dst)

# ---- 2. counts for the cover letter and the manifest
nums = {}
for nf in ("numbers.tex", "numbers_model_mde.tex", "numbers_rigor_mde.tex"):
    nums.update(dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (TAB / nf).read_text())))
ids = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (TEX / "archive_ids.tex").read_text()))
txt = pdftext(anon_pdf); i = txt.find("Abstract"); j = txt.find("Keywords"); abstract = txt[i + 8:j]
abstract_words = len(abstract.split())
if abstract_words > 250: raise SystemExit(f"abstract has {abstract_words} words (MDE limit 250)")
if re.search(r"\(\d{4}[a-z]?\)|et al\.", abstract): raise SystemExit("the abstract contains a citation (MDE: no citations in the abstract)")
k = txt.find("Introduction"); m_ref = re.search(r"\n\s*References\s*\n", txt[k:]); m = k + m_ref.start() if m_ref else len(txt)
main_words = len(re.findall(r"[A-Za-z][A-Za-z\-']*", txt[k:m]))
main_pages = pages(anon_pdf); supp_pages = pages(OUT / "04_Supporting_Information.pdf")
if "data availability" in txt.lower(): raise SystemExit("the anonymous main document contains a data availability statement (it names the repository) — keep it on the title page")
def plain(v): return v.replace("$-$", "−").replace("$<$", "<").replace("\\%", "%").replace("{}", "")
fill = {k2: plain(v) for k2, v in nums.items()}
fill.update({"MAIN_PAGES": str(main_pages), "SUPP_PAGES": str(supp_pages), "MAIN_WORDS": f"about {main_words:,}", "ABSTRACT_WORDS": str(abstract_words)})

# ---- 3. Word documents (title page, cover letter)
for src, dst in (("cover_page.md", "02_Title_Page.docx"), ("cover_letter.md", "03_Cover_Letter.docx")):
    s = (SRC / src).read_text()
    s = s.replace("DATE_PLACEHOLDER", SUBMISSION_DATE).replace("ARCHIVE_VERSION_DOI", ids.get("ArchiveVersionDOI", "PENDING")).replace("ARCHIVE_CONCEPT_DOI", ids.get("ArchiveConceptDOI", "PENDING")).replace("ARCHIVE_TAG", ids.get("ArchiveTag", "PENDING"))
    s = re.sub(r"\{([A-Za-z_]+)\}", lambda mm: fill.get(mm.group(1), mm.group(0)), s)
    left = re.findall(r"\{[A-Za-z_]+\}", s)
    if left: raise SystemExit(f"{src}: unfilled placeholders {left}")
    tmp = OUT / ("_" + src); tmp.write_text(s); r = run(["pandoc", str(tmp), "-o", str(OUT / dst)]); tmp.unlink()
    if r.returncode: raise SystemExit(f"pandoc failed for {src}: {r.stderr[-300:]}")

# ---- 4. flat LaTeX bundle (main.tex at the root; ../tables, ../figures, ../tex paths rewritten; anon + endfloat switches set as submitted)
bundle = OUT / "01_Main_Manuscript_LaTeX.zip"
def resolve_anon(s):
    r"""Resolve \ifanon ... \else ... \fi to the anonymous branch so that the editable source carries no author-identifying text (2026-11-28)."""
    s = re.sub(r"\\ifanon(.*?)\\else(.*?)\\fi", lambda mm: mm.group(1), s, flags=re.S)
    return re.sub(r"\\ifanon(.*?)\\fi", lambda mm: mm.group(1), s, flags=re.S)
def flat(s): return resolve_anon(s).replace("../tables/", "").replace("../figures/", "").replace("../tex/", "")
sec_text = "".join(f.read_text() for f in TEX.glob("sec*.tex")) + (TEX / "tab_theory_hyp_mde.tex").read_text() + (TEX / "main.tex").read_text()
used_tables = set(re.findall(r"\\input\{\.\./tables/([A-Za-z_]+)\}", sec_text))
used_figs = set(re.findall(r"\{\.\./figures/([A-Za-z0-9_]+\.pdf)\}", sec_text))
with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(TEX.glob("*.tex")):
        if f.name in ("supplement.tex", "sec9_availability.tex", "main_build.tex"): continue
        s = f.read_text()
        if f.name == "main.tex":
            s = s.replace("\\newif\\ifinlinefloats\\inlinefloatstrue", "\\newif\\ifinlinefloats\\inlinefloatsfalse").replace("\\ifanon\\else\\input{sec9_availability}\\fi", "").replace("\\newif\\ifanon\\anontrue   % the package builder sets \\anonfalse for the author copy", "\\newif\\ifanon\\anontrue")
        if f.name == "archive_ids.tex":
            z.writestr(f.name, "\\newcommand{\\ArchiveTag}{(see title page)}\n\\newcommand{\\ArchiveVersionDOI}{(see title page)}\n\\newcommand{\\ArchiveConceptDOI}{(see title page)}\n"); continue
        z.writestr(f.name, flat(s))
    for f in sorted(BIB.glob("*.bib")): z.write(f, f.name)
    for t in sorted(used_tables): z.write(TAB / f"{t}.tex", f"{t}.tex")
    for g in sorted(used_figs): z.write(FIG / g, g)
    z.writestr("README.txt", "Main document: main.tex (anonymous; tables and figures after the references). Compile: pdflatex main; bibtex main; pdflatex main; pdflatex main. Section files, generated tables (T_*.tex, numbers*.tex), figures and the bibliography are at the root.\n")
with tempfile.TemporaryDirectory() as td:
    with zipfile.ZipFile(bundle) as z: z.extractall(td)
    btex = Path(td); e, u, m = latex("main", btex)
    if e or u or m or not (btex / "main.pdf").exists(): raise SystemExit(f"LaTeX bundle does not compile standalone: {e} errors, {u} undefined, missing {m}")
    if pages(btex / "main.pdf") != main_pages: raise SystemExit(f"bundle compiles to {pages(btex / 'main.pdf')} pages, the submitted PDF has {main_pages}")
    if pdftext(btex / "main.pdf") != pdftext(anon_pdf): raise SystemExit("LaTeX bundle PDF text differs from the submitted PDF")

# ---- 5. anonymized replication archive for review
repo = P / "replication_repo"
SCRUB = [(re.escape(x), "[redacted]") for x in ("jihwan.woo@gmail.com", "Jihwan Woo", "jihwanw", "Woo, Jihwan", "0000-0002-0424-0242", "Amazon Web Services, Seoul, Republic of Korea", "Amazon Web Services", "nari.kim@kakao.com", "Nari Kim", "Kim, Nari", "0009-0008-9667-622X", "Korea Institute of Procurement, Seoul, Republic of Korea", "Korea Institute of Procurement", "captive-spinoff-disclosed-intentions", "10.5281/zenodo.24220450", "10.5281/zenodo.23660635")]
for extra in re.findall(r"10\.5281/zenodo\.\d+", (TEX / "archive_ids.tex").read_text()): SCRUB.append((re.escape(extra), "[redacted]"))
rep = OUT / "05_Replication_Archive_anonymized.zip"
with zipfile.ZipFile(rep, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(repo.rglob("*")):
        if not f.is_file() or ".git" in f.parts or "__pycache__" in f.parts: continue
        rel = f.relative_to(repo).as_posix()
        if rel in ("CITATION.cff", ".zenodo.json", "LICENSE") or rel.startswith("code/build_"): continue   # builder files carry the identity lists
        if f.suffix in (".py", ".md", ".tex", ".bib", ".txt", ".json", ".jsonl", ".csv", ".cff", ".yml", ".yaml"):
            s = f.read_text(errors="ignore")
            for pat, repl in SCRUB: s = re.sub(pat, repl, s)
            s = re.sub(r"/Users/[A-Za-z0-9_]+/", "/Users/[redacted]/", s); z.writestr("replication/" + rel, s)
        else: z.write(f, "replication/" + rel)
    z.writestr("replication/ANONYMIZED_COPY.txt", "This copy of the replication archive has author identifiers removed for double-blind review. The public release (with its DOI) is named on the title page.\n")

# ---- 6. identity scan
report = []
def scan_text(label, s): hits = sorted({x for x in IDENT if x.lower() in s.lower()}); report.append((label, hits))
scan_text("01_Main_Manuscript_anonymous.pdf text", pdftext(anon_pdf)); scan_text("01_Main_Manuscript_anonymous.pdf metadata", pdfinfo(anon_pdf))
scan_text("04_Supporting_Information.pdf text", pdftext(OUT / "04_Supporting_Information.pdf")); scan_text("04_Supporting_Information.pdf metadata", pdfinfo(OUT / "04_Supporting_Information.pdf"))
# In the code archive the API platform and its region are method facts, not author identifiers (decision of 2026-11-16, replication_repo commit 8e3aeaf, kept here);
# "KAIST" occurs inside a filing text quoted in a model's judgment file; "zenodo" survives as the host name after every DOI has been redacted.
ALLOWED_IN_ARCHIVE = {"Amazon Bedrock", "Bedrock", "us-east-1", "KAIST", "zenodo"}
allowed_hits = {}
for zname in (bundle, rep):
    with zipfile.ZipFile(zname) as z:
        hits_all = {}
        for n in z.namelist():
            if n.endswith((".pdf", ".png", ".parquet", ".sty", ".xlsx")): continue
            s = z.read(n).decode("utf-8", "ignore")
            for x in IDENT:
                if x.lower() in s.lower(): hits_all.setdefault(x, []).append(n)
        if zname is rep:
            allowed_hits = {k: v for k, v in hits_all.items() if k in ALLOWED_IN_ARCHIVE}; hits_all = {k: v for k, v in hits_all.items() if k not in ALLOWED_IN_ARCHIVE}
        report.append((zname.name, sorted(hits_all)))
        if hits_all: (OUT / f"identity_hits_{zname.stem}.json").write_text(json.dumps(hits_all, indent=1, ensure_ascii=False))
        elif (OUT / f"identity_hits_{zname.stem}.json").exists(): (OUT / f"identity_hits_{zname.stem}.json").unlink()

# ---- 7. merged tex for the gate
merged = (TEX / "main.tex").read_text()
def inline(mm):
    f = TEX / (mm.group(1) + ".tex")
    return f.read_text() if f.exists() else mm.group(0)
merged = re.sub(r"\\input\{(sec\d[A-Za-z0-9_]*|tab_theory_hyp_mde|archive_ids)\}", inline, merged)
(OUT / "main_merged.tex").write_text(merged)

# ---- 8. manifest
lines = [f"# MDE submission package — built {dt.datetime.now().isoformat(timespec='minutes')}", "",
         f"Main anonymous PDF: {main_pages} pages (tables and figures after the references); {main_words:,} words introduction–references; abstract {abstract_words} words. Supporting Information: {supp_pages} pages. Author copy (floats in place): {pages(author_pdf)} pages.",
         f"Archive identifiers used on the title page: tag {ids.get('ArchiveTag')}, version DOI {ids.get('ArchiveVersionDOI')}, concept DOI {ids.get('ArchiveConceptDOI')}.", "",
         "| File | Bytes | sha256 (16) |", "|---|---|---|"]
for f in sorted(OUT.iterdir()):
    if f.is_file() and f.suffix in (".pdf", ".zip", ".docx"): lines.append(f"| {f.name} | {f.stat().st_size:,} | {sha(f)} |")
lines += ["", "## Identity scan (anonymous files)", "", "| File | Hits |", "|---|---|"] + [f"| {a} | {', '.join(b) if b else 'none'} |" for a, b in report]
clean = all(not b for a, b in report)
lines += ["", f"Identity scan: {'PASS' if clean else 'FAIL — see identity_hits_*.json'}", f"Allowed hits in the review archive (method facts, not identifiers): {', '.join(f'{k} ({len(v)} files)' for k, v in sorted(allowed_hits.items())) or 'none'}", "", "Research Exchange slots: Main Document = 01 (LaTeX zip + PDF); Title Page = 02; Cover Letter = 03 (editors only); Supporting Information = 04 (published with the article); Additional File for reviewers = 05; Figures = 06, 07 (also in the main document)."]
(OUT / "PACKAGE_MANIFEST.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
if not clean: raise SystemExit("identity scan failed")
