"""Testes dos widgets Cyber HUD (requer PySide6; offscreen)."""
from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    HAS_QT = True
except Exception:  # noqa: BLE001 - ambiente sem Qt apenas pula a suite
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PySide6 não instalado")
class CyberWidgetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_gauge_clamps_and_updates(self):
        from ui_qt.cyber_widgets import CircularHudGauge

        gauge = CircularHudGauge("SUPER CAPACITY", "4/6 GB", "68%", 68, "#00F0FF")
        self.assertEqual(gauge.percent, 68)
        gauge.set_value(150, "24/24", "100%")
        self.assertEqual(gauge.percent, 100)
        self.assertEqual(gauge.center_text, "24/24")
        gauge.resize(240, 82)
        gauge.grab()  # paintEvent não deve explodir

    def test_matrix_set_data_computes_free_space(self):
        from ui_qt.cyber_widgets import SuperMatrixVisualizer, partition_color

        viz = SuperMatrixVisualizer()
        viz.set_data([("system", 100), ("vendor_a", 100), ("product", 0)], total_bytes=1000)
        labels = [b[0] for b in viz.bar_canvas.blocks]
        self.assertEqual(labels, ["SYSTEM", "VENDOR_A", "FREE SPACE"])
        self.assertEqual(viz.bar_canvas.blocks[-1][1], 800)
        self.assertEqual(partition_color("system_b"), "#00F0FF")
        self.assertEqual(partition_color("product"), "#A855F7")
        viz.resize(800, 90)
        viz.grab()

    def test_matrix_empty_state(self):
        from ui_qt.cyber_widgets import SuperMatrixVisualizer

        viz = SuperMatrixVisualizer()
        viz.clear_data()
        self.assertEqual(viz.bar_canvas.blocks, [])
        viz.resize(800, 90)
        viz.grab()  # placeholder "SEM DADOS" não deve explodir

    def test_cyber_qss_is_fully_substituted(self):
        from ui_qt import theme

        qss = theme.cyber_qss()
        self.assertIn("#00F0FF", qss)
        self.assertIn("#A855F7", qss)
        self.assertIn("QFrame#Card", qss)
        self.assertNotIn("$primary", qss)
        self.assertNotIn("$surface", qss)


if __name__ == "__main__":
    unittest.main()
