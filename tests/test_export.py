import hashlib
import os
import re
import shutil
import stat
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

from dataclasses import replace

import adapters  # noqa: F401  (enregistre les adaptateurs)
from adapters.base import ADAPTERS
from core import export
from core.catalog import TIERS, load_catalog
from core.export import ExportError, ExportReport, run
from core.managed import END, START

FIX = Path(__file__).parent / "fixtures"
CATALOG = FIX / "catalog_min"
REPO_ROOT = Path(__file__).resolve().parent.parent

LEVEL_DEFAULTS = {
    "débutant": ("explique", "suggère"),
    "intermédiaire": ("guide", "valide"),
    "avancé": ("fait", "valide"),
}

# Arbre attendu par fournisseur, hors fichier de contexte.
TREES = {
    "claude": {
        "base": [".claude/agents/epiflow-pedagogue.md", ".claude/skills/epiflow-compagnon/SKILL.md"],
        "pr": [".claude/skills/epiflow-pr-github/SKILL.md"],
        "context": "CLAUDE.md",
    },
    "gemini": {
        "base": [".agents/agents/epiflow-pedagogue.md", ".agents/skills/epiflow-compagnon/SKILL.md"],
        "pr": [".agents/skills/epiflow-pr-github/SKILL.md"],
        "context": "AGENTS.md",
    },
    "codex": {
        "base": [".codex/agents/epiflow-pedagogue.toml", ".agents/skills/epiflow-compagnon/SKILL.md"],
        "pr": [".agents/skills/epiflow-pr-github/SKILL.md"],
        "context": "AGENTS.md",
    },
}


def cfg(level="débutant", providers=("claude",), include=(), exclude=(), ticket="aucune"):
    g, a = LEVEL_DEFAULTS[level]
    return {"niveau": level, "guidage": g, "autonomie": a, "ticket_source": ticket,
            "providers": list(providers), "include": list(include), "exclude": list(exclude)}


def files_of(root):
    root = Path(root)
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        for f in filenames:
            out.append((Path(dirpath) / f).relative_to(root).as_posix())
    return sorted(out)


def tree_hash(root):
    """Hash des chemins, contenus, modes et mtimes (fichiers et dossiers)."""
    h = hashlib.sha256()
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            p = Path(dirpath) / name
            st = os.lstat(p)
            h.update(p.relative_to(root).as_posix().encode())
            h.update(str((st.st_mode, st.st_mtime_ns if not stat.S_ISDIR(st.st_mode) else 0)).encode())
            if stat.S_ISREG(st.st_mode):
                h.update(p.read_bytes())
            elif stat.S_ISLNK(st.st_mode):
                h.update(os.readlink(p).encode())
    return h.hexdigest()


class ExportTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="epiflow-test-"))
        self.project = self.tmp / "projet"
        self.project.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_export(self, config, dry_run=False, catalog=CATALOG):
        return run(self.project, config, catalog, dry_run=dry_run)

    def write(self, rel, content):
        p = self.project / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p


class ManagedSectionExportTest(ExportTestCase):
    def test_context_file_created(self):
        rep = self.run_export(cfg())
        text = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(START))
        self.assertIn("epiflow-compagnon", text)
        self.assertIn("CLAUDE.md", rep.written)

    def test_existing_context_file_user_content_preserved(self):
        user = "# Mon projet\r\n\r\nRegles perso éè.\n"
        p = self.project / "CLAUDE.md"
        p.write_bytes(user.encode("utf-8"))
        self.run_export(cfg())
        data = p.read_bytes()
        self.assertTrue(data.startswith(user.encode("utf-8")))
        self.assertIn(START.encode(), data)

    def test_damaged_markers_refuse_export_and_touch_nothing(self):
        damaged = "user\n%s\nhalf a section\n" % START
        p = self.write("CLAUDE.md", damaged)
        before = tree_hash(self.project)
        with self.assertRaises(ExportError) as cm:
            self.run_export(cfg())
        self.assertIn("CLAUDE.md", str(cm.exception))
        self.assertEqual(p.read_text(encoding="utf-8"), damaged)
        self.assertEqual(tree_hash(self.project), before)

    def test_context_file_mode_preserved(self):
        p = self.write("CLAUDE.md", "perso\n")
        os.chmod(p, 0o600)
        self.run_export(cfg())
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)


class IdempotencyTest(ExportTestCase):
    def test_export_twice_is_idempotent(self):
        self.write("CLAUDE.md", "# perso\n")
        for providers in (["claude"], ["claude", "gemini", "codex"]):
            with self.subTest(providers=providers):
                first = self.run_export(cfg("avancé", providers))
                self.assertIsInstance(first, ExportReport)
                h1 = tree_hash(self.project)
                second = self.run_export(cfg("avancé", providers))
                self.assertEqual(second.written, [])
                self.assertEqual(second.pruned, [])
                self.assertEqual(tree_hash(self.project), h1)
                self.assertIn("CLAUDE.md", second.unchanged)
                self.assertIn(".claude/skills/epiflow-pr-github/SKILL.md", second.unchanged)

    def test_no_temp_files_left(self):
        self.run_export(cfg("avancé", ["claude", "gemini", "codex"]))
        for f in files_of(self.project):
            self.assertNotIn("tmp", Path(f).name)


class UserFilesTest(ExportTestCase):
    def test_never_overwrites_unmanaged_epiflow_file(self):
        rel = ".claude/skills/epiflow-compagnon/SKILL.md"
        p = self.write(rel, "# Mon skill a moi\n")
        rep = self.run_export(cfg())
        self.assertEqual(p.read_text(encoding="utf-8"), "# Mon skill a moi\n")
        self.assertNotIn(rel, rep.written)
        self.assertTrue(any(rel in w for w in rep.warnings))
        # meme deselectionne, il n'est jamais elague
        rep = self.run_export(cfg(exclude=["compagnon"]))
        self.assertTrue(p.exists())
        self.assertNotIn(rel, rep.pruned)

    def test_existing_directory_at_output_path_skipped(self):
        rel = ".claude/agents/epiflow-pedagogue.md"
        (self.project / rel).mkdir(parents=True)
        rep = self.run_export(cfg())
        self.assertTrue((self.project / rel).is_dir())
        self.assertTrue(any(rel in w for w in rep.warnings))

    def test_non_utf8_user_file_skipped(self):
        rel = ".claude/agents/epiflow-pedagogue.md"
        p = self.project / rel
        p.parent.mkdir(parents=True)
        p.write_bytes(b"\xff\xfe binaire")
        rep = self.run_export(cfg())
        self.assertEqual(p.read_bytes(), b"\xff\xfe binaire")
        self.assertTrue(any(rel in w for w in rep.warnings))


class PruneTest(ExportTestCase):
    def test_prune_after_level_lowered(self):
        for provider, tree in TREES.items():
            with self.subTest(provider=provider):
                shutil.rmtree(self.project)
                self.project.mkdir()
                (pr_rel,) = tree["pr"]
                root = pr_rel.split("/epiflow-")[0]
                self.run_export(cfg("avancé", [provider]))
                self.assertTrue((self.project / pr_rel).exists())
                # fichiers utilisateur : non prefixes, ou sans en-tete genere
                user_skill = self.write(root + "/my-skill/SKILL.md", "<!-- epiflow:generated -->\nmine\n")
                user_other = self.write(root + "/epiflow-perso/SKILL.md", "# perso\n")
                rep = self.run_export(cfg("débutant", [provider]))
                self.assertEqual(rep.pruned, [pr_rel])
                self.assertFalse((self.project / pr_rel).exists())
                self.assertFalse((self.project / pr_rel).parent.exists())
                self.assertTrue(user_skill.exists())
                self.assertTrue(user_other.exists())
                for rel in tree["base"]:
                    self.assertTrue((self.project / rel).exists())

    def test_prune_keeps_skill_dir_with_user_file(self):
        self.run_export(cfg("avancé"))
        note = self.write(".claude/skills/epiflow-pr-github/notes.md", "mes notes\n")
        rep = self.run_export(cfg("débutant"))
        self.assertIn(".claude/skills/epiflow-pr-github/SKILL.md", rep.pruned)
        self.assertTrue(note.exists())

    def test_exclude_removes_item(self):
        self.run_export(cfg())
        agent = self.project / ".claude/agents/epiflow-pedagogue.md"
        self.assertTrue(agent.exists())
        rep = self.run_export(cfg(exclude=["pedagogue"]))
        self.assertEqual(rep.pruned, [".claude/agents/epiflow-pedagogue.md"])
        self.assertFalse(agent.exists())
        text = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("epiflow-pedagogue", text)
        self.assertIn("epiflow-compagnon", text)

    def test_include_adds_item(self):
        rep = self.run_export(cfg(include=["pr-github"]))
        self.assertIn(".claude/skills/epiflow-pr-github/SKILL.md", rep.written)

    def test_dropped_provider_files_are_pruned_but_user_files_kept(self):
        self.run_export(cfg(providers=["gemini"]))
        mine = self.project / ".agents/agents/epiflow-mine.md"
        mine.write_text("a moi\n", encoding="utf-8")
        rep = self.run_export(cfg(providers=["claude"]))
        self.assertFalse((self.project / ".agents/agents/epiflow-pedagogue.md").exists())
        self.assertIn(".agents/agents/epiflow-pedagogue.md", rep.pruned)
        self.assertTrue(mine.exists())


class SharedPathTest(ExportTestCase):
    """Codex et Antigravity partagent .agents/skills et AGENTS.md."""

    SKILL = ".agents/skills/epiflow-compagnon/SKILL.md"

    def tweak(self, name, rel_suffix, old, new):
        real = ADAPTERS[name].convert

        def convert(item, body):
            outs = real(item, body)
            return [replace(o, content=o.content.replace(old, new)) if o.path.endswith(rel_suffix) else o
                    for o in outs]
        return mock.patch.object(ADAPTERS[name], "convert", side_effect=convert)

    def test_real_catalog_three_providers_export_together(self):
        rep = run(self.project, cfg("avancé", ["claude", "gemini", "codex"]), REAL_CATALOG)
        self.assertEqual(rep.written.count(".agents/skills/epiflow-workflow-orchestration/SKILL.md"), 1)
        self.assertEqual(rep.written.count("AGENTS.md"), 1)
        rep2 = run(self.project, cfg("avancé", ["claude", "gemini", "codex"]), REAL_CATALOG)
        self.assertEqual(rep2.written, [])

    def test_identical_shared_files_written_once(self):
        rep = self.run_export(cfg(providers=["codex", "gemini"]))
        self.assertEqual(rep.written.count(self.SKILL), 1)
        self.assertEqual(rep.written.count("AGENTS.md"), 1)
        self.assertEqual(rep.warnings, [])
        text = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(START), 1)
        rep2 = self.run_export(cfg(providers=["codex", "gemini"]))
        self.assertEqual(rep2.written, [])
        self.assertEqual(rep2.unchanged.count(self.SKILL), 1)

    def test_differing_shared_skill_aborts_before_writing(self):
        before = tree_hash(self.project)
        with self.tweak("gemini", "epiflow-compagnon/SKILL.md", "<!--", "DIFF <!--"):
            with self.assertRaises(ExportError) as cm:
                self.run_export(cfg(providers=["codex", "gemini"]))
        msg = str(cm.exception)
        self.assertIn(self.SKILL, msg)
        self.assertIn("codex", msg)
        self.assertIn("gemini", msg)
        self.assertIn("bug", msg)
        self.assertEqual(tree_hash(self.project), before)
        self.assertEqual(files_of(self.project), [])

    def test_differing_shared_context_aborts_before_writing(self):
        with mock.patch.object(ADAPTERS["gemini"], "context_section", return_value="autre\n"):
            with self.assertRaises(ExportError) as cm:
                self.run_export(cfg(providers=["codex", "gemini"]))
        self.assertIn("AGENTS.md", str(cm.exception))
        self.assertEqual(files_of(self.project), [])

    def test_same_adapter_twice_still_an_error(self):
        real = ADAPTERS["codex"].convert
        with mock.patch.object(ADAPTERS["codex"], "convert",
                               side_effect=lambda i, b: real(i, b) + real(i, b)):
            with self.assertRaises(ExportError):
                self.run_export(cfg(providers=["codex"]))

    def test_prune_keeps_shared_file_still_wanted(self):
        self.run_export(cfg(providers=["codex", "gemini"]))
        shared = self.project / self.SKILL
        for providers in (["codex"], ["gemini"]):
            rep = self.run_export(cfg(providers=providers))
            self.assertTrue(shared.exists(), providers)
            self.assertNotIn(self.SKILL, rep.pruned)

    def test_prune_removes_shared_file_once_when_nobody_wants_it(self):
        self.run_export(cfg(providers=["codex", "gemini"]))
        rep = self.run_export(cfg(providers=["claude"]))
        self.assertEqual(rep.pruned.count(self.SKILL), 1)
        self.assertFalse((self.project / self.SKILL).exists())

    def test_prune_leaves_user_file_in_shared_dir(self):
        self.run_export(cfg(providers=["codex", "gemini"]))
        mine = self.write(".agents/skills/epiflow-compagnon/SKILL.md", "a moi\n")
        rep = self.run_export(cfg(providers=["claude"]))
        self.assertTrue(mine.exists())
        self.assertNotIn(self.SKILL, rep.pruned)


class SafetyTest(ExportTestCase):
    def test_refuses_clone_as_target(self):
        watched = [REPO_ROOT / p for p in ("CLAUDE.md", ".claude/skills", ".claude/agents")]
        before = [p.exists() for p in watched]
        with self.assertRaises(ExportError) as cm:
            run(REPO_ROOT, cfg(), CATALOG, dry_run=True)
        self.assertIn("clone", str(cm.exception))
        self.assertEqual([p.exists() for p in watched], before)
        # via un lien symbolique vers le clone
        link = self.tmp / "lien-clone"
        link.symlink_to(REPO_ROOT, target_is_directory=True)
        with self.assertRaises(ExportError):
            run(link, cfg(), CATALOG, dry_run=True)

    def test_unreadable_output_root_is_clean_error(self):
        import os
        if os.geteuid() == 0:
            self.skipTest("root ignore les permissions")
        root = self.project / ".agents" / "agents"
        root.mkdir(parents=True)
        root.chmod(0)
        self.addCleanup(root.chmod, 0o755)
        with self.assertRaises(ExportError) as cm:
            self.run_export(cfg(), dry_run=True)
        self.assertIn(".agents/agents", str(cm.exception))

    def test_refuses_missing_or_file_project(self):
        with self.assertRaises(ExportError) as cm:
            run(self.tmp / "absent", cfg(), CATALOG)
        self.assertIn("absent", str(cm.exception))
        f = self.tmp / "fichier"
        f.write_text("x")
        with self.assertRaises(ExportError):
            run(f, cfg(), CATALOG)

    def test_missing_config_key(self):
        for key in ("niveau", "guidage", "autonomie", "ticket_source", "providers", "include", "exclude"):
            c = cfg()
            del c[key]
            with self.subTest(key=key), self.assertRaises(ExportError) as cm:
                self.run_export(c)
            self.assertIn(key, str(cm.exception))
        self.assertEqual(files_of(self.project), [])

    def test_unknown_provider(self):
        with self.assertRaises(ExportError) as cm:
            self.run_export(cfg(providers=["vscode"]))
        self.assertIn("claude", str(cm.exception))
        self.assertEqual(files_of(self.project), [])

    def test_symlinked_output_root_outside_project_not_followed(self):
        outside = self.tmp / "ailleurs"
        outside.mkdir()
        (self.project / ".claude").symlink_to(outside, target_is_directory=True)
        rep = self.run_export(cfg())
        self.assertEqual(files_of(outside), [])
        self.assertTrue(any(".claude" in w for w in rep.warnings))
        self.assertTrue((self.project / "CLAUDE.md").exists())

    def test_symlinked_output_root_outside_not_pruned(self):
        outside = self.tmp / "ailleurs"
        gen = outside / "agents" / "epiflow-old.md"
        gen.parent.mkdir(parents=True)
        gen.write_text("---\nname: x\n---\n<!-- epiflow:generated -->\nb\n", encoding="utf-8")
        (self.project / ".claude").symlink_to(outside, target_is_directory=True)
        self.run_export(cfg())
        self.assertTrue(gen.exists())

    def test_symlinked_target_file_not_replaced(self):
        outside = self.tmp / "cible.md"
        content = "---\nname: x\n---\n<!-- epiflow:generated -->\nold\n"
        outside.write_text(content, encoding="utf-8")
        rel = ".claude/agents/epiflow-pedagogue.md"
        (self.project / rel).parent.mkdir(parents=True)
        (self.project / rel).symlink_to(outside)
        rep = self.run_export(cfg())
        self.assertTrue((self.project / rel).is_symlink())
        self.assertEqual(outside.read_text(encoding="utf-8"), content)
        self.assertTrue(any(rel in w for w in rep.warnings))
        # deselectionne : le lien n'est pas elague non plus
        self.run_export(cfg(exclude=["pedagogue"]))
        self.assertTrue((self.project / rel).is_symlink())

    def test_symlinked_context_file_untouched(self):
        outside = self.tmp / "regles.md"
        outside.write_text("perso\n", encoding="utf-8")
        (self.project / "CLAUDE.md").symlink_to(outside)
        rep = self.run_export(cfg())
        self.assertEqual(outside.read_text(encoding="utf-8"), "perso\n")
        self.assertTrue((self.project / "CLAUDE.md").is_symlink())
        self.assertTrue(any("CLAUDE.md" in w for w in rep.warnings))

    def test_adapter_outputs_stay_under_output_roots(self):
        cat = load_catalog(CATALOG)
        for name, adapter in ADAPTERS.items():
            self.assertTrue(adapter.output_roots, name)
            for it in cat.items.values():
                for out in adapter.convert(it, it.body):
                    self.assertTrue(any(out.path.startswith(r + "/epiflow-") for r in adapter.output_roots),
                                    (name, out.path))
            adapter.drain_warnings()

    def test_output_roots_values(self):
        self.assertEqual(ADAPTERS["claude"].output_roots, (".claude/skills", ".claude/agents"))
        self.assertEqual(ADAPTERS["gemini"].output_roots, (".agents/skills", ".agents/agents"))
        self.assertEqual(ADAPTERS["codex"].output_roots, (".agents/skills", ".codex/agents"))


class DryRunTest(ExportTestCase):
    def test_dry_run_writes_nothing(self):
        self.write("CLAUDE.md", "perso\n")
        before = tree_hash(self.project)
        rep = self.run_export(cfg("avancé", ["claude", "gemini", "codex"]), dry_run=True)
        self.assertEqual(tree_hash(self.project), before)
        self.assertIn("CLAUDE.md", rep.written)
        self.assertIn(".codex/agents/epiflow-pedagogue.toml", rep.written)

    def test_dry_run_reports_prune_without_removing(self):
        self.run_export(cfg("avancé"))
        before = tree_hash(self.project)
        rep = self.run_export(cfg("débutant"), dry_run=True)
        self.assertEqual(rep.pruned, [".claude/skills/epiflow-pr-github/SKILL.md"])
        self.assertEqual(tree_hash(self.project), before)

    def test_dry_run_same_report_as_real_run(self):
        dry = self.run_export(cfg("avancé", ["claude", "codex"]), dry_run=True)
        real = self.run_export(cfg("avancé", ["claude", "codex"]))
        self.assertEqual(dry, real)


class WarningsTest(ExportTestCase):
    def test_adapter_warnings_copied_to_report(self):
        cat = self.tmp / "cat"
        shutil.copytree(CATALOG, cat)
        skill = cat / "skills" / "compagnon" / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        skill.write_text(text.replace("level: débutant\n",
                                      "level: débutant\noverrides:\n  claude:\n    bogus-field: 1\n", 1),
                         encoding="utf-8")
        rep = self.run_export(cfg(providers=["claude", "gemini"]), catalog=cat)
        self.assertEqual(sum("bogus-field" in w for w in rep.warnings), 1)
        rep2 = self.run_export(cfg(providers=["gemini"]), catalog=cat)
        self.assertFalse(any("bogus-field" in w for w in rep2.warnings))


class MatrixTest(ExportTestCase):
    def test_matrix_provider_by_level_expected_tree(self):
        for provider, tree in TREES.items():
            for level in ("débutant", "intermédiaire", "avancé"):
                with self.subTest(provider=provider, level=level):
                    shutil.rmtree(self.project)
                    self.project.mkdir()
                    rep = self.run_export(cfg(level, [provider]))
                    expected = list(tree["base"]) + [tree["context"]]
                    if level != "débutant":
                        expected += tree["pr"]
                    self.assertEqual(files_of(self.project), sorted(expected))
                    self.assertEqual(sorted(rep.written), sorted(expected))
                    self.assertEqual(rep.unchanged, [])
                    self.assertEqual(rep.pruned, [])
                    # contenus identiques aux fichiers dores quand ils existent
                    for rel in expected:
                        if rel == tree["context"]:
                            continue
                        sub = rel.split("/", 1)[1]
                        golden = FIX / "expected" / provider / sub
                        if golden.exists():
                            self.assertEqual((self.project / rel).read_text(encoding="utf-8"),
                                             golden.read_text(encoding="utf-8"), rel)

    def test_multiple_providers_in_one_run(self):
        self.run_export(cfg("avancé", ["claude", "gemini", "codex"]))
        expected = []
        for tree in TREES.values():
            expected += tree["base"] + tree["pr"] + [tree["context"]]
        # codex et gemini (Antigravity) partagent .agents/skills et AGENTS.md : ecrits une fois
        self.assertEqual(files_of(self.project), sorted(set(expected)))


REAL_CATALOG = REPO_ROOT / "catalog"
IMPLEMENTER_SLUGS = {"rapide": "rapide", "équilibré": "equilibre", "puissant": "puissant"}
_NAME = re.compile(r"epiflow-[a-z0-9]+(?:-[a-z0-9]+)*")


def exported(project, provider):
    """{nom exporte: (type, chemin relatif)} pour les racines d'un fournisseur."""
    adapter = ADAPTERS[provider]
    out = {}
    for rel in files_of(project):
        p = PurePosixPath(rel)
        for root in adapter.output_roots:
            if rel.startswith(root + "/"):
                if p.name == "SKILL.md":
                    out[p.parent.name] = ("skill", rel)
                else:
                    out[p.name.split(".")[0]] = ("agent", rel)
    return out


def model_of(text):
    m = re.search(r'^model(?:: | = ")([^"\n]+)"?$', text, re.M)
    return m.group(1) if m else None


class OrchestrationExportTest(ExportTestCase):
    """Vrai catalogue : implementeurs par palier effectif, lecteurs, repli sequentiel."""

    def export_real(self, provider, level="avancé", **kw):
        shutil.rmtree(self.project)
        self.project.mkdir()
        rep = run(self.project, cfg(level, [provider], **kw), REAL_CATALOG)
        return rep, exported(self.project, provider)

    def read(self, rel):
        return (self.project / rel).read_text(encoding="utf-8")

    def test_three_implementers_generated_per_provider(self):
        for provider, adapter in ADAPTERS.items():
            with self.subTest(provider=provider):
                _, names = self.export_real(provider)
                got = sorted(n for n in names if n.startswith("epiflow-implementeur"))
                want = sorted("epiflow-implementeur-" + IMPLEMENTER_SLUGS[t] for t in TIERS)
                self.assertEqual(got, want)
                self.assertNotIn("epiflow-implementeur", names)
                for n in got:
                    self.assertEqual(names[n][0], "agent")
        _, names = self.export_real("claude")
        self.assertEqual(sorted(n for n in names if n.startswith("epiflow-implementeur")),
                         ["epiflow-implementeur-equilibre", "epiflow-implementeur-puissant",
                          "epiflow-implementeur-rapide"])
        _, names = self.export_real("gemini")
        self.assertEqual(sorted(n for n in names if n.startswith("epiflow-implementeur")),
                         ["epiflow-implementeur-equilibre", "epiflow-implementeur-puissant",
                          "epiflow-implementeur-rapide"])

    def test_implementers_map_each_tier_to_its_model(self):
        for provider, adapter in ADAPTERS.items():
            with self.subTest(provider=provider):
                _, names = self.export_real(provider)
                models = {}
                for n, (_, rel) in names.items():
                    if n.startswith("epiflow-implementeur-"):
                        models[n] = model_of(self.read(rel))
                self.assertEqual(len(models), 3)
                for tier in TIERS:
                    n = "epiflow-implementeur-" + IMPLEMENTER_SLUGS[tier]
                    self.assertEqual(models[n], adapter.tier_models[tier])

    def test_readers_use_rapide_tier(self):
        for provider, adapter in ADAPTERS.items():
            with self.subTest(provider=provider):
                _, names = self.export_real(provider)
                for n in ("epiflow-lecteur-ticket", "epiflow-lecteur-code"):
                    self.assertEqual(names[n][0], "agent")
                    self.assertEqual(model_of(self.read(names[n][1])), adapter.tier_models["rapide"])

    def test_workflow_names_existing_agents(self):
        for provider in ADAPTERS:
            for ticket in ("jira", "github", "trello", "aucune"):
                with self.subTest(provider=provider, ticket=ticket):
                    _, names = self.export_real(provider, ticket=ticket)
                    body = self.read(names["epiflow-workflow-orchestration"][1])
                    mentioned = set(_NAME.findall(body))
                    self.assertTrue(mentioned)
                    self.assertEqual(mentioned - set(names), set())
                    self.assertTrue(any(n.startswith("epiflow-implementeur-") for n in mentioned))
                    # le fichier de contexte ne cite que des elements exportes
                    context = self.read(ADAPTERS[provider].context_file)
                    self.assertEqual(set(_NAME.findall(context)) - set(names), set())

    def test_workflow_without_implementer_names_none(self):
        _, names = self.export_real("claude", level="intermédiaire",
                                    include=["workflow-orchestration", "pr-github",
                                             "lecteur-ticket", "lecteur-code"])
        self.assertNotIn("epiflow-implementeur-rapide", names)
        body = self.read(names["epiflow-workflow-orchestration"][1])
        self.assertEqual(set(_NAME.findall(body)) - set(names), set())

    def test_excluded_readers_leave_no_reference(self):
        for provider in ADAPTERS:
            with self.subTest(provider=provider):
                _, names = self.export_real(provider, exclude=["lecteur-ticket", "lecteur-code"])
                self.assertNotIn("epiflow-lecteur-ticket", names)
                body = self.read(names["epiflow-workflow-orchestration"][1])
                self.assertNotIn("epiflow-lecteur", body)
                self.assertIn("Read the ticket yourself", body)
                self.assertIn("Explore the code concerned yourself", body)
                self.assertEqual(set(_NAME.findall(body)) - set(names), set())
                self.assertTrue(any(n.startswith("epiflow-implementeur-") for n in _NAME.findall(body)))

    def test_excluded_implementer_leaves_no_delegation(self):
        for provider in ADAPTERS:
            with self.subTest(provider=provider):
                _, names = self.export_real(provider, exclude=["implementeur"])
                self.assertFalse(any(n.startswith("epiflow-implementeur") for n in names))
                body = self.read(names["epiflow-workflow-orchestration"][1])
                self.assertNotIn("epiflow-implementeur", body)
                self.assertNotIn("Delegate the implementation", body)
                self.assertNotIn("- none:", body)
                self.assertIn("implement the approved plan yourself", body)
                self.assertIn("epiflow-lecteur-ticket", body)
                self.assertEqual(set(_NAME.findall(body)) - set(names), set())

    def test_sequential_fallback_has_no_agent_references_and_no_agents_emitted(self):
        for provider, adapter in ADAPTERS.items():
            with self.subTest(provider=provider), mock.patch.object(adapter, "supports_subagents", False):
                rep, names = self.export_real(provider)
                self.assertEqual([n for n, (kind, _) in names.items() if kind == "agent"], [])
                self.assertIn("epiflow-workflow-orchestration", names)
                self.assertIn("epiflow-pr-github", names)
                for rel in files_of(self.project):
                    text = self.read(rel)
                    self.assertNotIn("epiflow-lecteur", text, rel)
                    self.assertNotIn("epiflow-implementeur", text, rel)
                    self.assertEqual(set(_NAME.findall(text)) - set(names), set(), rel)
                body = self.read(names["epiflow-workflow-orchestration"][1])
                self.assertIn("yourself", body)
        # l'attribut est restaure : les agents reviennent
        _, names = self.export_real("claude")
        self.assertIn("epiflow-lecteur-ticket", names)

    def test_expand_items_derives_copies(self):
        cat = load_catalog(REAL_CATALOG)
        impl = cat.items[("agent", "implementeur")]
        reader = cat.items[("agent", "lecteur-code")]
        out = export.expand_items(ADAPTERS["gemini"], [reader, impl])
        self.assertEqual([(i.name, i.tier) for i in out],
                         [("lecteur-code", "rapide"),
                          ("implementeur-rapide", "rapide"),
                          ("implementeur-equilibre", "équilibré"),
                          ("implementeur-puissant", "puissant")])
        for derived in out[1:]:
            self.assertFalse(derived.expand_tiers)
            self.assertEqual(derived.body, impl.body)
            self.assertNotEqual(derived.description, impl.description)
        self.assertEqual(len({d.description for d in out[1:]}), 3)
        # l'element du catalogue n'est pas modifie
        self.assertEqual(impl.name, "implementeur")
        self.assertIsNone(impl.tier)
        self.assertTrue(impl.expand_tiers)

    def test_real_catalog_export_is_idempotent(self):
        self.export_real("gemini")
        h = tree_hash(self.project)
        rep = run(self.project, cfg("avancé", ["gemini"]), REAL_CATALOG)
        self.assertEqual(rep.written, [])
        self.assertEqual(tree_hash(self.project), h)


class ModuleTest(unittest.TestCase):
    def test_repo_root(self):
        self.assertEqual(export.REPO_ROOT, REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
