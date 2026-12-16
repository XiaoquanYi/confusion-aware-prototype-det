"""用 Word COM 把英文投稿稿导出为 PDF（ExportAsFixedFormat，wdExportFormatPDF=17）。

用法: python tools/export_pdf.py <manuscript.docx>  （PDF 同名输出在同目录）
"""
import os
import sys

import win32com.client as win32

if len(sys.argv) < 2:
    sys.exit("usage: python tools/export_pdf.py <manuscript.docx>")
DOCX = sys.argv[1]
PDF = os.path.splitext(DOCX)[0] + ".pdf"

app = win32.DispatchEx("Word.Application")
app.Visible = False
app.DisplayAlerts = 0
doc = None
try:
    doc = app.Documents.Open(DOCX, ReadOnly=False, AddToRecentFiles=False)
    doc.Fields.Update()
    doc.ExportAsFixedFormat(PDF, 17)
    print("exported", PDF, os.path.getsize(PDF))
finally:
    if doc is not None:
        try:
            doc.Close(SaveChanges=0)
        except Exception as e:  # noqa: BLE001
            print("close warn:", e)
    try:
        app.Quit()
    except Exception as e:  # noqa: BLE001
        print("quit warn:", e)
