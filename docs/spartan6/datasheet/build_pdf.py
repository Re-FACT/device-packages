#!/usr/bin/env python3
"""Turn the datasheet in s6_xc6slx9/docs from markdown into PDF with
Python-Markdown and headless Chrome.

Usage: CHROME=<chrome or chrome-headless-shell> build_pdf.py
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parents[3] / "s6_xc6slx9/docs"
NAME = "s6_xc6slx9-datasheet"

STYLE = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm;
  @bottom-left { content: "s6_xc6slx9 datasheet, version 0.1.0"; font: 8pt Helvetica, Arial, sans-serif; color: #666; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 8pt Helvetica, Arial, sans-serif; color: #666; } }
body { font: 9.5pt/1.42 Helvetica, Arial, sans-serif; color: #111; margin: 0; }
h1 { font-size: 21pt; margin: 0 0 6pt; border-bottom: 2.5pt solid #1f5fa8; padding-bottom: 5pt; }
h2 { font-size: 13.5pt; margin: 16pt 0 6pt; color: #1f5fa8; border-bottom: 0.6pt solid #bbb; break-after: avoid; }
h3 { font-size: 11pt; margin: 11pt 0 4pt; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 9pt; font-size: 8.6pt; }
th, td { border: 0.5pt solid #bbb; padding: 2.5pt 5pt; text-align: left; vertical-align: top; }
th { background: #eef3f8; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
code { font: 8.6pt "DejaVu Sans Mono", Menlo, monospace; background: #f3f4f6; padding: 0 2px; }
pre { background: #f3f4f6; padding: 6pt 8pt; break-inside: avoid; white-space: pre-wrap; }
pre code { background: none; padding: 0; font-size: 8.2pt; }
img { max-width: 100%; max-height: 200mm; display: block; margin: 6pt auto; break-inside: avoid; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3pt solid #c77700; background: #fff7e8; }
blockquote p { margin: 3pt 0; }
"""


def main():
    body = markdown.markdown((DOCS / f"{NAME}.md").read_text(), extensions=["tables", "fenced_code", "toc"])
    # a PDF travels without the repository: keep the text of links into it, drop the target
    body = re.sub(r'<a href="(?!https?:)[^"]*">(.*?)</a>', r"\1", body)
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>s6_xc6slx9 datasheet</title>'
            f'<base href="{DOCS.as_uri()}/"><style>{STYLE}</style></head><body>{body}</body></html>')
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "page.html"
        source.write_text(page)
        subprocess.run([os.environ.get("CHROME", "chromium"), "--headless", "--no-sandbox", "--disable-gpu",
                        "--no-pdf-header-footer", f"--print-to-pdf={DOCS / NAME}.pdf", source.as_uri()],
                       check=True)


if __name__ == "__main__":
    main()
