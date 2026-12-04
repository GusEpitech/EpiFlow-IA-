import unittest
from pathlib import Path

import adapters
from adapters.base import ADAPTERS, GENERATED_MARK
from adapters.claude import ClaudeAdapter
from core.catalog import Item, load_catalog
from core.templating import render

FIX = Path(__file__).parent / "fixtures"
CONFIG = {"niveau": "débutant", "guidage": "explique", "autonomie": "valide", "ticket_source": "aucune"}


class ClaudeAdapterTest(unittest.TestCase):
    def setUp(self):
        self.cat = load_catalog(FIX / "catalog_min")
        self.adapter = ClaudeAdapter()

    def convert(self, kind, name):
        it = self.cat.items[(kind, name)]
        body = it.body  # pas de variable dans les fixtures
        return self.adapter.convert(it, body)

    def golden(self, rel):
        return (FIX / "expected" / "claude" / rel).read_text(encoding="utf-8")

    def test_registry(self):
        self.assertIsInstance(ADAPTERS["claude"], ClaudeAdapter)

    def test_skill_path_and_prefix(self):
        (out,) = self.convert("skill", "compagnon")
        self.assertEqual(out.path, ".claude/skills/epiflow-compagnon/SKILL.md")
        self.assertFalse(out.managed_section)
        self.assertEqual(out.content, self.golden("skills/epiflow-compagnon/SKILL.md"))

    def test_agent_has_model_from_tier(self):
        (out,) = self.convert("agent", "pedagogue")
        self.assertEqual(out.path, ".claude/agents/epiflow-pedagogue.md")
        self.assertIn("model: %s\n" % ClaudeAdapter.tier_models["rapide"], out.content)
        self.assertEqual(out.content, self.golden("agents/epiflow-pedagogue.md"))

    def test_generated_header_present(self):
        for kind, name in (("skill", "compagnon"), ("agent", "pedagogue"), ("workflow", "pr-github")):
            (out,) = self.convert(kind, name)
            self.assertTrue(out.content.startswith("---\n"))
            after = out.content.split("\n---\n", 1)[1]
            self.assertTrue(after.startswith("<!-- %s -->\n" % GENERATED_MARK))

    def test_unsupported_field_warns(self):
        it = Item("skill", "x", "d", "débutant", None, False, {"claude": {"bogus-field": 1, "model": "opus"}},
                  "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertTrue(any("bogus-field" in w for w in self.adapter.warnings))
        self.assertNotIn("bogus-field", out.content)
        self.assertIn("model: opus", out.content)

    def test_context_section_lists_installed_skills(self):
        section = self.adapter.context_section(list(self.cat.items.values()), CONFIG, self.cat.settings)
        self.assertIn("Explain.", section)
        self.assertIn("EVERY request", section)
        self.assertIn("Skills et agents EpiFlow installés", section)
        self.assertIn("epiflow-compagnon", section)
        self.assertIn("Companion skill for beginners", section)
        self.assertIn("epiflow-pedagogue", section)

    def test_workflow_exported_as_skill(self):
        (out,) = self.convert("workflow", "pr-github")
        self.assertEqual(out.path, ".claude/skills/epiflow-pr-github/SKILL.md")
        self.assertEqual(out.content, self.golden("skills/epiflow-pr-github/SKILL.md"))


if __name__ == "__main__":
    unittest.main()
