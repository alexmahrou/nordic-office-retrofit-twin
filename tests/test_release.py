"""Local-only CI checks; no accounts, models, networks or third-party data."""
import importlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "facade"), str(ROOT / "bridge")]
optimizer = importlib.import_module("optimize_building")
bridge = importlib.import_module("serve")


def option(area, winter, summer):
    return dict(area=area, winterFit=winter, summerFit=summer,
                summerCheck=summer * 0.8, winterCheck=winter * 1.1)


class Optimizer(unittest.TestCase):
    def setUp(self):
        self.windows = [
            dict(tag="A", options=[option(0, 0, 0), option(2, 1, 10), option(4, 3, 18)]),
            dict(tag="B", options=[option(0, 0, 0), option(2, 1, 11), option(4, 4, 21)]),
            dict(tag="C", options=[option(0, 0, 0), option(2, 0, 7), option(4, 3, 17)]),
        ]
        self.catalog = dict(windows=self.windows, total=dict(winterFit=12))

    def test_constraints_and_upper_bound(self):
        exact = max(sum(o["summerFit"] for o in choices)
                    for choices in itertools.product(*(w["options"] for w in self.windows))
                    if sum(o["area"] for o in choices) <= 4
                    and sum(o["winterFit"] for o in choices) <= 3)
        result = optimizer.solve(self.catalog, 4, 25, certify=True)
        metrics = result["metrics"]
        self.assertLessEqual(metrics["area"], 4)
        self.assertLessEqual(metrics["winterFit"], 3)
        self.assertEqual(metrics["summerFit"], exact)
        self.assertGreaterEqual(result["upper"], exact)

    def test_zero_budget(self):
        self.assertEqual(optimizer.solve(self.catalog, 0, 25)["rows"], [])

    def test_zero_winter_cost(self):
        m = optimizer.solve(self.catalog, 4, 0)["metrics"]
        self.assertEqual(m["winterFit"], 0)
        self.assertGreater(m["summerFit"], 0)


class BridgeIdentity(unittest.TestCase):
    def test_exact_guid_passes(self):
        guid = "1XZhZUj4L1L8iVitqfIGhG"
        evidence = bridge.corroborate({}, guid, {"IFC GUID": {"value": guid}})
        self.assertEqual(evidence["kind"], "native IFC GUID")

    def test_mismatched_guid_fails(self):
        with self.assertRaises(bridge.Conflict):
            bridge.corroborate({}, "1XZhZUj4L1L8iVitqfIGhG", {"IFC GUID": {"value": "mismatch"}})

    def test_uncorroborated_id_fails(self):
        with self.assertRaises(bridge.Conflict):
            bridge.corroborate({}, "1XZhZUj4L1L8iVitqfIGhG", {})

    def test_no_project_config_baked_in(self):
        code = (ROOT / "bridge" / "serve.py").read_text("utf-8")
        self.assertIsNone(re.search(r"urn:adsk\.workspace:prod\.project:[a-f0-9-]+", code))
        self.assertNotIn("Radius-Cooling-Twin", code)


class ReleaseContents(unittest.TestCase):
    def test_tracked_tree_excludes_artifacts(self):
        raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        files = [f for f in raw.decode().split("\0") if f]
        self.assertTrue(files)
        for name in files:
            p = ROOT / name
            with self.subTest(name=name):
                self.assertFalse(p.is_symlink())
                self.assertLess(p.stat().st_size, 128_000)
                self.assertIn(p.suffix, {"", ".py", ".ps1", ".json", ".html", ".js", ".css",
                                         ".svg", ".toml", ".md", ".txt", ".yml"})
                self.assertFalse({"__pycache__", ".venv", "node_modules"}.intersection(p.parts))
                self.assertNotRegex(name, r"(^|/)(\.env|.*[.]local|logs?)(/|$)")
                if p.suffix == ".json":
                    self.assertIn(name, {"web/package.json", "web/package-lock.json"})

    def test_npm_lock_records_integrity(self):
        manifest = json.loads((ROOT / "web" / "package.json").read_text("utf-8"))
        lock = json.loads((ROOT / "web" / "package-lock.json").read_text("utf-8"))
        item = lock["packages"]["node_modules/three"]
        self.assertEqual(item["version"], manifest["dependencies"]["three"])
        self.assertTrue(item["integrity"].startswith("sha512-"))
        self.assertTrue(item["resolved"].startswith("https://registry.npmjs.org/"))

    def test_browser_is_read_only_without_kit(self):
        src = (ROOT / "web" / "serve.py").read_text("utf-8")
        self.assertNotIn("import omni", src)
        self.assertNotIn("def do_POST", src)
