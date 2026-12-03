import tomllib
import unittest
from pathlib import Path

import adapters
from adapters.base import ADAPTERS, GENERATED_MARK
from adapters.codex import CODEX_SKILLS_DIR, CodexAdapter
from core.catalog import Item, load_catalog

FIX = Path(__file__).parent / "fixtures"


class CodexAdapterTest(unittest.TestCase):
    def setUp(self):
        self.cat = load_catalog(FIX / "catalog_min")
        self.adapter = CodexAdapter()

    def convert(self, kind, name):
        it = self.cat.items[(kind, name)]
        return self.adapter.convert(it, it.body)

    def golden(self, rel):
        return (FIX / "expected" / "codex" / rel).read_text(encoding="utf-8")

    def test_registry(self):
        self.assertIsInstance(ADAPTERS["codex"], CodexAdapter)

    def test_agent_is_valid_toml(self):
        (out,) = self.convert("agent", "pedagogue")
        self.assertEqual(out.path, ".codex/agents/epiflow-pedagogue.toml")
        self.assertFalse(out.managed_section)
        self.assertTrue(out.content.startswith("# %s\n" % GENERATED_MARK))
        data = tomllib.loads(out.content)
        self.assertEqual(data["name"], "epiflow-pedagogue")
        self.assertEqual(data["description"], "Teaching agent")
        self.assertEqual(data["model"], CodexAdapter.tier_models["rapide"])
        self.assertEqual(data["developer_instructions"], "You are a patient teacher.\n")
        self.assertEqual(out.content, self.golden("agents/epiflow-pedagogue.toml"))

    def test_agent_toml_roundtrips_tricky_body(self):
        body = 'Say """hi""" and use C:\\path\\n and \'\'\' too.\nLine "2"\ttab\n'
        it = Item("agent", "x", 'He said "d" \\', "débutant", "puissant", False, {}, body, Path("x.md"))
        (out,) = self.adapter.convert(it, body)
        data = tomllib.loads(out.content)
        self.assertEqual(data["developer_instructions"], body)
        self.assertEqual(data["description"], 'He said "d" \\')
        body2 = 'Say """hi""" and C:\\path\\n\nend'
        (out2,) = self.adapter.convert(it, body2)
        self.assertEqual(tomllib.loads(out2.content)["developer_instructions"], body2)
        self.assertIn("'''", out2.content)

    def test_skill_path_uses_constant(self):
        (out,) = self.convert("skill", "compagnon")
        self.assertEqual(out.path, "%s/epiflow-compagnon/SKILL.md" % CODEX_SKILLS_DIR)
        self.assertEqual(CODEX_SKILLS_DIR, ".agents/skills")
        self.assertEqual(out.content, self.golden("skills/epiflow-compagnon/SKILL.md"))
        after = out.content.split("\n---\n", 1)[1]
        self.assertTrue(after.startswith("<!-- %s -->\n" % GENERATED_MARK))

    def test_workflow_exported_as_skill(self):
        (out,) = self.convert("workflow", "pr-github")
        self.assertEqual(out.path, "%s/epiflow-pr-github/SKILL.md" % CODEX_SKILLS_DIR)

    def test_context_file_is_agents_md(self):
        self.assertEqual(CodexAdapter.context_file, "AGENTS.md")
        self.assertTrue(CodexAdapter.supports_subagents)

    def test_unsupported_field_warns(self):
        it = Item("agent", "x", "d", "débutant", None, False,
                  {"codex": {"bogus-field": 1, "model_reasoning_effort": "high"}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertTrue(any("bogus-field" in w for w in self.adapter.warnings))
        self.assertNotIn("bogus-field", out.content)
        self.assertEqual(tomllib.loads(out.content)["model_reasoning_effort"], "high")

    def test_skill_only_accepts_name_and_description(self):
        it = Item("skill", "x", "d", "débutant", None, False,
                  {"codex": {"model_reasoning_effort": "high"}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertNotIn("model_reasoning_effort", out.content)
        self.assertTrue(any("model_reasoning_effort" in w for w in self.adapter.warnings))

    def test_managed_field_override_warns(self):
        it = Item("agent", "x", "d", "débutant", None, False,
                  {"codex": {"name": "evil"}}, "body", Path("x.md"))
        (out,) = self.adapter.convert(it, "body")
        self.assertEqual(tomllib.loads(out.content)["name"], "epiflow-x")
        self.assertTrue(any("name" in w for w in self.adapter.warnings))


if __name__ == "__main__":
    unittest.main()
