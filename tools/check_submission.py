"""投稿合规自检：OMML 公式数、摘要词数、Highlights 条数与字符数。

用法: python tools/check_submission.py <manuscript.docx>
"""
import re
import sys
import zipfile

from docx import Document

if len(sys.argv) < 2:
    sys.exit("usage: python tools/check_submission.py <manuscript.docx>")
DOCX = sys.argv[1]

with zipfile.ZipFile(DOCX) as z:
    xml = z.read("word/document.xml").decode("utf-8")
print("OMML oMath objects :", xml.count("<m:oMath "))
print("OMML oMath total   :", len(re.findall(r"<m:oMath[ >]", xml)))

doc = Document(DOCX)
paras = [p.text for p in doc.paragraphs]
abs_i = paras.index("Abstract")
abstract = paras[abs_i + 1]
print("Abstract words     :", len(abstract.split()))

hl_i = paras.index("Highlights")
n = 0
for p in doc.paragraphs[hl_i + 1:]:
    if p.style.name == "List Bullet":
        n += 1
        print(f"  highlight {n}: {len(p.text):3d} chars | {p.text}")
    elif p.text.strip():
        break
print("Highlights count   :", n)
print("body words         :", sum(len(t.split()) for t in paras))
