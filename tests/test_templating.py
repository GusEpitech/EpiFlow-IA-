import unittest
from pathlib import Path

from core.catalog import Item
from core.templating import BlockError, SettingsError, UnknownVariableError, provider_overrides, render

CATALOG_SETTINGS = {
    "guidage": {"explique": "EXPLAIN TEXT", "fait": "DO TEXT"},
    "autonomie": {"valide": "VALIDATE TEXT"},
    "ticket_fallback": "Ask the user to paste the ticket text, since no ticket tool is available.",
    "ticket_instructions": {"jira": "Use Jira.", "aucune": "Ask the user to paste the ticket text, since no ticket tool is available."},
}
CONFIG = {"niveau": "débutant", "guidage": "explique", "autonomie": "valide", "ticket_source": "jira"}


def item(body, overrides=None):
    return Item("skill", "x", "d", "débutant", None, False, overrides or {}, body, Path("x"))


class TemplatingTest(unittest.TestCase):
    def r(self, body, provider="claude", config=CONFIG, **kw):
        return render(item(body), provider, config, CATALOG_SETTINGS, **kw)

    def test_substitutes_guidage_text(self):
        out = self.r("A {{guidage_text}} / {{autonomie_text}} / {{guidage}} {{niveau}} {{ticket_source}}")
        self.assertEqual(out, "A EXPLAIN TEXT / VALIDATE TEXT / explique débutant jira")

    def test_unknown_variable_raises(self):
        with self.assertRaises(UnknownVariableError):
            self.r("hello {{nope}}")

    def test_unknown_variable_in_code_fence_raises(self):
        with self.assertRaises(UnknownVariableError):
            self.r("```\n{{nope}}\n```")

    def test_keeps_only_matching_provider_block(self):
        body = "a\n<!-- epiflow:claude -->CL<!-- /epiflow:claude -->\n<!-- epiflow:codex -->CX<!-- /epiflow:codex -->\nb"
        self.assertEqual(self.r(body, "claude"), "a\nCL\n\nb")
        self.assertEqual(self.r(body, "codex"), "a\n\nCX\nb")
        self.assertEqual(self.r(body, "gemini"), "a\n\n\nb")

    def test_removed_block_may_contain_unknown_variable(self):
        self.assertEqual(self.r("<!-- epiflow:codex -->{{zzz}}<!-- /epiflow:codex -->ok"), "ok")

    def test_empty_ticket_source_renders_paste_instruction(self):
        cfg = dict(CONFIG, ticket_source="aucune")
        self.assertIn(CATALOG_SETTINGS["ticket_fallback"], self.r("{{ticket_instructions}}", config=cfg))
        self.assertEqual(self.r("{{ticket_instructions}}"), "Use Jira.")

    def test_literal_braces_in_code_fences_untouched(self):
        self.assertEqual(self.r("```\n\\{{raw}}\n```"), "```\n{{raw}}\n```")
        self.assertEqual(self.r("\\{{raw}}"), "{{raw}}")

    def test_subagent_blocks(self):
        body = "<!-- epiflow:sequential -->SEQ<!-- /epiflow:sequential --><!-- epiflow:subagents -->SUB<!-- /epiflow:subagents -->"
        self.assertEqual(self.r(body), "SUB")
        self.assertEqual(self.r(body, supports_subagents=False), "SEQ")

    def test_provider_overrides(self):
        it = item("b", {"claude": {"model": "m"}})
        self.assertEqual(provider_overrides(it, "claude"), {"model": "m"})
        self.assertEqual(provider_overrides(it, "codex"), {})

    def test_nested_blocks_of_different_names(self):
        body = "<!-- epiflow:claude -->A<!-- epiflow:subagents -->B<!-- /epiflow:subagents -->C<!-- /epiflow:claude -->"
        self.assertEqual(self.r(body), "ABC")
        self.assertEqual(self.r(body, supports_subagents=False), "AC")
        self.assertEqual(self.r(body, "codex"), "")

    def test_same_name_nesting_raises(self):
        body = "<!-- epiflow:claude -->A<!-- epiflow:claude -->B<!-- /epiflow:claude -->C<!-- /epiflow:claude -->"
        with self.assertRaises(BlockError):
            self.r(body)

    def test_unclosed_block_raises(self):
        with self.assertRaises(BlockError) as cm:
            self.r("x <!-- epiflow:claude --> y")
        self.assertIn("epiflow:claude", str(cm.exception))

    def test_missing_guidage_raises(self):
        cfg = {k: v for k, v in CONFIG.items() if k != "guidage"}
        with self.assertRaises(SettingsError) as cm:
            self.r("{{guidage_text}}", config=cfg)
        self.assertIn("guidage", str(cm.exception))

    def test_invalid_guidage_lists_valid_values(self):
        with self.assertRaises(SettingsError) as cm:
            self.r("x", config=dict(CONFIG, guidage="zzz"))
        self.assertIn("zzz", str(cm.exception))
        self.assertIn("explique", str(cm.exception))
        self.assertIn("fait", str(cm.exception))

    def test_ticket_source_without_instruction_raises(self):
        with self.assertRaises(SettingsError):
            self.r("x", config=dict(CONFIG, ticket_source="linear"))

    def test_aucune_still_falls_back(self):
        out = self.r("{{ticket_instructions}}", config=dict(CONFIG, ticket_source="aucune"))
        self.assertIn("paste the ticket", out)


class ImplementerAgentsTest(unittest.TestCase):
    def r(self, body, tiers):
        return render(item(body), "claude", CONFIG, CATALOG_SETTINGS, implementer_tiers=tiers)

    def test_lists_names_ascending_by_power_with_hints(self):
        out = self.r("{{implementer_agents}}", ["puissant", "équilibré", "rapide"])
        lines = out.splitlines()
        self.assertEqual(len(lines), 3)
        for line, slug in zip(lines, ("rapide", "equilibre", "puissant")):
            self.assertTrue(line.startswith("- `epiflow-implementeur-%s`: " % slug), line)
        self.assertIn("small", lines[0])
        self.assertIn("multi-file", lines[1])
        self.assertIn("risky", lines[2])

    def test_partial_installed_list_names_only_those_agents(self):
        out = self.r("{{implementer_agents}}", ["puissant", "équilibré"])
        self.assertNotIn("implementeur-rapide", out)
        self.assertIn("epiflow-implementeur-equilibre", out)
        self.assertIn("epiflow-implementeur-puissant", out)
        self.assertLess(out.index("equilibre"), out.index("puissant"))

    def test_empty_list_says_none_installed(self):
        out = self.r("{{implementer_agents}}", [])
        self.assertNotIn("epiflow-implementeur", out)
        self.assertIn("none", out)

    def test_absent_value_raises_when_variable_used(self):
        with self.assertRaises(SettingsError) as cm:
            self.r("{{implementer_agents}}", None)
        self.assertIn("implementer_agents", str(cm.exception))

    def test_absent_value_ok_when_variable_unused(self):
        self.assertEqual(self.r("plain", None), "plain")
        self.assertEqual(render(item("plain"), "claude", CONFIG, CATALOG_SETTINGS), "plain")

    def test_unknown_tier_raises(self):
        with self.assertRaises(SettingsError) as cm:
            self.r("{{implementer_agents}}", ["ultra"])
        self.assertIn("ultra", str(cm.exception))
        self.assertIn("puissant", str(cm.exception))


class InstalledAgentBlocksTest(unittest.TestCase):
    BODY = ("a<!-- epiflow:if-lecteur -->L<!-- /epiflow:if-lecteur -->"
            "<!-- epiflow:ifnot-lecteur -->S<!-- /epiflow:ifnot-lecteur -->b")

    def r(self, body, agents, **kw):
        return render(item(body), "claude", CONFIG, CATALOG_SETTINGS, installed_agents=agents, **kw)

    def test_if_block_kept_when_agent_installed(self):
        self.assertEqual(self.r(self.BODY, {"lecteur", "autre"}), "aLb")

    def test_ifnot_block_kept_when_agent_missing(self):
        self.assertEqual(self.r(self.BODY, {"autre"}), "aSb")
        self.assertEqual(self.r(self.BODY, set()), "aSb")

    def test_absent_value_raises_when_block_used(self):
        with self.assertRaises(SettingsError) as cm:
            self.r(self.BODY, None)
        self.assertIn("if-lecteur", str(cm.exception))

    def test_absent_value_ok_without_blocks(self):
        self.assertEqual(self.r("plain", None), "plain")

    def test_nested_in_subagents_block(self):
        body = ("<!-- epiflow:subagents -->X<!-- epiflow:if-lecteur -->L<!-- /epiflow:if-lecteur -->"
                "<!-- /epiflow:subagents -->")
        self.assertEqual(self.r(body, {"lecteur"}), "XL")
        self.assertEqual(self.r(body, {"lecteur"}, supports_subagents=False), "")


if __name__ == "__main__":
    unittest.main()
