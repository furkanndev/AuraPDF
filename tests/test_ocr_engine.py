"""OCR motoru Türkçe harfleri tanımalı ve modeli kurulum paketine girmeli."""

import hashlib
import importlib.util
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pymupdf as fitz

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build_setup
from src.core import ocr_engine

HAS_ENGINE = importlib.util.find_spec("rapidocr_onnxruntime") is not None


def _read(engine, lines):
    doc = fitz.open()
    page = doc.new_page(width=420, height=30 + 34 * len(lines))
    font = fitz.Font("helv")
    writer = fitz.TextWriter(page.rect)
    for i, line in enumerate(lines):
        writer.append((30, 34 + i * 34), line, font=font, fontsize=14)
    writer.write_text(page)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
    result, _ = engine(image)
    return [item[1] for item in result or []]


@unittest.skipUnless(HAS_ENGINE, "OCR motoru kurulu değil")
class RecognitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ocr_engine.create_ocr_engine()

    def test_turkish_letters_are_recognized(self):
        lines = ["Şirket yetkilisi Çağrı Güneş", "ödeme yapılacaktır", "Yıllık izin kullanımı yazılı onaya bağlıdır",
                 "Alıcının sorumluluğu altındaki kısım"]
        wanted, read = "".join(lines), "".join(_read(self.engine, lines))
        for letter in "ŞşğÇçöü":
            self.assertEqual(read.count(letter), wanted.count(letter), f"{letter}: {read}")
        # Modelin en zayıf harfi: ağırlıksız hâlde hiçbiri okunmaz, ağırlıkla yaklaşık %90'ı okunur
        self.assertGreaterEqual(read.count("ı"), wanted.count("ı") * 0.8, read)

    def test_dotted_i_is_not_changed_in_other_languages(self):
        lines = ["This agreement is binding on either party", "Invisible ink is still visible in light",
                 "CIVIL AVIATION INITIAL INSPECTION"]
        self.assertEqual(_read(self.engine, lines), lines)

    def test_engine_still_works_without_the_bundled_model(self):
        with mock.patch.object(ocr_engine, "get_bundled_file_path", return_value=None):
            engine = ocr_engine.create_ocr_engine()
        self.assertEqual(_read(engine, ["Contract sample"]), ["Contract sample"])


class PackagingTests(unittest.TestCase):
    def test_model_is_the_published_file(self):
        digest = hashlib.sha256((ROOT / "assets" / ocr_engine.MODEL_FILE).read_bytes()).hexdigest()
        self.assertEqual(digest, "b20bd37c168a570f583afbc8cd7925603890efbcdc000a59e22c269d160b5f5a")

    def test_model_is_staged_for_the_installer(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(build_setup, "BUILD_DIR", folder):
            stage = build_setup.stage_runtime_assets()
            self.assertTrue(os.path.isfile(os.path.join(stage, ocr_engine.MODEL_FILE)))

    def test_all_ocr_users_share_the_turkish_engine(self):
        users = [p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")
                 if re.search(r"\bimport RapidOCR\b", p.read_text(encoding="utf-8"))]
        self.assertEqual(users, ["src/core/ocr_engine.py"])


if __name__ == "__main__":
    unittest.main()
