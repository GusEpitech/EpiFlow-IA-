import unittest
from pathlib import Path

import adapters
from adapters.base import ADAPTERS, GENERATED_MARK
from adapters.gemini import GeminiAdapter
from core.catalog import Item, load_catalog

FIX = Path(__file__).parent / "fixtures"
CONFIG = {"niveau": "débutant", "guidage": "explique", "autonomie": "valide", "ticket_source": "aucune"}


class GeminiAdapterTest(unittest.TestCase):
    def setUp(self):
        self.cat = load_catalog(FIX / "catalog_min")
        self.adapter = GeminiAdapter()

    def convert(self, kind, name):
        it = self.cat.items[(kind, name)]
        return self.adapter.convert(it, it.body)

    def golden(self, rel):
        return (FIX / "expected" / "gemini" / rel).read_text(encoding="utf-8")

    def test_registry(self):
        self.assertIsInstance(ADAPTERS["gemini"], GeminiAdapter)

    def test_skill_path_and_prefix(self):
        (out,) = self.convert("skill", "compagnon")
        self.assertEqual(out.path, ".agents/skills/epiflow-compagnon/SKILL.md")
        self.assertFalse(out.managed_section)
        self.assertEqual(out.content, self.golden("skills/epiflow-compagnon/SKILL.md"))

    def test_agent_model_from_tier(self):
        (out,) = self.convert("agent", "pedagogue")
        self.assertEqual(out.path, ".agents/agents/epiflow-pedagogue.md")
        self.assertIn("model: %s\n" % GeminiAdapter.tier_models["rapide"], out.content)
        self.assertEqual(out.content, self.golden("agents/epiflow-pedagogue.md"))

    def test_workflow_exported_as_skill(self):
        (out,) = self.convert("workflow", "pr-github")
        self.assertEqual(out.path, ".agents/skills/epiflow-pr-github/SKILL.md")
        self.assertEqual(out.content, self.golden("skills/epiflow-pr-github/SKILL.md"))

    def test_generated_header_present(self):
        for kind, name in (("skill", "compagnon"), ("agent", "pedagogue"), ("workflow", "pr-github")):
            (out,) = self.convert(kind, name)
            after = out.content.split("\n---\n", 1)[1]
            self.assertTrue(after.startswith("<!-- %s -->\n" % GENERATED_MARK))

    def test_context_file_is_agents_md(self):
        self.assertEqual(GeminiAdapter.context_file, "AGENTS.md")
        self.assertEqual(GeminiAdapter.output_roots, (".agents/skills", ".agents/agents"))
        self.assertIn("Antigravity", GeminiAdapter.display_name)
        self.assertEqual(GeminiAdapter.name, "gemini")
        self.assertTrue(GeminiAdapter.supports_subagents)

    def test_unsupported_field_warns(self):
        it = Item("agent", "x", "d", "débutant", None, False,
                  {"gemini": {"bogus-field": 1, "tools": ["read_file"], "temperature": 0.2}},
                  "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertTrue(any("bogus-field" in w for w in self.adapter.warnings))
        self.assertTrue(any("temperature" in w for w in self.adapter.warnings))
        self.assertNotIn("bogus-field", out.content)
        self.assertNotIn("temperature", out.content)
        self.assertIn("tools:", out.content)

    def test_model_override_outside_aliases_warns_and_is_ignored(self):
        it = Item("agent", "x", "d", "débutant", "puissant", False,
                  {"gemini": {"model": "gemini-9-ultra"}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertNotIn("gemini-9-ultra", out.content)
        self.assertIn("model: pro", out.content)
        self.assertTrue(any("gemini-9-ultra" in w for w in self.adapter.warnings))

    def test_model_override_with_valid_alias_is_kept(self):
        it = Item("agent", "x", "d", "débutant", "puissant", False,
                  {"gemini": {"model": "flash"}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertIn("model: flash", out.content)
        self.assertEqual(self.adapter.warnings, [])

    def test_skill_only_accepts_name_and_description(self):
        it = Item("skill", "x", "d", "débutant", None, False,
                  {"gemini": {"temperature": 0.2}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertNotIn("temperature", out.content)
        self.assertTrue(any("temperature" in w for w in self.adapter.warnings))

    def test_model_aliases_not_preview_ids(self):
        self.assertEqual(GeminiAdapter.tier_models,
                         {"rapide": "flash", "équilibré": "flash", "puissant": "pro"})

    def test_two_tiers_share_one_alias_without_merging(self):
        t = GeminiAdapter.tier_models
        self.assertEqual(t["rapide"], t["équilibré"])
        self.assertNotEqual(t["équilibré"], t["puissant"])
        self.assertFalse(hasattr(self.adapter, "effective_tiers"))

    def test_drain_warnings_returns_and_clears(self):
        self.adapter.warn("a")
        self.adapter.warn("b")
        self.assertEqual(self.adapter.drain_warnings(), ["a", "b"])
        self.assertEqual(self.adapter.warnings, [])
        self.assertEqual(self.adapter.drain_warnings(), [])


if __name__ == "__main__":
    unittest.main()
