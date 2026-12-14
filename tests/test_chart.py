"""Unit tests for lib/chart.py: an eval report's bars as a page `html_render` can show."""

import importlib.util
import os
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
spec = importlib.util.spec_from_file_location("chart", os.path.join(ROOT, "lib/chart.py"))
chart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chart)


class Bars(unittest.TestCase):
    def page(self):
        return chart.bars("Recall <medium>", [("opus (medium)", [("caught", 3, 4)]),
                                              ("sol (medium)", [("caught", 0, 0)])])

    def test_a_full_document_with_each_bar_sized_by_its_share(self):
        page = self.page()
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn("width:75%", page)
        self.assertIn("3/4", page)

    def test_the_height_grows_with_each_group_and_bar(self):
        one = chart.height([("a", [("x", 1, 2)])])
        self.assertGreater(chart.height([("a", [("x", 1, 2), ("y", 1, 2)])]), one)
        self.assertGreater(chart.height([("a", [("x", 1, 2)]), ("b", [("x", 1, 2)])]), one)

    def test_a_bar_with_nothing_measured_says_so(self):
        self.assertIn("none measured", self.page())

    def test_labels_are_escaped_and_colours_come_from_the_theme(self):
        page = self.page()
        self.assertIn("Recall &lt;medium&gt;", page)
        self.assertIn("var(--chart-1)", page)
        self.assertNotIn("background:#", page)


if __name__ == "__main__":
    unittest.main()
