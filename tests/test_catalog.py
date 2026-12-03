import shutil
import tempfile
import unittest
from pathlib import Path

from core.catalog import CatalogError, load_catalog, select_items

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "catalog_min"


def names(items):
    return sorted(i.name for i in items)


class CatalogTests(unittest.TestCase):
    def copy_fix(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        dest = d / "cat"
        shutil.copytree(FIX, dest)
        return dest

    def test_load_min_catalog(self):
        cat = load_catalog(FIX)
        self.assertEqual(len(cat.items), 3)
        kinds = sorted(k for k, _ in cat.items)
        self.assertEqual(kinds, ["agent", "skill", "workflow"])
        skill = cat.items[("skill", "compagnon")]
        self.assertNotIn("---", skill.body)
        self.assertNotIn("name:", skill.body)
        self.assertIn("Help the student", skill.body)
        agent = cat.items[("agent", "pedagogue")]
        self.assertEqual(agent.tier, "rapide")
        self.assertFalse(agent.expand_tiers)
        self.assertEqual(agent.overrides, {"claude": "sonnet"})

    def test_rejects_missing_description(self):
        d = self.copy_fix()
        p = d / "workflows" / "pr-github.md"
        p.write_text("---\nname: pr-github\nlevel: intermédiaire\n---\nx\n", encoding="utf-8")
        with self.assertRaises(CatalogError) as cm:
            load_catalog(d)
        self.assertIn("pr-github.md", str(cm.exception))

    def test_rejects_name_mismatch(self):
        d = self.copy_fix()
        p = d / "agents" / "pedagogue.md"
        p.write_text(p.read_text(encoding="utf-8").replace("name: pedagogue", "name: autre"), encoding="utf-8")
        with self.assertRaises(CatalogError):
            load_catalog(d)

    def test_rejects_tier_and_expand(self):
        d = self.copy_fix()
        p = d / "agents" / "pedagogue.md"
        p.write_text(p.read_text(encoding="utf-8").replace("tier: rapide", "tier: rapide\nexpand_tiers: true"), encoding="utf-8")
        with self.assertRaises(CatalogError):
            load_catalog(d)

    def test_rejects_bad_tier(self):
        d = self.copy_fix()
        p = d / "agents" / "pedagogue.md"
        p.write_text(p.read_text(encoding="utf-8").replace("tier: rapide", "tier: gpt"), encoding="utf-8")
        with self.assertRaises(CatalogError):
            load_catalog(d)

    def test_rejects_level_mismatch(self):
        d = self.copy_fix()
        p = d / "workflows" / "pr-github.md"
        p.write_text(p.read_text(encoding="utf-8").replace("level: intermédiaire", "level: avancé"), encoding="utf-8")
        with self.assertRaises(CatalogError) as cm:
            load_catalog(d)
        self.assertIn("pr-github", str(cm.exception))

    def test_rejects_unknown_item_in_levels(self):
        d = self.copy_fix()
        p = d / "levels.yml"
        p.write_text(p.read_text(encoding="utf-8").replace("    - pr-github\n", "    - fantome\n", 1), encoding="utf-8")
        with self.assertRaises(CatalogError) as cm:
            load_catalog(d)
        self.assertIn("fantome", str(cm.exception))

    def test_select_defaults_for_level(self):
        cat = load_catalog(FIX)
        self.assertEqual(names(select_items(cat, "débutant", [], [])), ["compagnon", "pedagogue"])
        self.assertEqual(names(select_items(cat, "avancé", [], [])), ["compagnon", "pedagogue", "pr-github"])

    def test_include_adds_and_exclude_removes(self):
        cat = load_catalog(FIX)
        got = select_items(cat, "débutant", ["pr-github"], ["compagnon"])
        self.assertEqual(names(got), ["pedagogue", "pr-github"])

    def test_unknown_include_lists_valid_names(self):
        cat = load_catalog(FIX)
        with self.assertRaises(CatalogError) as cm:
            select_items(cat, "débutant", ["nope"], [])
        msg = str(cm.exception)
        self.assertIn("nope", msg)
        self.assertIn("compagnon", msg)
        with self.assertRaises(CatalogError):
            select_items(cat, "débutant", [], ["nope"])

    def test_level_defaults(self):
        cat = load_catalog(FIX)
        d = lambda l: (cat.levels[l]["defaults"]["guidage"], cat.levels[l]["defaults"]["autonomie"])
        self.assertEqual(d("débutant"), ("explique", "suggère"))
        self.assertEqual(d("intermédiaire"), ("guide", "valide"))
        self.assertEqual(d("avancé"), ("fait", "valide"))

    def test_real_catalog_loads(self):
        cat = load_catalog(ROOT / "catalog")
        self.assertIn("suggère", cat.settings["autonomie"])
        self.assertIn("explique", cat.settings["guidage"])
        self.assertIn("jira", cat.settings["ticket_instructions"])
        self.assertIn("ticket_fallback", cat.settings)
        for lvl in ("débutant", "intermédiaire", "avancé"):
            self.assertIn("defaults", cat.levels[lvl])


if __name__ == "__main__":
    unittest.main()
