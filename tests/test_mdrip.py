"""Automated unit and integration tests for MDrip."""

import os
import tempfile
import unittest

from markitdown import MarkItDown
import app


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_FILES_DIR = os.path.join(ROOT_DIR, "test_files")


class TestMDripHelpers(unittest.TestCase):
    def test_collect_input_files_recursive_and_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, "docs")
            git_dir = os.path.join(tmp, ".git")
            os.makedirs(sub)
            os.makedirs(git_dir)

            f1 = os.path.join(tmp, "a.txt")
            f2 = os.path.join(sub, "b.csv")
            skip_conv = os.path.join(sub, "b_converted.md")
            skip_git = os.path.join(git_dir, "config")
            for p in (f1, f2, skip_conv, skip_git):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("data")

            collected = app.collect_input_files([tmp, f1])
            paths = [p for p, _ in collected]
            self.assertEqual(len(paths), 2)
            self.assertIn(os.path.normpath(f1), paths)
            self.assertIn(os.path.normpath(f2), paths)

    def test_unique_md_path_mirroring_and_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in", "sub", "report.docx")
            out_root = os.path.join(tmp, "out")
            base_in = os.path.join(tmp, "in")

            p1 = app.unique_md_path(src, output_root=out_root, base_input_dir=base_in)
            self.assertEqual(p1, os.path.join(out_root, "sub", "report.md"))

            with open(p1, "w", encoding="utf-8") as f:
                f.write("first")
            p2 = app.unique_md_path(src, output_root=out_root, base_input_dir=base_in)
            self.assertEqual(p2, os.path.join(out_root, "sub", "report_converted.md"))

    def test_fast_convert_csv_and_latin1_fallback(self):
        csv_md = app.try_fast_convert(os.path.join(TEST_FILES_DIR, "sample.csv"))
        self.assertIsNotNone(csv_md)
        self.assertIn("| ", csv_md)

        with tempfile.TemporaryDirectory() as tmp:
            latin_txt = os.path.join(tmp, "latin.txt")
            with open(latin_txt, "wb") as f:
                f.write(b"caf\xe9")
            res = app.try_fast_convert(latin_txt)
            self.assertEqual(res, "café")

    def test_estimate_token_savings(self):
        raw_t, md_t = app.estimate_token_savings(
            os.path.join(TEST_FILES_DIR, "notes.pdf"),
            "word " * 100,
        )
        self.assertGreaterEqual(raw_t, md_t)
        self.assertGreater(md_t, 0)


class TestMarkItDownSamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = MarkItDown()

    def test_convert_sample_documents(self):
        for name in ("notes.pdf", "report.docx", "data.xlsx", "slides.pptx"):
            path = os.path.join(TEST_FILES_DIR, name)
            with self.subTest(file=name):
                result = self.engine.convert(path)
                self.assertTrue(result.text_content.strip())


if __name__ == "__main__":
    unittest.main()
