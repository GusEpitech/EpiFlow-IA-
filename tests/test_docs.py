"""Tests de la documentation française : fichiers présents, commandes réelles, catalogue exact."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ["README.md", "docs/demarrage.md", "docs/niveaux-et-reglages.md",
        "docs/ajouter-un-element.md", "docs/providers.md", "docs/tickets.md"]
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z-]*")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def cli_flags():
    r = subprocess.run([sys.executable, str(ROOT / "epiflow.py"), "--help"],
                       capture_output=True, text=True, timeout=30, cwd=str(ROOT))
    assert r.returncode == 0, r.stderr
    return set(FLAG.findall(r.stdout))


def fenced_lines(text):
    inside = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
        elif inside:
            yield line.strip()


class DocsTest(unittest.TestCase):
    def test_docs_exist(self):
        for rel in DOCS:
            p = ROOT / rel
            self.assertTrue(p.is_file(), rel)
            self.assertGreater(len(p.read_text(encoding="utf-8").strip()), 200, rel)

    def test_readme_flags_match_cli(self):
        flags = cli_flags()
        self.assertIn("--export-only", flags)
        text = read("docs/demarrage.md")
        for flag in sorted(flags):
            self.assertIn(flag, text, "%s absent de docs/demarrage.md" % flag)

    def test_readme_mentions_update_policy(self):
        text = read("README.md") + read("docs/demarrage.md")
        self.assertIn("git pull", text)
        self.assertIn("--export-only", text)

    def test_docs_commands_are_real(self):
        flags = cli_flags()
        found = 0
        for rel in DOCS:
            for line in fenced_lines(read(rel)):
                if "epiflow.py" not in line or line.startswith("#"):
                    continue
                self.assertTrue(line.startswith("python3 epiflow.py"), "%s : %s" % (rel, line))
                found += 1
                for flag in FLAG.findall(line):
                    self.assertIn(flag, flags, "%s : %s" % (rel, line))
        self.assertGreater(found, 5)

    def test_docs_catalog_names_exist(self):
        names = set()
        for sub in ("skills", "agents", "workflows"):
            for p in (ROOT / "catalog" / sub).iterdir():
                names.add(p.stem if p.is_file() else p.name)
        listed = []
        for line in read("README.md").splitlines():
            m = re.match(r"\|\s*`([a-z-]+)`\s*\|", line)
            if m:
                listed.append(m.group(1))
        self.assertEqual(set(listed), names)

    def test_docs_are_french_accented(self):
        for rel in DOCS:
            text = read(rel)
            self.assertGreater(len(re.findall(r"[éèêàùçôî]", text)), 30, rel)
            for line in text.splitlines():
                if line.startswith("#") and rel != "docs/providers.md":
                    self.assertNotIn("TODO", line, rel)
        self.assertIn("TODO(verify)", read("docs/providers.md"))


class AntigravityDocsTest(unittest.TestCase):
    def test_antigravity_replaces_gemini_cli(self):
        providers = read("docs/providers.md")
        self.assertIn("Antigravity", providers)
        self.assertIn("remplace", providers)
        self.assertIn("2026", providers)
        self.assertIn(".agents/agents/epiflow-<nom>.md", providers)
        self.assertIn("`flash`", providers)
        self.assertIn("`pro`", providers)
        self.assertIn("Hydrogen", providers)
        self.assertIn("chemins partagés", providers)
        verif = read("docs/provider-verification.md")
        for text in ("agy models", "gemini-4", "gpt-6.2-astra"):
            self.assertIn(text, verif)

    def test_no_stale_gemini_cli_paths(self):
        for rel in DOCS:
            text = read(rel)
            self.assertNotIn("gemini-3", text, rel)
            if rel != "docs/demarrage.md":  # la migration y cite les anciens chemins
                self.assertNotIn(".gemini/", text, rel)


if __name__ == "__main__":
    unittest.main()


class CaveatsTest(unittest.TestCase):
    def test_dropped_provider_cleanup_documented(self):
        for rel in ("docs/demarrage.md", "docs/providers.md"):
            t = read(rel)
            self.assertNotIn("encore configurés", t)
            self.assertIn("fournisseur que vous avez abandonné" if rel.endswith("demarrage.md")
                          else "porte sur tous les fournisseurs", t)
            self.assertIn("supprimez-la à la main" if rel.endswith("demarrage.md")
                          else "supprimez à la main la section", t)
            self.assertIn("<!-- epiflow:end -->", t)

    def test_rerun_overwrites_config_documented(self):
        for rel in ("docs/demarrage.md", "docs/niveaux-et-reglages.md"):
            t = read(rel)
            self.assertIn("relancer l'onboarding", t)
            self.assertIn("recrée `epiflow.yml`", t)
            self.assertIn("`--export-only`", t)
        self.assertIn("`include` et `exclude`", read("docs/niveaux-et-reglages.md"))

    def test_export_only_ignores_other_flags_documented(self):
        t = read("docs/demarrage.md")
        self.assertIn("seul `epiflow.yml` compte", t)
        self.assertIn("ignorées sans message", t)
        self.assertIn("`--project` et `--dry-run`", t)
