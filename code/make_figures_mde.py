#!/usr/bin/env python3
"""make_figures_mde.py — Figure 1 for the MDE manuscript: the conceptual figure of make_figures_jifma.py with the hypothesis labels of the
MDE text (focused review r1, (D)12: the figure said "H4c deterrence and bonding" while Tables 2 and 11 say "H4c bonding"; the listing review
is untested and is not part of H4c). Everything else (geometry, data figures) is reused unchanged from make_figures_jifma.py, which is
executed with the F1 label strings replaced and its output name changed to F1_framework_mde.pdf.
"""
import os
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(f"{P}/code/make_figures_jifma.py", encoding="utf-8").read()
OLD_H4A = '"H4a information — statements appear with the form; forecast unchanged; reception is the package\'s\\n"'
NEW_H4A = '"H4a — block with the form; forecast unchanged (mandate alone); fewer filings only with a division cost\\n"'
OLD_H4C = '"H4c deterrence and bonding — binding commitments separate intentions; listing review untested"'
NEW_H4C = '"H4c bonding — binding below soft below recital in disposal risk, within the undertaking\'s scope"'
OLD_H4B = '"H4b compensation — the appraisal right is a put, priced at the announcement\\n"'
NEW_H4B = '"H4b compensation — return rises with the put\'s moneyness (imposed pricing rule, not derived)\\n"'   # focused review r3, MUST-FIX 1
OLD_H3C = '"H3c: the one-year loss is larger for parents with small controlling blocks"'
NEW_H3C = '"H3c: small-block parents rank lower in the following year\'s returns (ordinal, ancillary)"'   # focused review r8, D5
OLD_FS = 'scope", fs=9.5, lw=0.9)'
NEW_FS = 'scope", fs=9.0, lw=0.9)'   # smaller font for the four-line reform box after the labels regained their qualifications (r8, D5)
OLD_OUT = 'fig.savefig(f"{FIG}/F1_framework_jifma.pdf", bbox_inches="tight"); plt.close(fig)'
NEW_OUT = 'fig.savefig(f"{FIG}/F1_framework_mde.pdf", bbox_inches="tight"); plt.close(fig)'
for a, b in ((OLD_H4A, NEW_H4A), (OLD_H4B, NEW_H4B), (OLD_H4C, NEW_H4C), (OLD_H3C, NEW_H3C), (OLD_FS, NEW_FS), (OLD_OUT, NEW_OUT)):
    assert src.count(a) == 1, a[:60]
    src = src.replace(a, b)
src = src.split("# ---- F2 (JIFMA size)")[0] + '\nprint("written F1_framework_mde.pdf")\n'   # stop after F1; the data figures are reused unchanged
exec(compile(src, "make_figures_jifma_F1_mde", "exec"), {"__file__": f"{P}/code/make_figures_jifma.py", "__name__": "mde_figures"})
