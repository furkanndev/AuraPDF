"""Açılışı yavaşlatan işlerin geri gelmesini engelleyen koruma testleri.

Süre ölçmez (makineye göre değişir); açılışta yapılmaması gereken işleri denetler.
"""

import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from PyQt6.QtWidgets import QApplication

from src.ui import ui_style


def _run_python(code: str) -> str:
    """Kodu temiz bir Python sürecinde çalıştırıp son çıktı satırını döner."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return out.stdout.strip().splitlines()[-1]


class StartupImportTests(unittest.TestCase):
    def test_main_does_not_load_heavy_optional_packages(self):
        code = ("import sys, main; "
                "print([m for m in ('pymupdf4llm', 'onnxruntime', 'numpy', 'tabulate') if sys.modules.get(m)])")
        self.assertEqual(_run_python(code), "[]")


# Ayrı süreçte çalışır: stil biçimlendirici QWidget.setStyleSheet'i kalıcı değiştirir ve diğer testleri etkiler.
_SKIP_SCRIPT = """
from PyQt6.QtWidgets import QApplication, QLabel
from src.ui import ui_style
app = QApplication([])
ui_style.install_stylesheet_shaper()
real, calls, counts = ui_style._raw_setter, [], []
def counting(widget, css):
    calls.append(css)
    real(widget, css)
ui_style._raw_setter = counting
label = QLabel()
with ui_style.startup_styling():
    for css in ("color: red;", "color: red;", "color: blue;"):
        label.setStyleSheet(css)
        counts.append(len(calls))
label.setStyleSheet("color: blue;")
counts.append(len(calls))
print(counts)
"""


class StartupStylingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.saved = (ui_style._active_colors, ui_style._active_style)

    def tearDown(self):
        ui_style._active_colors, ui_style._active_style = self.saved
        ui_style._shape_cache.clear()

    def test_repeated_style_is_skipped_only_during_startup(self):
        # Kurulumda ikinci "red" atlanır; kurulum dışında aynı stil de uygulanır (dinamik özellikler böyle yenilenir)
        self.assertEqual(_run_python(_SKIP_SCRIPT), "[1, 1, 2, 3]")

    def test_cached_styles_follow_theme_colors(self):
        css = "QLabel { color: #ffffff; }"
        ui_style._active_style = "grafit"
        ui_style._active_colors = {}
        ui_style._shape_cache.clear()
        base = {"text_muted": "#445566", "accent": "#aa5500", "accent_hover": "#cc7700", "bg": "#202020",
                "surface": "#2a2a2a", "border": "#333333"}
        ui_style.prime_startup_colors({**base, "text": "#111213"})
        self.assertIn("#111213", ui_style.shape_stylesheet(css))
        # İkinci pencere etkin temayı değiştirmez
        ui_style.prime_startup_colors({**base, "text": "#313233"})
        self.assertIn("#111213", ui_style.shape_stylesheet(css))
        # Tema değişince önbellekteki eski renk kullanılmaz
        original = ui_style.get_interface_style
        ui_style.get_interface_style = lambda: "grafit"
        try:
            ui_style.apply_interface_style({**base, "text": "#212223"})
        finally:
            ui_style.get_interface_style = original
        self.assertIn("#212223", ui_style.shape_stylesheet(css))


if __name__ == "__main__":
    unittest.main()
