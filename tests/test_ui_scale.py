"""Testes do UiScaleManager (requer PySide6; offscreen)."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    HAS_QT = True
except Exception:  # noqa: BLE001
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PySide6 não instalado")
class UiScaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _manager(self):
        from ui_qt.ui_scale import UiScaleManager

        tmp = tempfile.mkdtemp()
        settings = QSettings(os.path.join(tmp, "test.ini"), QSettings.Format.IniFormat)
        return UiScaleManager(self.app, settings=settings)

    def test_zoom_clamps_and_resets(self):
        mgr = self._manager()
        mgr.set_zoom(500)
        self.assertEqual(mgr.zoom_percent, 200)
        mgr.set_zoom(10)
        self.assertEqual(mgr.zoom_percent, 80)
        mgr.reset_zoom()
        self.assertEqual(mgr.zoom_percent, 100)

    def test_font_clamps(self):
        mgr = self._manager()
        mgr.set_font(base_pt=99)
        self.assertEqual(mgr.base_font_pt, 20)
        mgr.set_font(base_pt=2)
        self.assertEqual(mgr.base_font_pt, 8)
        mgr.set_font(family="DejaVu Sans")
        self.assertEqual(mgr.font_family, "DejaVu Sans")

    def test_qss_scaling(self):
        from ui_qt.ui_scale import UiScaleManager

        qss = (
            "QPushButton { font-size: 11px; min-height: 22px; padding: 2px 8px; "
            "border-radius: 5px; }\n"
            "QLabel#LogView { max-height: 30px; }"
        )
        scaled = UiScaleManager._scale_qss_metrics(qss, 2.0)
        self.assertIn("font-size: 22px", scaled)
        self.assertIn("min-height: 44px", scaled)
        self.assertIn("padding: 4px 16px;", scaled)
        self.assertIn("border-radius: 10px;", scaled)
        self.assertIn("max-height: 60px", scaled)
        self.assertEqual(UiScaleManager._scale_qss_metrics(qss, 1.0), qss)

    def test_apply_sets_scaled_app_font(self):
        from ui_qt import theme
        from ui_qt.ui_scale import UiScaleManager

        mgr = self._manager()
        mgr.set_base_stylesheet(theme.app_qss())
        mgr.set_zoom(150)
        self.assertEqual(self.app.font().pointSize(), 15)
        mgr.set_zoom(100)
        self.assertEqual(self.app.font().pointSize(), 10)


if __name__ == "__main__":
    unittest.main()
