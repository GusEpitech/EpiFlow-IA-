import unittest

from core import managed
from core.managed import END, START, ManagedSectionError, is_generated, upsert_section


def outside(text):
    """Texte hors de la section geree : (avant le debut, apres la fin)."""
    s = text.index(START)
    e = text.index(END) + len(END)
    return text[:s], text[e:]


class MarkerDetectionTest(unittest.TestCase):
    def test_inline_mention_is_preserved(self):
        user = "Ne touchez pas a `%s` ni a %s dans ce fichier.\n" % (START, END)
        out = upsert_section(user, "Body\n")
        self.assertTrue(out.startswith(user))
        self.assertEqual(out.count("\n%s\n" % START), 1)
        again = upsert_section(out, "Body2\n")
        self.assertTrue(again.startswith(user))
        self.assertIn("Body2", again)
        self.assertNotIn("Body\n", again)

    def test_unclosed_fence_before_markers_raises(self):
        user = "Notes\n```\ncode jamais ferme\n%s\nancien\n%s\n" % (START, END)
        with self.assertRaises(ManagedSectionError) as cm:
            upsert_section(user, "x\n")
        self.assertIn("```", str(cm.exception))

    def test_unclosed_fence_without_markers_raises_instead_of_appending(self):
        for fence in ("```", "~~~"):
            with self.assertRaises(ManagedSectionError):
                upsert_section("Notes\n%s\ncode\n" % fence, "x\n")

    def test_inline_backticks_are_not_a_fence(self):
        out = upsert_section("```inline```\n", "x\n")
        self.assertIn(START, out)

    def test_indented_code_is_not_a_fence(self):
        out = upsert_section("    ```\n code\n", "x\n")
        self.assertIn(START, out)

    def test_fence_with_three_space_indent_is_a_fence(self):
        with self.assertRaises(ManagedSectionError):
            upsert_section("   ```\ncode\n", "x\n")

    def test_tilde_fence_may_have_backticks_in_info(self):
        with self.assertRaises(ManagedSectionError):
            upsert_section("~~~ a`b\ncode\n", "x\n")

    def test_longer_closer_closes_fence(self):
        user = "```\n%s\n%s\n`````\napres\n" % (START, END)
        out = upsert_section(user, "Body\n")
        self.assertTrue(out.startswith(user))

    def test_shorter_closer_does_not_close(self):
        with self.assertRaises(ManagedSectionError):
            upsert_section("````\ncode\n```\n", "x\n")

    def test_unclosed_fence_after_valid_section_still_idempotent(self):
        base = upsert_section("Notes\n", "x\n")
        user = base + "\n```\nfin ouverte\n"
        again = upsert_section(user, "x\n")
        self.assertEqual(again, user)
        self.assertEqual(again.count(START), 1)

    def test_closed_fence_idempotent(self):
        user = "```\ncode\n```\n"
        once = upsert_section(user, "x\n")
        self.assertEqual(upsert_section(once, "x\n"), once)

    def test_marker_in_fence_is_ignored(self):
        for fence in ("```", "~~~"):
            user = "Exemple :\n%s\n%s\nx\n%s\n%s\napres\n" % (fence, START, END, fence)
            out = upsert_section(user, "Body\n")
            self.assertTrue(out.startswith(user), out)
            self.assertEqual(upsert_section(out, "B2\n").count("B2"), 1)

    def test_marker_line_with_surrounding_whitespace(self):
        text = "a\n  %s  \nold\n%s \nz\n" % (START, END)
        out = upsert_section(text, "new\n")
        self.assertIn("new", out)
        self.assertNotIn("old", out)
        self.assertTrue(out.endswith("\nz\n"))

    def test_crlf_file_gets_crlf_section(self):
        user = "# Titre\r\nnotes\r\n"
        out = upsert_section(user, "l1\nl2\n")
        self.assertTrue(out.startswith(user))
        self.assertNotIn("\n", out.replace("\r\n", ""))
        again = upsert_section(out, "l3\n")
        self.assertNotIn("\n", again.replace("\r\n", ""))
        self.assertIn("l3", again)


class UpsertSectionTest(unittest.TestCase):
    def test_markers_values(self):
        self.assertEqual(START, "<!-- epiflow:start -->")
        self.assertEqual(END, "<!-- epiflow:end -->")

    def test_upsert_creates_section_in_empty_file(self):
        for existing in (None, ""):
            out = upsert_section(existing, "Hello\n")
            self.assertEqual(out, "%s\nHello\n%s\n" % (START, END))

    def test_upsert_appends_to_file_without_markers(self):
        user = "# Mon projet\n\nNotes perso.\n"
        out = upsert_section(user, "Body\n")
        self.assertTrue(out.startswith(user))
        self.assertIn("%s\nBody\n%s" % (START, END), out)
        # pas de retour a la ligne final : le contenu utilisateur reste un prefixe exact
        out2 = upsert_section("no newline", "Body\n")
        self.assertTrue(out2.startswith("no newline"))

    def test_upsert_preserves_user_content_byte_identical(self):
        user = "# Titre\r\n\r\nAvant  \t\n"
        first = upsert_section(user, "v1\n")
        before1, after1 = outside(first)
        # on ajoute du contenu utilisateur apres la section, puis on met a jour
        edited = first + "\nApres, ecrit par l'etudiant\r\néè\n"
        second = upsert_section(edited, "v2 tout autre\nligne 2\n")
        before2, after2 = outside(second)
        eb, ea = outside(edited)
        self.assertEqual(before2.encode("utf-8"), eb.encode("utf-8"))
        self.assertEqual(after2.encode("utf-8"), ea.encode("utf-8"))
        self.assertEqual(before1, before2)
        self.assertTrue(first.startswith(user))

    def test_upsert_replaces_existing_section(self):
        existing = "intro\n%s\nold body\nold 2\n%s\noutro\n" % (START, END)
        out = upsert_section(existing, "new body\n")
        self.assertEqual(out, "intro\n%s\nnew body\n%s\noutro\n" % (START, END))
        self.assertNotIn("old body", out)

    def test_upsert_idempotent(self):
        once = upsert_section("user\n", "b\n")
        self.assertEqual(upsert_section(once, "b\n"), once)

    def test_body_without_trailing_newline(self):
        out = upsert_section(None, "b")
        self.assertEqual(out, "%s\nb\n%s\n" % (START, END))

    def test_damaged_markers_raise_and_file_untouched(self):
        cases = [
            "x\n%s\nbody\n" % START,  # seulement le debut
            "x\nbody\n%s\n" % END,  # seulement la fin
            "x\n%s\nbody\n%s\n" % (END, START),  # fin avant debut
            "%s\na\n%s\n%s\nb\n%s\n" % (START, END, START, END),  # section dupliquee
            "%s\n%s\na\n%s\n" % (START, START, END),  # debut duplique
        ]
        for existing in cases:
            with self.subTest(existing=existing):
                copy = str(existing)
                with self.assertRaises(ManagedSectionError) as cm:
                    upsert_section(existing, "new\n")
                self.assertEqual(existing, copy)
                self.assertIn("marqueur", str(cm.exception).lower())

    def test_body_containing_marker_rejected(self):
        with self.assertRaises(ManagedSectionError):
            upsert_section(None, "oops %s\n" % END)


class IsGeneratedTest(unittest.TestCase):
    def test_markdown_after_frontmatter(self):
        self.assertTrue(is_generated("---\nname: x\n---\n<!-- epiflow:generated -->\nbody\n"))

    def test_markdown_after_long_frontmatter(self):
        fm = "\n".join("k%d: v" % i for i in range(20))
        self.assertTrue(is_generated("---\n%s\n---\n<!-- epiflow:generated -->\nbody\n" % fm))

    def test_toml_first_line_comment(self):
        self.assertTrue(is_generated('# epiflow:generated\nname = "x"\n'))

    def test_crlf(self):
        self.assertTrue(is_generated("---\r\nname: x\r\n---\r\n<!-- epiflow:generated -->\r\nbody\r\n"))

    def test_user_files_are_not_generated(self):
        self.assertFalse(is_generated(""))
        self.assertFalse(is_generated("# My skill\nhand written\n"))
        self.assertFalse(is_generated("---\nname: x\n---\nbody\n"))

    def test_mark_deep_in_body_is_not_header(self):
        body = "\n".join(["line"] * 10) + "\n<!-- epiflow:generated -->\n"
        self.assertFalse(is_generated("---\nname: x\n---\n" + body))
        self.assertFalse(is_generated(body))

    def test_module_exports(self):
        self.assertTrue(issubclass(managed.ManagedSectionError, Exception))


if __name__ == "__main__":
    unittest.main()
