import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import epiflow
from core import config

CATALOG = Path(__file__).parent / "fixtures" / "catalog_min"
REPO_ROOT = Path(__file__).resolve().parent.parent


def no_input(prompt=""):
    raise AssertionError("input_fn ne doit pas être appelé")


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.proj = Path(self._t.name)

    def run_main(self, argv, input_fn=no_input, gh="ok"):
        out = io.StringIO()
        with mock.patch.object(epiflow, "check_gh", return_value=gh):
            code = epiflow.main(["--project", str(self.proj)] + argv, input_fn=input_fn, out=out, catalog_root=CATALOG)
        return code, out.getvalue()

    def tree(self):
        return sorted(str(p.relative_to(self.proj)) for p in self.proj.rglob("*") if p.is_file())

    def test_interactive_answers_write_epiflow_yml(self):
        answers = iter(["avancé", "claude, gemini", "jira"])
        code, out = self.run_main([], input_fn=lambda prompt="": next(answers))
        self.assertEqual(code, 0, out)
        cfg = config.load(self.proj / "epiflow.yml")
        self.assertEqual(cfg["niveau"], "avancé")
        self.assertEqual(cfg["providers"], ["claude", "gemini"])
        self.assertEqual(cfg["ticket_source"], "jira")
        self.assertEqual(cfg["guidage"], "fait")
        self.assertIn("MCP", out)
        self.assertTrue((self.proj / "CLAUDE.md").exists())

    def test_eof_and_interrupt_exit_2_nothing_written(self):
        for exc in (EOFError, KeyboardInterrupt):
            def raiser(prompt="", exc=exc):
                raise exc()
            code, out = self.run_main([], input_fn=raiser)
            self.assertEqual(code, 2)
            self.assertIn("Onboarding interrompu", out)
            self.assertEqual(self.tree(), [])

    def test_reprompt_loops_and_default_ticket_source(self):
        prompts = []
        answers = iter(["x", "avancé", "foo", "codex", ""])

        def fn(prompt=""):
            prompts.append(prompt)
            return next(answers)

        code, out = self.run_main([], input_fn=fn)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("Réponse invalide"), 2)
        self.assertEqual(len(prompts), 5)
        cfg = config.load(self.proj / "epiflow.yml")
        self.assertEqual((cfg["niveau"], cfg["providers"], cfg["ticket_source"]), ("avancé", ["codex"], "aucune"))

    def test_non_interactive_flags_no_prompt(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--tickets", "aucune"])
        self.assertEqual(code, 0, out)
        self.assertEqual(config.load(self.proj / "epiflow.yml")["autonomie"], "suggère")

    def test_non_interactive_without_provider_exits_2(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant"])
        self.assertEqual(code, 2)
        self.assertIn("claude", out)
        self.assertEqual(self.tree(), [])

    def test_bad_level_exits_2_with_valid_values_in_french(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "expert", "--provider", "claude"])
        self.assertEqual(code, 2)
        for v in ("débutant", "intermédiaire", "avancé"):
            self.assertIn(v, out)
        self.assertEqual(self.tree(), [])

    def test_unknown_include_exits_2_nothing_written(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--include", "zzz"])
        self.assertEqual(code, 2)
        self.assertIn("zzz", out)
        self.assertEqual(self.tree(), [])

    def test_typo_in_epiflow_yml_exits_2_nothing_written(self):
        code, _ = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude"])
        self.assertEqual(code, 0)
        before = self.tree()
        p = self.proj / "epiflow.yml"
        p.write_text(p.read_text(encoding="utf-8").replace("guidage: explique", "guidage: expliqe"), encoding="utf-8")
        code, out = self.run_main(["--export-only"])
        self.assertEqual(code, 2)
        self.assertIn("guidage", out)
        self.assertIn("explique", out)
        self.assertEqual(self.tree(), before)

    def test_unaccented_and_nfd_options_accepted(self):
        import unicodedata
        nfd = unicodedata.normalize("NFD", "intermédiaire")
        code, out = self.run_main(["--non-interactive", "--niveau", nfd, "--provider", "claude",
                                   "--tickets", "aucune", "--autonomie", "suggere", "--guidage", "Fait"])
        self.assertEqual(code, 0, out)
        text = (self.proj / "epiflow.yml").read_text(encoding="utf-8")
        self.assertIn("niveau: intermédiaire", text)
        self.assertIn("autonomie: suggère", text)
        self.assertIn("guidage: fait", text)

    def test_interactive_accepts_unaccented(self):
        answers = iter(["debutant", "claude", ""])
        code, out = self.run_main([], input_fn=lambda prompt: next(answers))
        self.assertEqual(code, 0, out)
        self.assertIn("niveau: débutant", (self.proj / "epiflow.yml").read_text(encoding="utf-8"))

    def test_export_only_applies_edited_guidage(self):
        cat = Path(self._t.name + "-cat")
        shutil.copytree(CATALOG, cat)
        self.addCleanup(shutil.rmtree, cat, True)
        with open(cat / "skills/compagnon/SKILL.md", "a", encoding="utf-8") as f:
            f.write("\nConsigne : {{guidage_text}}\n")

        def run(argv):
            out = io.StringIO()
            code = epiflow.main(["--project", str(self.proj)] + argv, input_fn=no_input, out=out, catalog_root=cat)
            return code, out.getvalue()

        code, out = run(["--non-interactive", "--niveau", "débutant", "--provider", "claude"])
        self.assertEqual(code, 0, out)
        f = self.proj / ".claude/skills/epiflow-compagnon/SKILL.md"
        self.assertIn("Explain.", f.read_text(encoding="utf-8"))
        p = self.proj / "epiflow.yml"
        p.write_text(p.read_text(encoding="utf-8").replace("guidage: explique", "guidage: fait"), encoding="utf-8")
        code, out = run(["--export-only"])
        self.assertEqual(code, 0, out)
        self.assertIn("Do it.", f.read_text(encoding="utf-8"))

    def test_export_only_without_file_exits_2(self):
        code, out = self.run_main(["--export-only"])
        self.assertEqual(code, 2)
        self.assertIn("epiflow.yml", out)

    def test_gh_missing_warns_and_export_continues(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--tickets", "github"], gh="absent")
        self.assertEqual(code, 0)
        self.assertIn("Attention", out)
        self.assertIn("gh", out)
        self.assertTrue((self.proj / "epiflow.yml").exists())

    def test_gh_unauthenticated_warns_and_export_continues(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--tickets", "github"], gh="non connecté")
        self.assertEqual(code, 0)
        self.assertIn("gh auth login", out)

    def test_check_gh_states(self):
        with mock.patch("epiflow.shutil.which", return_value=None):
            self.assertEqual(epiflow.check_gh(), "absent")
        with mock.patch("epiflow.shutil.which", return_value="/usr/bin/gh"):
            with mock.patch("epiflow.subprocess.run", return_value=mock.Mock(returncode=1)):
                self.assertEqual(epiflow.check_gh(), "non connecté")
            with mock.patch("epiflow.subprocess.run", return_value=mock.Mock(returncode=0)):
                self.assertEqual(epiflow.check_gh(), "ok")

    def test_missing_project_path_error(self):
        out = io.StringIO()
        code = epiflow.main(["--project", str(self.proj / "nope"), "--non-interactive", "--niveau", "débutant",
                             "--provider", "claude"], input_fn=no_input, out=out, catalog_root=CATALOG)
        self.assertEqual(code, 2)
        self.assertIn("n'existe pas", out.getvalue())

    def test_project_is_the_clone_refused(self):
        out = io.StringIO()
        code = epiflow.main(["--project", str(REPO_ROOT), "--non-interactive", "--niveau", "débutant",
                             "--provider", "claude"], input_fn=no_input, out=out, catalog_root=CATALOG)
        self.assertEqual(code, 2)
        self.assertIn("clone", out.getvalue())
        self.assertFalse((REPO_ROOT / "epiflow.yml").exists())

    def test_interactive_in_clone_refused_before_any_question(self):
        out = io.StringIO()
        code = epiflow.main(["--project", str(REPO_ROOT)], input_fn=no_input, out=out, catalog_root=CATALOG)
        self.assertEqual(code, 2)
        self.assertIn("clone", out.getvalue())
        self.assertFalse((REPO_ROOT / "epiflow.yml").exists())

    def test_config_write_oserror_is_clean_error(self):
        (self.proj / "epiflow.yml").mkdir()
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude"])
        self.assertEqual(code, 2)
        self.assertIn("epiflow.yml", out)
        self.assertNotIn("Traceback", out)

    def test_help_is_french(self):
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            code = epiflow.main(["--help"], out=out, catalog_root=CATALOG)
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("utilisation", text)
        self.assertIn("affiche cette aide", text)
        self.assertNotIn("usage:", text)
        self.assertNotIn("show this help", text)

    def test_version_guard_precedes_imports(self):
        src = (REPO_ROOT / "epiflow.py").read_text(encoding="utf-8")
        guard = src.index("sys.version_info")
        self.assertLess(guard, src.index("import argparse"))
        self.assertIn("3.7", src)

    def test_tickets_none_prints_paste_hint(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--tickets", "aucune"])
        self.assertEqual(code, 0)
        self.assertIn("collez", out)

    def test_dry_run_writes_nothing(self):
        code, out = self.run_main(["--non-interactive", "--niveau", "débutant", "--provider", "claude", "--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.tree(), [])
