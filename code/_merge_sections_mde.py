"""_merge_sections_mde.py — inline the section files of paper/tex_mde/main.tex (not the table fragments) into
paper/submission_build_mde/main_sections_merged.tex for the interpretation / mechanism audits, and write the macro file filtered to
the macros that merged tex and its table fragments use (/tmp/mde_audit/numbers_mde_used.tex, fragments copied to /tmp/mde_audit/tables)."""
import re, os, shutil
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
main = open(f"{P}/paper/tex_mde/main.tex", encoding="utf-8").read()
def inl(m):
    name = m.group(1)
    if name.startswith("sec") or name == "archive_ids": return open(f"{P}/paper/tex_mde/{name}.tex", encoding="utf-8").read()
    return m.group(0)
merged = re.sub(r"\\input\{([A-Za-z0-9_]+)\}", inl, main)
merged = re.sub(r"\\ifanon\\else\\input\{sec9_availability\}\\fi.*", "", merged)
out = f"{P}/paper/submission_build_mde/main_sections_merged.tex"; open(out, "w", encoding="utf-8").write(merged)
used = set(re.findall(r"\\([A-Za-z]+)\{\}", merged)); frags = re.findall(r"\\input\{\.\./tables/([A-Za-z0-9_]+)\}", merged)
os.makedirs("/tmp/mde_audit/tables", exist_ok=True)
for f in os.listdir("/tmp/mde_audit/tables"): os.remove(f"/tmp/mde_audit/tables/{f}")
for f in frags:
    shutil.copy(f"{P}/paper/tables/{f}.tex", f"/tmp/mde_audit/tables/{f}.tex"); used |= set(re.findall(r"\\([A-Za-z]+)\{\}", open(f"{P}/paper/tables/{f}.tex", encoding="utf-8").read()))
src_lines = sum((open(f"{P}/paper/tables/{n}.tex", encoding="utf-8").read().splitlines() for n in ("numbers", "numbers_model_mde", "numbers_rigor_mde")), [])
lines = [l for l in src_lines if l.startswith("%") or (re.match(r"\\newcommand\{\\(\w+)\}", l) and re.match(r"\\newcommand\{\\(\w+)\}", l).group(1) in used)]
open("/tmp/mde_audit/numbers_mde_used.tex", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(f"merged {len(merged)} chars, {len(frags)} table fragments, {len(lines) - 1} macros kept -> {out}")
