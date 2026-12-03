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

ADVANCED_ITEMS = {
    ("skill", "pr-github"),
    ("workflow", "workflow-orchestration"),
    ("agent", "lecteur-ticket"),
    ("agent", "lecteur-code"),
    ("agent", "implementeur"),
}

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
        """Skills et workflows (exportes comme skills) : ils parlent a l'etudiant."""
        found = [it for (kind, _), it in sorted(self.cat.items.items()) if kind in ("skill", "workflow")]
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
                combos = itertools.product(GUIDAGES, AUTONOMIES, TICKETS, (True, False))
                for g, a, t, sub in combos:
                    settings = {"guidage": g, "autonomie": a, "niveau": it.level, "ticket_source": t}
                    with self.subTest(provider=provider, item=it.name, guidage=g, autonomie=a, ticket=t,
                                      subagents=sub):
                        body = render(it, provider, settings, self.cat.settings, supports_subagents=sub,
                                      implementer_tiers=adapter.effective_tiers() if sub else [])
                        self.assertNotIn("{{", body)
                        self.assertNotIn("epiflow:", body)
                        if it.kind != "agent":  # les sous-agents suivent le plan valide, pas les reglages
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
        for it in self.cat.items.values():
            text = it.source.read_text(encoding="utf-8")
            with self.subTest(item=it.name):
                self.assertIsNone(pattern.search(text))


class AdvancedContentTests(unittest.TestCase):
    """pr-github, workflow d'orchestration, lecteurs et implementeur."""

    @classmethod
    def setUpClass(cls):
        cls.cat = load_catalog(CATALOG)

    def render_item(self, it, provider="claude", ticket="aucune", subagents=True):
        settings = {"guidage": "fait", "autonomie": "valide", "niveau": "avancé", "ticket_source": ticket}
        tiers = ADAPTERS[provider].effective_tiers() if subagents else []
        return render(it, provider, settings, self.cat.settings,
                      supports_subagents=subagents, implementer_tiers=tiers)

    def workflow(self):
        return self.cat.items[("workflow", "workflow-orchestration")]

    def test_advanced_items_exist_at_avance(self):
        for key in ADVANCED_ITEMS:
            with self.subTest(item=key):
                self.assertIn(key, self.cat.items)
                self.assertEqual(self.cat.items[key].level, "avancé")

    def test_advanced_set_complete(self):
        got = names(select_items(self.cat, "avancé", [], []))
        expected = sorted(list(LEARNING_SKILLS) + [n for (_, n) in ADVANCED_ITEMS])
        self.assertEqual(got, expected)

    def test_intermediate_set_unchanged(self):
        got = names(select_items(self.cat, "intermédiaire", [], []))
        self.assertEqual(got, sorted(LEARNING_SKILLS))
        # mais on peut les ajouter avec include
        got = names(select_items(self.cat, "intermédiaire", ["pr-github", "workflow-orchestration"], []))
        self.assertIn("pr-github", got)
        self.assertIn("workflow-orchestration", got)

    def test_readers_use_rapide_tier(self):
        for name in ("lecteur-ticket", "lecteur-code"):
            it = self.cat.items[("agent", name)]
            with self.subTest(agent=name):
                self.assertEqual(it.tier, "rapide")
                self.assertFalse(it.expand_tiers)

    def test_implementer_expands_tiers(self):
        it = self.cat.items[("agent", "implementeur")]
        self.assertTrue(it.expand_tiers)
        self.assertIsNone(it.tier)

    def test_readers_are_read_only_and_summarize(self):
        ticket = self.cat.items[("agent", "lecteur-ticket")].body.lower()
        code = self.cat.items[("agent", "lecteur-code")].body.lower()
        for body in (ticket, code):
            self.assertIn("never modify", body)
            self.assertIn("summary", body)
        for word in ("goal", "acceptance criteria", "constraints", "questions"):
            self.assertIn(word, ticket)
        for word in ("relevant files", "entry points", "patterns", "tests", "risks"):
            self.assertIn(word, code)
        self.assertIn("{{ticket_instructions}}", self.cat.items[("agent", "lecteur-ticket")].body)

    def test_implementer_sticks_to_approved_plan(self):
        body = self.cat.items[("agent", "implementeur")].body.lower()
        self.assertIn("approved plan", body)
        self.assertIn("tests", body)
        self.assertIn("could not", body)
        self.assertIn("scope", body)

    def test_pr_github_requires_confirmation_and_gh(self):
        body = self.cat.items[("skill", "pr-github")].body
        low = body.lower()
        self.assertIn("gh pr create", body)
        self.assertIn("gh auth status", body)
        self.assertIn("confirm", low)
        self.assertIn("before", low)
        self.assertIn("main", low)
        self.assertIn("force-push", low)
        self.assertIn("merge", low)
        self.assertIn("secret", low)
        self.assertIn("test", low)
        # la confirmation est demandee avant la creation
        self.assertLess(low.index("confirm"), body.index("gh pr create --"))

    def test_workflow_follows_spec_steps(self):
        body = self.render_item(self.workflow())
        for needle in ("epiflow-lecteur-ticket", "epiflow-lecteur-code", "epiflow-pr-github",
                       "epiflow-implementeur-rapide", "epiflow-implementeur-equilibre",
                       "epiflow-implementeur-puissant", "plan", "difficulty"):
            self.assertIn(needle, body)
        low = body.lower()
        self.assertIn("approve", low)
        # ordre des etapes : ticket, code, plan, implementation, PR
        order = [body.index("epiflow-lecteur-ticket"), body.index("epiflow-lecteur-code"),
                 low.index("## step 3"), body.index("epiflow-implementeur-"), body.rindex("epiflow-pr-github")]
        self.assertEqual(order, sorted(order))

    def test_workflow_lists_only_effective_implementers(self):
        body = self.render_item(self.workflow(), provider="gemini")
        self.assertNotIn("epiflow-implementeur-rapide", body)
        self.assertIn("epiflow-implementeur-equilibre", body)
        self.assertIn("epiflow-implementeur-puissant", body)

    def test_workflow_sequential_has_no_agent_references(self):
        body = self.render_item(self.workflow(), subagents=False)
        self.assertNotIn("epiflow-lecteur", body)
        self.assertNotIn("epiflow-implementeur", body)
        self.assertNotIn("sub-agent named", body)
        self.assertIn("epiflow-pr-github", body)
        self.assertIn("yourself", body)
        for step in ("## Step 1", "## Step 2", "## Step 3", "## Step 4", "## Step 5"):
            self.assertIn(step, body)

    def test_ticket_source_variants_render(self):
        expected = {
            "jira": "Jira MCP",
            "github": "gh issue view",
            "trello": "Trello MCP",
            "aucune": "paste the ticket text",
        }
        for ticket, needle in expected.items():
            for sub in (True, False):
                with self.subTest(ticket=ticket, subagents=sub):
                    body = self.render_item(self.workflow(), ticket=ticket, subagents=sub)
                    self.assertIn(self.cat.settings["ticket_instructions"][ticket], body)
                    self.assertIn(needle, body)
                    for other, other_needle in expected.items():
                        if other != ticket:
                            self.assertNotIn(other_needle, body)

    def test_compagnon_routes_to_advanced_skills(self):
        body = self.cat.items[("skill", "compagnon")].body
        for name in ("epiflow-pr-github", "epiflow-workflow-orchestration"):
            self.assertIn("`%s`:" % name, body)
        # les sous-agents n'apparaissent pas en mode sequentiel
        seq = self.render_item(self.cat.items[("skill", "compagnon")], subagents=False)
        self.assertNotIn("epiflow-lecteur", seq)
        self.assertNotIn("epiflow-implementeur", seq)


if __name__ == "__main__":
    unittest.main()
