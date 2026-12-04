"""Tests de bout en bout : le vrai lanceur, le vrai catalogue, via subprocess, dans des projets temporaires."""

import ast
import hashlib
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = REPO_ROOT / "epiflow.py"

ROOTS = {"claude": ".claude", "gemini": ".agents", "codex": ".codex"}
CONTEXT = {"claude": "CLAUDE.md", "gemini": "AGENTS.md", "codex": "AGENTS.md"}
SKILL_ROOT = {"claude": ".claude/skills", "gemini": ".agents/skills", "codex": ".agents/skills"}
AGENT_ROOT = {"claude": ".claude/agents", "gemini": ".agents/agents", "codex": ".codex/agents"}
ALLOWED_TOP = {
    "claude": {".claude", "CLAUDE.md", "epiflow.yml"},
    "gemini": {".agents", "AGENTS.md", "epiflow.yml"},
    "codex": {".codex", ".agents", "AGENTS.md", "epiflow.yml"},
}

BEGINNER = {"compagnon", "pedagogue", "slides", "journal"}
INTERMEDIATE = BEGINNER | {"guide-implementation"}
ADVANCED_SKILLS = INTERMEDIATE | {"pr-github", "workflow-orchestration"}
READERS = {"lecteur-ticket", "lecteur-code"}
IMPLEMENTERS = {
    "claude": {"implementeur-rapide", "implementeur-equilibre", "implementeur-puissant"},
    "codex": {"implementeur-rapide", "implementeur-equilibre", "implementeur-puissant"},
    "gemini": {"implementeur-equilibre", "implementeur-puissant"},
}
LEVELS = {"débutant": (BEGINNER, False), "intermédiaire": (INTERMEDIATE, False), "avancé": (ADVANCED_SKILLS, True)}

EXPLIQUE_TEXT = "Explain concepts instead of giving answers"
FAIT_TEXT = "Implement the requested work directly"


def run_epiflow(project, *args):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(LAUNCHER), "--project", str(project), *args],
                       capture_output=True, text=True, encoding="utf-8", env=env, cwd=project, timeout=120)
    return r.returncode, r.stdout + r.stderr


def export_args(level, *providers, extra=()):
    args = ["--non-interactive", "--niveau", level, "--tickets", "aucune"]
    for p in providers:
        args += ["--provider", p]
    return args + list(extra)


def files_of(project):
    return sorted(p.relative_to(project).as_posix() for p in Path(project).rglob("*") if p.is_file())


def tree_hash(project):
    """Empreinte du contenu, des chemins et des mtimes (ns)."""
    h = hashlib.sha256()
    for rel in files_of(project):
        p = Path(project) / rel
        h.update(rel.encode())
        h.update(p.read_bytes())
        h.update(str(p.stat().st_mtime_ns).encode())
    return h.hexdigest()


def names_in(project, root, suffix):
    base = Path(project) / root
    if not base.is_dir():
        return set()
    out = set()
    for entry in base.iterdir():
        name = entry.name[:-len(suffix)] if suffix and entry.name.endswith(suffix) else entry.name
        out.add(name.removeprefix("epiflow-"))
    return out


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.proj = Path(self._t.name)

    def test_e2e_each_provider_each_level(self):
        for provider in ("claude", "gemini", "codex"):
            for level, (skills, advanced) in LEVELS.items():
                with self.subTest(provider=provider, level=level):
                    with tempfile.TemporaryDirectory() as d:
                        code, out = run_epiflow(d, *export_args(level, provider))
                        self.assertEqual(code, 0, out)
                        tops = {rel.split("/")[0] for rel in files_of(d)}
                        self.assertLessEqual(tops, ALLOWED_TOP[provider])
                        self.assertIn(CONTEXT[provider], tops)
                        self.assertIn("epiflow.yml", tops)
                        self.assertEqual(names_in(d, SKILL_ROOT[provider], ""), skills)
                        agent_suffix = ".toml" if provider == "codex" else ".md"
                        expected_agents = (READERS | IMPLEMENTERS[provider]) if advanced else set()
                        self.assertEqual(names_in(d, AGENT_ROOT[provider], agent_suffix), expected_agents)

    def test_e2e_existing_claude_md_preserved(self):
        for original in ("# Mon projet\n\nMes notes.\n", "# Mon projet\r\nnotes\r\n", "pas de fin de ligne", "a\r\nb"):
            with self.subTest(original=original), tempfile.TemporaryDirectory() as d:
                (Path(d) / "CLAUDE.md").write_bytes(original.encode("utf-8"))
                code, out = run_epiflow(d, *export_args("débutant", "claude"))
                self.assertEqual(code, 0, out)
                text = (Path(d) / "CLAUDE.md").read_bytes().decode("utf-8")
                start = text.index("<!-- epiflow:start -->")
                end = text.index("<!-- epiflow:end -->") + len("<!-- epiflow:end -->")
                self.assertTrue(text.startswith(original), text)
                # tout ce qui est hors marqueurs : l'original, plus au plus des fins de ligne de separation
                self.assertEqual(text[:start].rstrip("\r\n"), original.rstrip("\r\n"))
                self.assertEqual(text[end:], "\r\n" if "\r\n" in original else "\n")
                self.assertIn("epiflow-compagnon", text[start:end])
                # un second passage ne change plus rien
                before = text
                code, out = run_epiflow(d, "--export-only")
                self.assertEqual(code, 0, out)
                self.assertEqual((Path(d) / "CLAUDE.md").read_bytes().decode("utf-8"), before)

    def test_e2e_second_run_idempotent(self):
        code, out = run_epiflow(self.proj, *export_args("avancé", "claude", "gemini"))
        self.assertEqual(code, 0, out)
        first = tree_hash(self.proj)
        code, out = run_epiflow(self.proj, "--export-only")
        self.assertEqual(code, 0, out)
        self.assertIn("Fichiers écrits : 0", out)
        self.assertIn("Fichiers supprimés : 0", out)
        self.assertEqual(tree_hash(self.proj), first)
        self.assertEqual([p for p in files_of(self.proj) if ".epiflow-tmp-" in p], [])

    def test_e2e_change_guidage_and_reexport(self):
        code, out = run_epiflow(self.proj, *export_args("débutant", "claude", extra=["--guidage", "explique"]))
        self.assertEqual(code, 0, out)
        skill = self.proj / ".claude/skills/epiflow-pedagogue/SKILL.md"
        self.assertIn(EXPLIQUE_TEXT, skill.read_text(encoding="utf-8"))
        self.assertNotIn(FAIT_TEXT, skill.read_text(encoding="utf-8"))
        cfg = self.proj / "epiflow.yml"
        cfg.write_text(cfg.read_text(encoding="utf-8").replace("guidage: explique", "guidage: fait"), encoding="utf-8")
        code, out = run_epiflow(self.proj, "--export-only")
        self.assertEqual(code, 0, out)
        text = skill.read_text(encoding="utf-8")
        self.assertIn(FAIT_TEXT, text)
        self.assertNotIn(EXPLIQUE_TEXT, text)

    def test_e2e_context_section_carries_learning_rules(self):
        for provider in ("claude", "gemini", "codex"):
            with self.subTest(provider=provider), tempfile.TemporaryDirectory() as d:
                code, out = run_epiflow(d, *export_args("débutant", provider))
                self.assertEqual(code, 0, out)
                ctx = Path(d) / CONTEXT[provider]
                text = ctx.read_text(encoding="utf-8")
                self.assertIn(EXPLIQUE_TEXT, text)
                self.assertIn("EVERY request", text)
                self.assertIn("French", text)
                self.assertIn("débutant", text)
                cfg = Path(d) / "epiflow.yml"
                cfg.write_text(cfg.read_text(encoding="utf-8").replace("guidage: explique", "guidage: fait"),
                               encoding="utf-8")
                code, out = run_epiflow(d, "--export-only")
                self.assertEqual(code, 0, out)
                text = ctx.read_text(encoding="utf-8")
                self.assertIn(FAIT_TEXT, text)
                self.assertNotIn(EXPLIQUE_TEXT, text)

    def test_e2e_compagnon_names_only_installed_agents(self):
        for level, advanced in (("débutant", False), ("avancé", True)):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as d:
                code, out = run_epiflow(d, *export_args(level, "claude"))
                self.assertEqual(code, 0, out)
                text = (Path(d) / ".claude/skills/epiflow-compagnon/SKILL.md").read_text(encoding="utf-8")
                self.assertEqual("epiflow-lecteur-ticket" in text, advanced)
                self.assertEqual("epiflow-implementeur" in text, advanced)

    def test_e2e_lowering_level_prunes_and_keeps_user_files(self):
        code, out = run_epiflow(self.proj, *export_args("avancé", "claude"))
        self.assertEqual(code, 0, out)
        user = self.proj / ".claude/skills/epiflow-user-note/SKILL.md"
        user.parent.mkdir(parents=True)
        user.write_text("---\nname: epiflow-user-note\n---\nMa note.\n", encoding="utf-8")
        code, out = run_epiflow(self.proj, *export_args("débutant", "claude"))
        self.assertEqual(code, 0, out)
        self.assertEqual(names_in(self.proj, SKILL_ROOT["claude"], ""), BEGINNER | {"user-note"})
        self.assertEqual(names_in(self.proj, AGENT_ROOT["claude"], ".md"), set())
        self.assertEqual(user.read_text(encoding="utf-8"), "---\nname: epiflow-user-note\n---\nMa note.\n")

    def test_e2e_project_equal_to_repo_refused(self):
        code, out = run_epiflow(REPO_ROOT, *export_args("débutant", "claude", extra=["--dry-run"]))
        self.assertEqual(code, 2, out)
        self.assertIn("clone d'EpiFlow", out)
        self.assertFalse((REPO_ROOT / "epiflow.yml").exists())
        self.assertFalse((REPO_ROOT / "CLAUDE.md").exists())

    def test_e2e_typo_in_epiflow_yml_exits_2_writes_nothing(self):
        (self.proj / "epiflow.yml").write_text(
            "niveau: avancé\nguidag: fait\nautonomie: valide\nticket_source: aucune\n"
            "providers: [claude]\ninclude: []\nexclude: []\n", encoding="utf-8")
        before = files_of(self.proj)
        code, out = run_epiflow(self.proj, "--export-only")
        self.assertEqual(code, 2, out)
        self.assertIn("Erreur", out)
        self.assertEqual(files_of(self.proj), before)

    def test_e2e_non_interactive_without_provider_exits_2(self):
        code, out = run_epiflow(self.proj, "--non-interactive", "--niveau", "débutant", "--tickets", "aucune")
        self.assertEqual(code, 2, out)
        self.assertIn("--provider", out)
        self.assertEqual(files_of(self.proj), [])

    def test_e2e_generated_files_are_well_formed(self):
        checked = 0
        rels = []
        # codex et gemini (Antigravity) partagent .agents/skills : exportes dans deux projets
        for providers, sub in ((("claude", "gemini"), "a"), (("codex",), "b")):
            proj = self.proj / sub
            proj.mkdir()
            code, out = run_epiflow(proj, *export_args("avancé", *providers))
            self.assertEqual(code, 0, out)
            rels += [(proj, r) for r in files_of(proj) if r != "epiflow.yml"]
        for proj, rel in rels:
            p = proj / rel
            if rel.endswith("/SKILL.md"):
                expected_name = p.parent.name
            elif rel.endswith(".md") and "/agents/" in rel:
                expected_name = p.stem
            elif rel.endswith(".toml"):
                data = tomllib.loads(p.read_text(encoding="utf-8"))
                self.assertEqual(data["name"], p.stem, rel)
                for key in ("description", "developer_instructions"):
                    self.assertTrue(str(data.get(key, "")).strip(), "%s : %s manquant" % (rel, key))
                checked += 1
                continue
            else:
                continue
            lines = p.read_text(encoding="utf-8").split("\n")
            self.assertEqual(lines[0], "---", rel)
            end = lines.index("---", 1)
            self.assertIn("name: %s" % expected_name, lines[1:end], rel)
            self.assertTrue(any(l.startswith("description:") for l in lines[1:end]), rel)
            checked += 1
        # 3 fournisseurs : 7 skills chacun + (5 + 4 + 5) agents
        self.assertEqual(checked, 3 * 7 + 5 + 4 + 5)

    def test_e2e_codex_and_gemini_together_abort_cleanly(self):
        """Les workflows listent des implementeurs differents : chemin partage au contenu different."""
        code, out = run_epiflow(self.proj, *export_args("avancé", "codex", "gemini"))
        self.assertEqual(code, 2, out)
        self.assertIn(".agents/skills/", out)
        self.assertEqual([p for p in files_of(self.proj) if p != "epiflow.yml"], [])

    def test_e2e_no_third_party_imports(self):
        own = {"core", "adapters", "epiflow", "tests"}
        allowed = set(sys.stdlib_module_names) | own
        scanned = 0
        for path in sorted(REPO_ROOT.rglob("*.py")):
            rel = path.relative_to(REPO_ROOT)
            if rel.parts[0] in (".git", ".superpowers") or "fixtures" in rel.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            scanned += 1
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    mods = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    mods = [node.module.split(".")[0]]
                else:
                    continue
                for m in mods:
                    self.assertIn(m, allowed, "%s importe un module tiers : %s" % (rel, m))
        self.assertGreater(scanned, 10)


if __name__ == "__main__":
    unittest.main()
