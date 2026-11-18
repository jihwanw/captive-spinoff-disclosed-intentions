"""build_docx_jifma.py — the anonymous main document as MS Word, from the same LaTeX sources as the PDF (JIFMA submission form, read
2026-11-17: "Anonymized Main Document — Required — MS Word"; the title page is also Word; the cover letter any document type).

Pipeline (deterministic; no number is typed here):
  1. assemble one LaTeX body from paper/tex_jifma/main.tex's inputs (sec0..sec6, the generated tables) with the numbers.tex macros in the preamble, so
     pandoc expands every \\Macro{} itself;
  2. resolve \\ref / \\eqref from main.aux (the PDF's own numbering), number the display equations, prefix section numbers to headings, turn apacite
     \\cite / \\citeA into \\citep / \\citet, drop LaTeX-only layout (\\tabnote → "Note." paragraph, column-spec prefixes, booktabs trims, \\FloatBarrier);
  3. render every figure PDF to PNG (300 dpi) for Word;
  4. pandoc → docx with citeproc (APA CSL) on the two .bib files;
  5. python-docx: Times New Roman 12 pt, double-spaced body, single-spaced tables, page numbers, core properties scrubbed;
  6. checks: every macro value used in the PDF text is in the docx text; no unresolved command, reference or citation; identity scan.
Usage: python code/build_docx_jifma.py [out.docx]   (defaults to paper/submission_build_jifma/01_Main_Manuscript_anonymous.docx)
Requires main.aux from a current PDF build (the builder compiles main.tex first) and pandoc >= 3.
"""
import re, sys, subprocess, zipfile
from pathlib import Path

P = Path(__file__).resolve().parent.parent
TEX = P / "paper/tex_jifma"; TAB = P / "paper/tables"; FIG = P / "paper/figures"; OUT = P / "paper/submission_build_jifma"
WORK = OUT / "docx_work"; WORK.mkdir(parents=True, exist_ok=True)
IDENT = ["Jihwan", "Woo, J", "jihwan", "jihwanw", "Amazon Web Services", "Amazon Bedrock", "Bedrock", "0000-0002-0424-0242", "Nari Kim", "Kim, N", "nari.kim", "Korea Institute of Procurement", "0009-0008-9667-622X", "김나리", "KAIST", "Korea University", "우지환"]


def read(p): return Path(p).read_text(encoding="utf-8")


def strip_comments(s):
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in s.splitlines())


def inline_inputs(s):
    def rep(m):
        name = m.group(1)
        f = (TEX / f"{name}.tex") if not name.startswith("../") else (TEX / f"{name}.tex").resolve()
        return "\n" + strip_comments(read(f)) + "\n"
    while re.search(r"\\input\{([^}]+)\}", s):
        s = re.sub(r"\\input\{([^}]+)\}", rep, s)
    return s


def replace_cmd_with_arg(s, cmd, wrap):
    """replace \\cmd{...} (balanced braces) by wrap(arg)."""
    out, i, n = [], 0, len(s)
    while True:
        j = s.find(cmd + "{", i)
        if j < 0: out.append(s[i:]); break
        out.append(s[i:j]); k = j + len(cmd) + 1; depth = 1
        while k < n and depth:
            if s[k] == "{": depth += 1
            elif s[k] == "}": depth -= 1
            k += 1
        out.append(wrap(s[j + len(cmd) + 1:k - 1])); i = k
    return "".join(out)


def labels_from_aux(aux):
    lab = {}
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}", aux): lab[m.group(1)] = m.group(2)
    return lab


def main(out_path):
    main_tex = read(TEX / "main.tex")
    assert "\\anontrue" in main_tex, "anon switch not found"
    aux = read(TEX / "main.aux"); lab = labels_from_aux(aux)
    body_files = re.findall(r"^\\input\{(sec\d[^}]*)\}", main_tex, re.M)
    body_files = [f for f in body_files if not f.startswith("sec7")]           # sec7 = author copy only
    body = "\n".join(strip_comments(read(TEX / f"{f}.tex")) for f in body_files)
    body = inline_inputs(body)

    # --- cross-references from the PDF's aux
    missing = sorted({m for m in re.findall(r"\\(?:eq)?ref\{([^}]+)\}", body) if m not in lab})
    assert not missing, f"labels not in main.aux: {missing}"
    body = re.sub(r"\\eqref\{([^}]+)\}", lambda m: f"({lab[m.group(1)]})", body)
    body = re.sub(r"\\ref\{([^}]+)\}", lambda m: lab[m.group(1)], body)
    # --- floats: pandoc numbers neither table nor figure captions and repeats a table caption for every tabular inside the environment,
    #     so each float becomes a bold caption paragraph "Table N. …" (N from main.aux) followed by its panels and its Note paragraph
    def float_block(m):
        kind, inner = m.group(1), m.group(2)
        lm = re.search(r"\\label\{((?:tab|fig):[^}]+)\}", inner); num = lab[lm.group(1)] if lm else "?"
        cap = {"c": None}
        inner = replace_cmd_with_arg(inner, "\\caption", lambda a: cap.__setitem__("c", a) or "")
        assert cap["c"], ("float without caption", inner[:80])
        word = "Table" if kind == "table" else "Figure"
        return f"\n\n\\textbf{{{word} {num}. {cap['c']}}}\n\n" + inner + "\n\n"
    body = re.sub(r"\\begin\{(table|figure)\}(?:\[[^\]]*\])?(.*?)\\end\{\1\}", float_block, body, flags=re.S)
    # --- numbered display equations: \begin{equation}\label{eq:x} ... \end{equation} -> \[ ... \qquad (n) \]
    def eq(m):
        inner = m.group(1); lm = re.search(r"\\label\{([^}]+)\}", inner)
        num = lab[lm.group(1)] if lm else None
        inner = re.sub(r"\\label\{[^}]+\}", "", inner).strip()
        return "\n\\[ " + inner + " \\]\n" + (f"\nEQNUMTOKEN{num}\n" if num else "")   # the marker paragraph becomes the right-aligned number in Word
    body = re.sub(r"\\begin\{equation\}(.*?)\\end\{equation\}", eq, body, flags=re.S)
    body = re.sub(r"\\label\{[^}]+\}", "", body)
    # --- section numbers in headings (pandoc's docx writer leaves headings unnumbered)
    counters = [0, 0]
    def head(m):
        level, title = m.group(1), m.group(2)
        if level == "section": counters[0] += 1; counters[1] = 0; num = f"{counters[0]}"
        else: counters[1] += 1; num = f"{counters[0]}.{counters[1]}"
        return f"\\{level}{{{num} {title}}}"
    body = re.sub(r"\\(section|subsection)\{([^}]*)\}", head, body)
    # --- citations: apacite -> natbib forms pandoc understands
    body = body.replace("\\protect\\citeA", "\\citeA")
    body = body.replace("\\citeA{", "\\citet{").replace("\\cite{", "\\citep{")
    # --- table notes and layout-only commands
    body = replace_cmd_with_arg(body, "\\tabnote", lambda a: "\n\n\\emph{Note.} " + a + "\n\n")
    body = re.sub(r"(\\begin\{tabular\})", r"\n\n\1", body); body = re.sub(r"(\\end\{tabular\})", r"\1\n\n", body)
    body = re.sub(r">\{\\raggedright\\arraybackslash\}|>\{\\raggedleft\\arraybackslash\}|>\{\\centering\\arraybackslash\}", "", body)
    body = re.sub(r"\\cmidrule(\([^)]*\))?\{[^}]*\}", "", body)
    body = body.replace("\\par", "\n\n")
    for cmd in ("\\FloatBarrier", "\\clearpage", "\\centering", "\\singlespacing", "\\noindent", "\\medskip", "\\smallskip", "\\scriptsize", "\\footnotesize", "\\small"):
        body = body.replace(cmd + "{}", " ").replace(cmd, " ")
    body = re.sub(r"\\setlength\{\\tabcolsep\}\{[^}]*\}|\\renewcommand\{\\arraystretch\}\{[^}]*\}|\\thispagestyle\{[^}]*\}", "", body)
    body = re.sub(r"\\begin\{(table|figure)\}\[[^\]]*\]", r"\\begin{\1}", body)
    # --- inline math that Word should carry as text (a math object for every minus sign is unreadable and invisible to text extraction)
    for a, b in (("$-$", "\u2212"), ("$<$", "<"), ("$>$", ">"), ("$\\le$", "\u2264"), ("$\\ge$", "\u2265"), ("$\\times$", "\u00d7"), ("$\\rightarrow$", "\u2192"),
                 ("$p$", "\\emph{p}"), ("$n$", "\\emph{n}"), ("$S$", "\\emph{S}"), ("$t$", "\\emph{t}"), ("$r$", "\\emph{r}"), ("$\\kappa$", "\u03ba"), ("$R^2$", "R\u00b2"), ("$\\Delta$", "\u0394")):
        body = body.replace(a, b)
    # --- figures: PDF -> PNG
    def fig(m):
        pdf = (TEX / m.group(2)).resolve(); png = WORK / (pdf.stem + ".png")
        subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", str(pdf), str(png.with_suffix(""))], check=True)
        return f"\\includegraphics[width=6.5in]{{{png.name}}}"
    body = re.sub(r"\\includegraphics(\[[^\]]*\])?\{([^}]+)\}", fig, body)
    # --- the abstract heading and keywords block are in sec0; the title goes through \title/\maketitle
    title = re.search(r"\\title\{([^}]+)\}", main_tex).group(1)
    macros = strip_comments(read(TAB / "numbers.tex"))
    for a, b in (("$-$", "\u2212"), ("$<$", "<"), ("$>$", ">"), ("$\\le$", "\u2264"), ("$\\ge$", "\u2265"), ("$\\times$", "\u00d7")):
        macros = macros.replace(a, b)   # macro values carry the same inline-math fragments as the body
    doc = ("\\documentclass{article}\n\\usepackage{amsmath}\\usepackage{graphicx}\\usepackage{booktabs}\\usepackage{array}\n"
           + macros + "\n\\newcommand{\\captive}{captive spin-off}\n"
           + f"\\title{{{title}}}\n\\begin{{document}}\n\\maketitle\n" + body
           + "\n\n\\section*{References}\n\n\\end{document}\n")
    src = WORK / "main_for_docx.tex"; src.write_text(doc, encoding="utf-8")
    leftovers = sorted(set(re.findall(r"\\(citeA|protect|tabnote|FloatBarrier|input)\b", body)))
    assert not leftovers, leftovers

    # --- pandoc
    import shutil
    for f in (P / "paper/tex/refs.bib", P / "paper/tex/refs_manual.bib", TEX / "apa.csl"): shutil.copy(f, WORK / f.name)
    cmd = ["pandoc", src.name, "-f", "latex", "-t", "docx", "--citeproc", "--csl", "apa.csl", "--bibliography", "refs.bib", "--bibliography", "refs_manual.bib", "-o", str(Path(out_path).resolve())]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(WORK))
    if r.returncode: raise SystemExit("pandoc failed:\n" + r.stderr[-3000:])
    warn = [ln for ln in r.stderr.splitlines() if ln.strip()]
    (WORK / "pandoc.log").write_text("\n".join(warn), encoding="utf-8")

    # --- python-docx post-processing
    import docx
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_LINE_SPACING
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = docx.Document(str(out_path))
    for st in d.styles:
        try:
            if st.type == 1 and st.font is not None:   # paragraph styles
                st.font.name = "Times New Roman"
                rpr = st.element.get_or_add_rPr(); rf = rpr.find(qn("w:rFonts"))
                if rf is None: rf = OxmlElement("w:rFonts"); rpr.append(rf)
                for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"): rf.set(qn(k), "Times New Roman")
                for k in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
                    if rf.get(qn(k)) is not None: del rf.attrib[qn(k)]
        except Exception: pass
    from docx.shared import RGBColor
    for name, size in (("Normal", 12), ("Body Text", 12), ("First Paragraph", 12), ("Compact", 12), ("Title", 14), ("Heading 1", 12), ("Heading 2", 12), ("Heading 3", 12), ("Abstract", 12), ("Bibliography", 12), ("Footnote Text", 10)):
        try:
            st = d.styles[name]; st.font.size = Pt(size); st.font.color.rgb = RGBColor(0, 0, 0)
            if name.startswith("Heading") or name == "Title": st.font.bold = True
        except KeyError: pass
    for sec in d.sections:
        sec.page_width, sec.page_height = Inches(8.5), Inches(11)   # Letter, stated explicitly (Word would otherwise take the locale default)
        sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
        # page number in the footer
        fp = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph(); fp.alignment = 1
        run = fp.add_run(); fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE"); run._r.append(fld)
    in_table_paras = {p._p for t in d.tables for row in t.rows for c in row.cells for p in c.paragraphs}
    for p in d.paragraphs:
        pf = p.paragraph_format
        if p._p in in_table_paras: continue
        if p.style.name.startswith("Heading") or p.style.name == "Title":
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE; continue
        if p.style.name == "Bibliography":   # JIFMA: double-spaced except quotations, endnotes and references
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE; pf.space_after = Pt(6); continue
        pf.line_spacing_rule = WD_LINE_SPACING.DOUBLE
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE; p.paragraph_format.space_after = Pt(0)
                    for rn in p.runs: rn.font.size = Pt(9 if len(t.columns) <= 6 else 8)
        tblPr = t._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "bottom"):
            b = OxmlElement(f"w:{side}"); b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "8"); b.set(qn("w:space"), "0"); b.set(qn("w:color"), "000000"); borders.append(b)
        for side in ("left", "right", "insideH", "insideV"):
            b = OxmlElement(f"w:{side}"); b.set(qn("w:val"), "nil"); borders.append(b)
        for old in tblPr.findall(qn("w:tblBorders")): tblPr.remove(old)
        tblPr.append(borders)
        if t.rows:   # rule under the header row (booktabs \midrule)
            for c in t.rows[0].cells:
                tcPr = c._tc.get_or_add_tcPr(); tcb = OxmlElement("w:tcBorders"); b = OxmlElement("w:bottom")
                b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:space"), "0"); b.set(qn("w:color"), "000000"); tcb.append(b); tcPr.append(tcb)
        for row in t.rows:
            trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
    for p in d.paragraphs:
        if p.text.startswith("Note.") or p.text.startswith("Panel ") or p.text.startswith("Table ") and len(p.text) < 160 or p.text.startswith("Figure ") and len(p.text) < 160:
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE; p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(6)
            if p.text.startswith("Note."):
                for rn in p.runs: rn.font.size = Pt(10)
    # numbered display equations: a borderless three-column table keeps the equation centred in display style and the number flush right
    import copy
    M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    def cell(width_tw, para):
        tc = OxmlElement("w:tc"); tcPr = OxmlElement("w:tcPr"); w_ = OxmlElement("w:tcW"); w_.set(qn("w:w"), str(width_tw)); w_.set(qn("w:type"), "dxa"); tcPr.append(w_)
        tcb = OxmlElement("w:tcBorders")   # pandoc's default table style draws a rule under the first row; cell borders override it
        for side in ("top", "left", "bottom", "right"):
            b = OxmlElement(f"w:{side}"); b.set(qn("w:val"), "nil"); tcb.append(b)
        tcPr.append(tcb)
        va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center"); tcPr.append(va); tc.append(tcPr); tc.append(para); return tc
    def single_spaced(ppr):
        for e in ppr.findall(qn("w:spacing")): ppr.remove(e)
        sp = OxmlElement("w:spacing"); sp.set(qn("w:line"), "240"); sp.set(qn("w:lineRule"), "auto"); sp.set(qn("w:before"), "120"); sp.set(qn("w:after"), "120"); ppr.append(sp)
    def plain_para(text, jc):
        pp = OxmlElement("w:p"); ppr = OxmlElement("w:pPr"); j = OxmlElement("w:jc"); j.set(qn("w:val"), jc); ppr.append(j); single_spaced(ppr); pp.append(ppr)
        if text:
            r = OxmlElement("w:r"); tx = OxmlElement("w:t"); tx.text = text; r.append(tx); pp.append(r)
        return pp
    n_eq = 0
    for p in list(d.paragraphs):
        m = re.fullmatch(r"EQNUMTOKEN(\d+)", p.text.strip())
        if not m: continue
        num = m.group(1); mp = p._p.getprevious()
        while mp is not None and mp.find(".//{%s}oMathPara" % M) is None: mp = mp.getprevious()
        assert mp is not None, f"no display equation before marker {num}"
        for r in mp.iter("{%s}r" % M):   # equation runs at the body size
            rpr = r.find(qn("w:rPr"))
            if rpr is None: rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
            for tag in ("w:sz", "w:szCs"):
                e = rpr.find(qn(tag))
                if e is None: e = OxmlElement(tag); rpr.append(e)
                e.set(qn("w:val"), "24")
        ppr = mp.find(qn("w:pPr"))
        if ppr is None: ppr = OxmlElement("w:pPr"); mp.insert(0, ppr)
        single_spaced(ppr)
        tbl = OxmlElement("w:tbl"); tblPr = OxmlElement("w:tblPr")
        tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), "9360"); tw.set(qn("w:type"), "dxa"); tblPr.append(tw)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        bd = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            b = OxmlElement(f"w:{side}"); b.set(qn("w:val"), "nil"); bd.append(b)
        tblPr.append(bd)
        look = OxmlElement("w:tblLook")
        for k, v in (("w:firstRow", "0"), ("w:lastRow", "0"), ("w:firstColumn", "0"), ("w:lastColumn", "0"), ("w:noHBand", "1"), ("w:noVBand", "1"), ("w:val", "0000")): look.set(qn(k), v)
        tblPr.append(look); tbl.append(tblPr)
        grid = OxmlElement("w:tblGrid")
        for wdt in (720, 7920, 720):
            gc = OxmlElement("w:gridCol"); gc.set(qn("w:w"), str(wdt)); grid.append(gc)
        tbl.append(grid)
        tr = OxmlElement("w:tr"); trPr = OxmlElement("w:trPr"); trPr.append(OxmlElement("w:cantSplit")); tr.append(trPr)
        parent = mp.getparent(); idx = list(parent).index(mp); parent.remove(mp)
        tr.append(cell(720, plain_para("", "left"))); tr.append(cell(7920, mp)); tr.append(cell(720, plain_para(f"({num})", "right")))
        tbl.append(tr); parent.insert(idx, tbl)
        p._p.getparent().remove(p._p); n_eq += 1
    assert n_eq == len(re.findall(r"EQNUMTOKEN\d+", body)), (n_eq, "equation markers")
    cp = d.core_properties; cp.author = ""; cp.last_modified_by = ""; cp.comments = ""; cp.title = title; cp.subject = ""; cp.keywords = ""
    d.save(str(out_path))

    # --- checks
    d = docx.Document(str(out_path))
    with zipfile.ZipFile(out_path) as z: docxml = z.read("word/document.xml").decode("utf-8", "ignore")
    txt = "".join(re.findall(r"<(?:w|m):t(?: [^>]*)?>([^<]*)</(?:w|m):t>|(</w:p>)", docxml) and [(" " if m[1] else m[0]) for m in re.findall(r"<(?:w|m):t(?: [^>]*)?>([^<]*)</(?:w|m):t>|(</w:p>)", docxml)])
    txt = txt.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    bad = re.findall(r"\\[A-Za-z]{2,}|\?\?|\[@[A-Za-z]|\*\*\?\*\*|\\citet|\\citep", txt)
    pdf_txt = subprocess.run(["pdftotext", "-layout", str(OUT / "01_Main_Manuscript_anonymous.pdf"), "-"], capture_output=True, text=True).stdout
    used = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", macros))
    def plain(v): return v.replace("$-$", "\u2212").replace("$<$", "<").replace("\\%", "%").replace("$\\le$", "\u2264").replace("~", " ").replace("$", "").replace("\\,", "")
    body_macros = sorted({m for m in re.findall(r"\\([A-Z][A-Za-z]+)\{\}", body) if m in used})
    not_in_docx = [m for m in body_macros if plain(used[m]) not in txt and plain(used[m]).replace("−", "-") not in txt]
    with zipfile.ZipFile(out_path) as z: xml = " ".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
    ident = [x for x in IDENT if x.lower() in xml.lower()]
    n_tables, n_figs = len([t for t in d.tables if t._tbl.tblPr.find(qn("w:tblLayout")) is None]), len(d.inline_shapes)
    report = {"pages_pdf": int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(OUT / "01_Main_Manuscript_anonymous.pdf")], capture_output=True, text=True).stdout).group(1)),
              "docx_words": len(re.findall(r"[A-Za-z][A-Za-z\-']*", txt)), "pdf_words": len(re.findall(r"[A-Za-z][A-Za-z\-']*", pdf_txt)),
              "tables": n_tables, "figures": n_figs, "macros_in_body": len(body_macros), "macro_values_missing_in_docx": not_in_docx,
              "unresolved": sorted(set(bad))[:20], "identity_hits": ident, "pandoc_warnings": len(warn)}
    (WORK / "DOCX_BUILD_REPORT.json").write_text(__import__("json").dumps(report, indent=1), encoding="utf-8")
    print(report)
    if not_in_docx or bad or ident: raise SystemExit("docx check FAILED (see report)")
    return report


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "01_Main_Manuscript_anonymous.docx")
