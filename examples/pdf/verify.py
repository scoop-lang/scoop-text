"""Read a two-page result with the independent PDFium Python binding."""

import sys
import unicodedata

import pypdfium2 as pdf


def verify(path):
    lines = [
        ["First office 是", "Legacy office 是"],
        ["Second e\u0301", "Legacy e\u0301"],
    ]
    with pdf.PdfDocument(path) as doc:
        if len(doc) != 2:
            raise ValueError(f"expected 2 pages, got {len(doc)}")
        for i, expected in enumerate(lines):
            page = doc[i]
            try:
                size = page.get_size()
                if size != (300.0 + i * 50.0, 180.0):
                    raise ValueError(f"unexpected page dimensions {size}")
                text = page.get_textpage()
                try:
                    raw = text.get_text_range(0, text.count_chars())
                finally:
                    text.close()
                print(i + 1, size, ascii(raw))
                actual = unicodedata.normalize("NFC", raw).splitlines()
                wanted = [unicodedata.normalize("NFC", line) for line in expected]
                if actual != wanted:
                    raise ValueError(f"page {i + 1} text mismatch {actual!r}")
            finally:
                page.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify.py comparison.pdf")
    verify(sys.argv[1])
