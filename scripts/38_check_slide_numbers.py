"""Checks that every numeric token on docs/slides/index.html (visible text and speaker notes) appears in the project sources:
docs/final_report.qmd, docs/scaling_notes.md, docs/spark_cluster_onepage.qmd, docs/eda_log.md, CLAUDE.md, outputs/tables/*.csv and the class-code lookup.
Prints the tokens that are NOT found, with the slide id, so each can be judged by hand. Spelled-out numbers in the notes are not checked."""
import re, glob, html, sys, collections
import pyarrow.dataset as ds
src = ""
for f in ["docs/final_report.qmd", "docs/scaling_notes.md", "docs/spark_cluster_onepage.qmd", "docs/eda_log.md", "CLAUDE.md"]:
    src += open(f).read() + "\n"
for f in glob.glob("outputs/tables/*.csv"):
    src += open(f, errors="ignore").read()[:3_000_000] + "\n"
src += ds.dataset("data/analysis/lookup_class_codes", format="parquet").to_table().to_pandas().to_csv()
page = open("docs/slides/index.html").read()
page = re.sub(r"<script.*?</script>", " ", page, flags=re.S); page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
slides = re.split(r'<section id="', page)[1:]
bad = collections.OrderedDict()
for s in slides:
    sid = s[:3]
    text = html.unescape(re.sub(r"<[^>]+>", " ", s))
    for m in re.finditer(r"\$?\d[\d,]*\.?\d*", text):
        t = m.group(0).lstrip("$").rstrip(".,")
        if not t: continue
        variants = {t, t.replace(",", ""), t.lstrip("0") or "0"}
        if not any(v and re.search(r"(?<!\d)(?<!\d[.,])" + re.escape(v) + r"(?!\d|\.\d|,\d{3}(?!\d))", src) for v in variants): bad.setdefault(sid, set()).add(m.group(0))
for sid, toks in bad.items(): print(sid, sorted(toks))
print("slides checked:", len(slides), "| slides with unmatched tokens:", len(bad))
