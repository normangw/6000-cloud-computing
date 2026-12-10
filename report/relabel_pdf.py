"""Post-render step: rename the 'Typst' link under Other Formats to 'PDF' (the file is index.pdf)."""
import pathlib
p = pathlib.Path(__file__).parent / "_manuscript" / "index.html"
if p.exists():
    s = p.read_text(encoding="utf-8")
    s = s.replace('file-pdf"></i>Typst', 'file-pdf"></i>PDF')
    p.write_text(s, encoding="utf-8")
