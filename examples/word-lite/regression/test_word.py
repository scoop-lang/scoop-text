"""Check the paths sent to Word without requiring macOS or Office."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import word


class WordAccess(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.temp = root / "tmp"
        self.temp.mkdir()
        self.other = self.temp / "unrelated.pdf"
        self.other.write_bytes(b"keep")
        self.output = root / "report"
        self.source = root / "test file.docx"
        self.source.write_bytes(b"original")
        self.generated = root / "converted"
        self.generated.mkdir()
        (self.generated / self.source.name).write_bytes(b"export")
        self.enterContext(patch.object(Path, "home", return_value=root))
        self.enterContext(
            patch.object(word, "fixtures", return_value={self.source.name: self.source})
        )

    def test_one_authorized_parent_for_original_and_export(self):
        calls = []

        def run(args, **options):
            _, _, doc, pdf, name = args
            self.assertEqual(self.temp, doc.parent)
            self.assertEqual(self.temp, pdf.parent)
            self.assertEqual(name, doc.name)
            self.assertEqual(doc.with_suffix(".pdf"), pdf)
            self.assertFalse(pdf.exists())
            calls.append(doc)
            pdf.write_bytes(doc.read_bytes())
            return "16.118"

        with patch.object(word.subprocess, "check_output", side_effect=run):
            word.refresh(self.output)
            word.refresh(self.output, self.generated)
        self.assertEqual(len(set(calls)), 2)
        for name, data in (
            ("test file.pdf", b"original"),
            ("export-test file.pdf", b"export"),
        ):
            self.assertEqual((self.output / name).read_bytes(), data)
        self.assertEqual(list(self.temp.iterdir()), [self.other])
        self.assertEqual(self.other.read_bytes(), b"keep")

    def test_interrupted_export_cleans_partial_copy(self):
        def interrupt(args, **options):
            args[3].write_bytes(b"partial")
            raise subprocess.TimeoutExpired("osascript", 1)

        with patch.object(word.subprocess, "check_output", side_effect=interrupt):
            with self.assertRaises(subprocess.TimeoutExpired):
                word.refresh(self.output)
        self.assertEqual(list(self.temp.iterdir()), [self.other])
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(self.source.read_bytes(), b"original")
