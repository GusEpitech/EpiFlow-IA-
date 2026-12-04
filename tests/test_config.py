import tempfile
import unittest
from pathlib import Path

import adapters  # noqa: F401
from core import config
from core.catalog import load_catalog
from core.config import ConfigError

CATALOG = Path(__file__).parent / "fixtures" / "catalog_min"


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.cat = load_catalog(CATALOG)

    def test_beginner_defaults_explique_suggere(self):
        d = config.default_for("débutant", self.cat)
        self.assertEqual((d["guidage"], d["autonomie"]), ("explique", "suggère"))
        self.assertEqual((d["ticket_source"], d["providers"], d["include"], d["exclude"]), ("aucune", [], [], []))

    def test_levels_defaults_intermediate_advanced(self):
        i = config.default_for("intermédiaire", self.cat)
        a = config.default_for("avancé", self.cat)
        self.assertEqual((i["guidage"], i["autonomie"]), ("guide", "valide"))
        self.assertEqual((a["guidage"], a["autonomie"]), ("fait", "valide"))
        self.assertEqual(config.default_for("avancé")["guidage"], "fait")

    def test_write_load_roundtrip_with_french_header(self):
        cfg = config.default_for("débutant", self.cat)
        cfg["providers"] = ["claude"]
        cfg["include"] = ["pr-github"]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "epiflow.yml"
            config.write(p, cfg)
            self.assertTrue(p.read_text(encoding="utf-8").startswith("# EpiFlow"))
            self.assertEqual(config.load(p), cfg)

    def test_header_has_real_export_command(self):
        import shlex
        cfg = config.default_for("débutant", self.cat)
        cfg["providers"] = ["claude"]
        repo = Path(config.__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as t:
            proj = Path(t) / "mon projet"
            proj.mkdir()
            config.write(proj / "epiflow.yml", cfg)
            text = (proj / "epiflow.yml").read_text(encoding="utf-8")
            expected = "python3 %s --project %s --export-only" % (
                shlex.quote(str(repo / "epiflow.py")), shlex.quote(str(proj.resolve())))
            self.assertIn(expected, text)
            self.assertNotIn("relancez : python3 epiflow.py", text)
            self.assertEqual(config.load(proj / "epiflow.yml"), cfg)

    def test_canonical_accepts_nfd_and_unaccented(self):
        import unicodedata
        nfd = unicodedata.normalize("NFD", "débutant")
        self.assertNotEqual(nfd, "débutant")
        self.assertEqual(config.canonical(nfd, config.LEVELS), "débutant")
        for raw, valid, want in (("debutant", config.LEVELS, "débutant"), ("Intermediaire", config.LEVELS, "intermédiaire"),
                                 ("avance", config.LEVELS, "avancé"), ("suggere", config.AUTONOMIES, "suggère"),
                                 ("explique", config.GUIDAGES, "explique")):
            self.assertEqual(config.canonical(raw, valid), want)
        self.assertEqual(config.canonical("zzz", config.LEVELS), "zzz")

    def test_validate_normalizes_values_in_place(self):
        cfg = config.default_for("débutant", self.cat)
        cfg["providers"] = ["claude"]
        cfg["niveau"], cfg["autonomie"] = "avance", "suggere"
        config.validate(cfg, self.cat)
        self.assertEqual((cfg["niveau"], cfg["autonomie"]), ("avancé", "suggère"))

    def test_default_for_accepts_unaccented(self):
        self.assertEqual(config.default_for("debutant", self.cat)["niveau"], "débutant")

    def test_validate_errors_name_key_and_values(self):
        base = config.default_for("débutant", self.cat)
        base["providers"] = ["claude"]
        config.validate(base, self.cat)
        for key, bad, valid in (("niveau", "expert", "avancé"), ("guidage", "x", "explique"),
                                ("autonomie", "x", "suggère"), ("ticket_source", "x", "trello"),
                                ("providers", ["x"], "claude"), ("include", ["zzz"], "pedagogue"),
                                ("exclude", ["zzz"], "compagnon")):
            cfg = dict(base)
            cfg[key] = bad
            with self.assertRaises(ConfigError) as cm:
                config.validate(cfg, self.cat)
            self.assertIn(key, str(cm.exception))
            self.assertIn(valid, str(cm.exception))
