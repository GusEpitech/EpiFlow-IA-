"""Fichiers geres par EpiFlow : section delimitee dans les fichiers de contexte
(CLAUDE.md, GEMINI.md, AGENTS.md) et detection de l'en-tete des fichiers generes.

Neutre vis-a-vis des fournisseurs : ne manipule que du texte.
"""

from adapters.base import GENERATED_MARK

START = "<!-- epiflow:start -->"
END = "<!-- epiflow:end -->"

# Formes exactes de la ligne d'en-tete produite par les adaptateurs
# (commentaire markdown apres le frontmatter, commentaire TOML en premiere ligne).
_HEADER_LINES = frozenset({"<!-- %s -->" % GENERATED_MARK, "# %s" % GENERATED_MARK})
_HEAD = 5  # nombre de lignes examinees en tete de fichier


class ManagedSectionError(Exception):
    """Marqueurs de section abimes ou dupliques (message en francais)."""


def _block(body):
    if not body.endswith("\n"):
        body += "\n"
    return "%s\n%s%s" % (START, body, END)


def upsert_section(existing, body):
    """Ajoute ou remplace la section EpiFlow. Le texte hors marqueurs est conserve
    a l'octet pres ; le fichier est cree (contenu retourne) s'il est absent."""
    if START in body or END in body:
        raise ManagedSectionError("le contenu de la section contient un marqueur EpiFlow")
    if not existing:
        return _block(body) + "\n"
    n_start, n_end = existing.count(START), existing.count(END)
    if n_start == 0 and n_end == 0:
        sep = "\n" if existing.endswith("\n") else "\n\n"
        return existing + sep + _block(body) + "\n"
    if n_start != 1 or n_end != 1:
        raise ManagedSectionError(
            "marqueurs de section EpiFlow abimes ou dupliques (%d '%s', %d '%s') : "
            "corrigez le fichier a la main (une seule paire debut/fin) puis relancez l'export"
            % (n_start, START, n_end, END))
    s, e = existing.index(START), existing.index(END)
    if e < s:
        raise ManagedSectionError(
            "marqueurs de section EpiFlow abimes : '%s' apparait avant '%s' ; "
            "corrigez le fichier a la main puis relancez l'export" % (END, START))
    return existing[:s] + _block(body) + existing[e + len(END):]


def is_generated(content):
    """Vrai si le fichier porte l'en-tete EpiFlow : ligne exacte dans les premieres
    lignes, ou juste apres le frontmatter (qui peut etre long)."""
    lines = content.splitlines()
    candidates = lines[:_HEAD]
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                candidates = candidates + lines[i + 1:i + 2]
                break
    return any(line.strip() in _HEADER_LINES for line in candidates)
