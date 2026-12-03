"""Tests de contenu sur le vrai catalogue (catalog/) : chargement, rendu pour
chaque fournisseur et chaque reglage, et regles de fond des prompts."""

import itertools
import re
import unittest
from pathlib import Path

import adapters  # noqa: F401  (enregistre les adaptateurs)
from adapters.base import ADAPTERS
from core.catalog import LEVELS, load_catalog, select_items
from core.templating import render

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"

GUIDAGES = ("explique", "guide", "fait")
AUTONOMIES = ("suggère", "valide", "autonome")
TICKETS = ("jira", "github", "trello", "aucune")
PROVIDERS = ("claude", "gemini", "codex")

LEARNING_SKILLS = {
    "compagnon": "débutant",
    "pedagogue": "débutant",
    "slides": "débutant",
    "journal": "débutant",
    "guide-implementation": "intermédiaire",
}


def names(items):
    return sorted(i.name for i in items)


class CatalogContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = load_catalog(CATALOG)

    def skill(self, name):
        return self.cat.items[("skill", name)]

    def skills(self):
        found = [it for (kind, _), it in sorted(self.cat.items.items()) if kind == "skill"]
        self.assertTrue(found, "aucun skill dans le catalogue")
        return found

    def test_real_catalog_loads(self):
        for name, level in LEARNING_SKILLS.items():
            self.assertIn(("skill", name), self.cat.items, name)
            it = self.skill(name)
            self.assertEqual(it.level, level, name)
            self.assertTrue(it.description.strip(), name)

    def test_all_items_render_for_all_providers_and_settings(self):
        self.assertTrue(self.cat.items)
        for provider in PROVIDERS:
            adapter = ADAPTERS[provider]
            for it in self.cat.items.values():
                for g, a, t in itertools.product(GUIDAGES, AUTONOMIES, TICKETS):
                    settings = {"guidage": g, "autonomie": a, "niveau": it.level, "ticket_source": t}
                    with self.subTest(provider=provider, item=it.name, guidage=g, autonomie=a, ticket=t):
                        body = render(it, provider, settings, self.cat.settings,
                                      supports_subagents=adapter.supports_subagents)
                        self.assertNotIn("{{", body)
                        self.assertNotIn("epiflow:", body)
                        self.assertIn(self.cat.settings["guidage"][g], body)
                        self.assertIn(self.cat.settings["autonomie"][a], body)
                        outputs = adapter.convert(it, body)
                        self.assertTrue(outputs)
                adapter.drain_warnings()

    def test_bodies_instruct_french_replies(self):
        for it in self.skills():
            with self.subTest(item=it.name):
                self.assertIn("French", it.body)

    def test_bodies_state_behavior_settings(self):
        for it in self.skills():
            with self.subTest(item=it.name):
                self.assertIn("{{guidage_text}}", it.body)
                self.assertIn("{{autonomie_text}}", it.body)

    def test_journal_forbids_transcripts(self):
        body = self.skill("journal").body.lower()
        self.assertIn("never", body)
        self.assertIn("transcript", body)
        self.assertIn("docs/journal.md", body)

    def test_slides_use_marp_in_docs_slides(self):
        body = self.skill("slides").body
        self.assertIn("marp: true", body)
        self.assertIn("docs/slides/", body)

    def test_compagnon_mentions_each_installed_skill(self):
        body = self.skill("compagnon").body
        for level in LEVELS:
            for name in self.cat.levels[level].get("items") or []:
                with self.subTest(level=level, item=name):
                    self.assertIn("epiflow-" + name, body)

    def test_beginner_set_matches_spec(self):
        got = names(select_items(self.cat, "débutant", [], []))
        self.assertEqual(got, ["compagnon", "journal", "pedagogue", "slides"])
        for name in ("guide-implementation", "pr-github", "workflow-orchestration"):
            self.assertNotIn(name, got)

    def test_higher_levels_include_learning_skills(self):
        for level in ("intermédiaire", "avancé"):
            got = names(select_items(self.cat, level, [], []))
            for name in LEARNING_SKILLS:
                with self.subTest(level=level, item=name):
                    self.assertIn(name, got)

    def test_catalog_never_names_models(self):
        pattern = re.compile(r"\b(haiku|sonnet|opus|gpt-?\d|gemini-\d|o\d-mini)\b", re.I)
        for it in self.skills():
            text = it.source.read_text(encoding="utf-8")
            with self.subTest(item=it.name):
                self.assertIsNone(pattern.search(text))


if __name__ == "__main__":
    unittest.main()
