import unittest
from pathlib import Path

from core.catalog import Item
from core.templating import UnknownVariableError, provider_overrides, render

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


if __name__ == "__main__":
    unittest.main()
