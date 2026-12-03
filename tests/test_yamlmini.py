import unittest

from core import yamlmini
from core.yamlmini import YamlError


class TestYamlMini(unittest.TestCase):
    def test_nested_mapping(self):
        self.assertEqual(
            yamlmini.loads("a:\n  b: 1\n  c: [x, y]\n"),
            {"a": {"b": 1, "c": ["x", "y"]}},
        )

    def test_block_list_and_comments(self):
        text = "# en-tete\nitems:\n  - un\n  - deux  # c\nflag: true\nrien: null\n"
        self.assertEqual(
            yamlmini.loads(text),
            {"items": ["un", "deux"], "flag": True, "rien": None},
        )

    def test_accents_and_quotes(self):
        d = yamlmini.loads('niveau: "débutant"\nguidage: explique\nx: \'a # b\'\n')
        self.assertEqual(d, {"niveau": "débutant", "guidage": "explique", "x": "a # b"})

    def test_roundtrip(self):
        d = {
            "profil": {"niveau": "débutant", "guidage": "explique", "age": 3},
            "providers": ["claude", "codex"],
            "actif": False,
            "vide": None,
            "liste_vide": [],
        }
        self.assertEqual(yamlmini.loads(yamlmini.dumps(d)), d)

    def test_error_has_line_number(self):
        with self.assertRaises(YamlError) as cm:
            yamlmini.loads("a: 1\n\tb: 2\n")
        self.assertIn("ligne 2", str(cm.exception))
        with self.assertRaises(YamlError) as cm:
            yamlmini.loads("a: 1\nmalformed\n")
        self.assertIn("ligne 2", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
