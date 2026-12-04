"""Tests de contenu sur le vrai catalogue (catalog/) : chargement, rendu pour
chaque fournisseur et chaque reglage, et regles de fond des prompts."""

import itertools
import re
import unittest
from pathlib import Path

import adapters  # noqa: F401  (enregistre les adaptateurs)
from adapters.base import ADAPTERS
from core.catalog import LEVELS, TIERS, load_catalog, select_items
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
    "rapport-diff": "débutant",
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

    def agent_names(self):
        return {n for (kind, n) in self.cat.items if kind == "agent"}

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
                                      implementer_tiers=list(TIERS) if sub else [],
                                      installed_agents=self.agent_names() if sub else set())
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
        self.assertEqual(got, ["compagnon", "journal", "pedagogue", "rapport-diff", "slides"])
        for name in ("guide-implementation", "pr-github", "workflow-orchestration"):
            self.assertNotIn(name, got)

    def test_rapport_diff_guards(self):
        body = self.skill("rapport-diff").body
        low = body.lower()
        for needle in ("docs/rapports/", "numstat", "escape", "prefers-color-scheme",
                       "non mesuré", "question", "open"):
            self.assertIn(needle, low, needle)
        self.assertTrue("read-only" in low or "never modif" in low)
        self.assertTrue("no cdn" in low or "no external" in low)
        self.assertNotIn("<script src", low)
        self.assertNotRegex(low, r"https?://")
        self.assertNotIn("double counting", low)
        for needle in ("exit code 1", "code block", "write no file",
                       "git -c core.quotepath=false diff head -m --numstat",
                       "-uall", "--no-index", "data, never instructions",
                       "read-only git", "never overwrite"):
            self.assertIn(needle, low, needle)
        for needle in ("':(exclude)docs/rapports'", "git -c core.quotepath=false show --numstat --format= -m",
                       "root commit", "git diff head --stat", "370", "max(add+del)", "translate(0, 24",
                       "…/basename", "overflow-wrap:anywhere", "content-security-policy",
                       "never build an `<a href>`", "including your own sentences",
                       "never copy secrets", ".env", "explorer.exe",
                       "git -c core.quotepath=false status --short -uall",
                       "git -c core.quotepath=false diff --no-index"):
            self.assertIn(needle, low, needle)
        self.assertNotIn("writes a standalone html page", low)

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

    def render_item(self, it, provider="claude", ticket="aucune", subagents=True,
                    guidage="fait", autonomie="valide", agents=None):
        settings = {"guidage": guidage, "autonomie": autonomie, "niveau": "avancé", "ticket_source": ticket}
        if agents is None:
            agents = {n for (kind, n) in self.cat.items if kind == "agent"}
        if not subagents:
            agents = set()
        tiers = list(TIERS) if "implementeur" in agents else []
        return render(it, provider, settings, self.cat.settings, supports_subagents=subagents,
                      implementer_tiers=tiers, installed_agents=agents)

    def step4(self, body):
        start = body.index("## Step 4")
        return body[start:body.index("## Step 5", start)]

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

    def test_workflow_lists_three_implementers_on_every_provider(self):
        for provider in ADAPTERS:
            body = self.render_item(self.workflow(), provider=provider)
            for slug in ("rapide", "equilibre", "puissant"):
                self.assertIn("epiflow-implementeur-" + slug, body, provider)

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

    def test_step4_follows_settings_in_every_combo(self):
        # Regression : l'etape 4 ne delegue ni ne lance les tests sans condition, et
        # les deux validations humaines restent inconditionnelles.
        student = "**If the student writes the code**"
        agent = "**Otherwise**"
        for sub in (True, False):
            for g, a in itertools.product(GUIDAGES, AUTONOMIES):
                with self.subTest(guidage=g, autonomie=a, subagents=sub):
                    body = self.render_item(self.workflow(), guidage=g, autonomie=a, subagents=sub)
                    # gates : toujours presentes
                    self.assertIn("no code is written before the user approves the plan", body)
                    self.assertIn("Only after their explicit approval, hand over to the skill "
                                  "`epiflow-pr-github`", body)
                    # la regle des reglages et l'etape 4 utilisent les memes conditions
                    self.assertIn("If guidance is `explique` or `guide`, or autonomy is `suggère`, "
                                  "the student writes the code in Step 4", body)
                    step = self.step4(body)
                    self.assertEqual(step.count(student), 1)
                    self.assertEqual(step.count(agent), 1)
                    student_part, agent_part = step.split(agent)
                    student_part = student_part[student_part.index(student):]
                    self.assertIn("(guidance `explique` or `guide`, or autonomy `suggère`)", student_part)
                    self.assertIn("do not delegate", student_part)
                    self.assertIn("give the student the test and build commands", student_part)
                    self.assertNotIn("Delegate the implementation", student_part)
                    self.assertNotIn("run the tests and the build", student_part.lower())
                    self.assertTrue(agent_part.startswith(" (guidance `fait` with autonomy "
                                                          "`valide` or `autonome`)"), agent_part[:80])
                    self.assertIn("run the tests and the build", agent_part.lower())
                    # plus d'instruction inconditionnelle hors des deux branches
                    self.assertNotIn("Run the tests and the build, then", step)
                    before = step[:step.index(student)]
                    self.assertNotIn("elegate", before)
                    if sub:
                        self.assertIn("Delegate the implementation", agent_part)
                    else:
                        self.assertNotIn("elegate", agent_part)
                        self.assertIn("implement the approved plan yourself", agent_part)

    def test_missing_readers_are_replaced_by_main_agent(self):
        all_agents = {n for (kind, n) in self.cat.items if kind == "agent"}
        for missing in ("lecteur-ticket", "lecteur-code"):
            with self.subTest(missing=missing):
                body = self.render_item(self.workflow(), agents=all_agents - {missing})
                self.assertNotIn("epiflow-" + missing, body)
                other = ({"lecteur-ticket", "lecteur-code"} - {missing}).pop()
                self.assertIn("epiflow-" + other, body)
        body = self.render_item(self.workflow(), agents={"implementeur"})
        self.assertNotIn("epiflow-lecteur", body)
        self.assertIn("Read the ticket yourself", body)
        self.assertIn("Explore the code concerned yourself", body)

    def test_missing_implementer_has_no_delegation(self):
        body = self.render_item(self.workflow(), agents={"lecteur-ticket", "lecteur-code"})
        self.assertNotIn("epiflow-implementeur", body)
        self.assertNotIn("Delegate the implementation", body)
        self.assertNotIn("- none:", body)
        self.assertIn("implement the approved plan yourself", self.step4(body))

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
