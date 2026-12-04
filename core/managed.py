"""Fichiers geres par EpiFlow : section delimitee dans les fichiers de contexte
(CLAUDE.md, AGENTS.md) et detection de l'en-tete des fichiers generes.

Neutre vis-a-vis des fournisseurs : ne manipule que du texte.
"""

import re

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


# CommonMark : au plus 3 espaces d'indentation, puis 3+ ` ou 3+ ~ (la ligne d'ouverture
# d'un bloc ` ne contient pas d'autre `). 4+ espaces : code indente, jamais un bloc.
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def _marker_lines(text):
    """Positions (debut, fin) des marqueurs seuls sur leur ligne et hors blocs de code
    delimites (``` ou ~~~). Retourne (starts, ends, ouvert) ou `ouvert` est la position
    du bloc de code encore ouvert en fin de fichier (None si tous sont fermes)."""
    starts, ends = [], []
    fence = None  # (caractere, longueur) du bloc ouvert
    fence_pos = None
    pos = 0
    for line in text.splitlines(True):
        stripped = line.strip()
        offset = pos + line.index(stripped) if stripped else pos
        pos += len(line)
        m = _FENCE.match(line.rstrip("\r\n"))
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            ch, n = m.group(1)[0], len(m.group(1))
            if fence is None:
                fence = (ch, n)
                fence_pos = offset
                continue
            if ch == fence[0] and n >= fence[1] and not m.group(2).strip():
                fence = None
                continue
        if fence is not None:
            continue
        if stripped == START:
            starts.append((offset, offset + len(START)))
        elif stripped == END:
            ends.append((offset, offset + len(END)))
    return starts, ends, (fence_pos if fence is not None else None)


def _uses_crlf(text):
    crlf = text.count("\r\n")
    return crlf > text.count("\n") - crlf


def upsert_section(existing, body):
    """Ajoute ou remplace la section EpiFlow. Le texte hors marqueurs est conserve
    a l'octet pres ; le fichier est cree (contenu retourne) s'il est absent. Seuls les
    marqueurs seuls sur leur ligne, hors bloc de code, comptent. Un fichier en CRLF
    recoit la section en CRLF."""
    if START in body or END in body:
        raise ManagedSectionError("le contenu de la section contient un marqueur EpiFlow")
    crlf = bool(existing) and _uses_crlf(existing)

    def fmt(text):
        return text.replace("\n", "\r\n") if crlf else text

    if not existing:
        return _block(body) + "\n"
    starts, ends, open_fence = _marker_lines(existing)
    if open_fence is not None and (not starts and not ends or
                                   START in existing[open_fence:] or END in existing[open_fence:]):
        # ajouter ou chercher les marqueurs dans un bloc de code ouvert casserait le fichier
        raise ManagedSectionError(
            "un bloc de code (```) ouvert n'est jamais refermé dans ce fichier : "
            "fermez-le avec ``` puis relancez l'export")
    n_start, n_end = len(starts), len(ends)
    if n_start == 0 and n_end == 0:
        sep = "\n" if existing.endswith("\n") else "\n\n"
        return existing + fmt(sep + _block(body) + "\n")
    if n_start != 1 or n_end != 1:
        raise ManagedSectionError(
            "marqueurs de section EpiFlow abimes ou dupliques (%d '%s', %d '%s') : "
            "corrigez le fichier a la main (une seule paire debut/fin) puis relancez l'export"
            % (n_start, START, n_end, END))
    s, e = starts[0][0], ends[0][1]
    if ends[0][0] < starts[0][0]:
        raise ManagedSectionError(
            "marqueurs de section EpiFlow abimes : '%s' apparait avant '%s' ; "
            "corrigez le fichier a la main puis relancez l'export" % (END, START))
    return existing[:s] + fmt(_block(body)) + existing[e:]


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
