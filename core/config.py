"""Lecture, ecriture et validation de epiflow.yml (reglages de l'etudiant)."""

import shlex
import unicodedata
from pathlib import Path

from adapters import ADAPTERS
from core import yamlmini
from core.catalog import LEVELS

GUIDAGES = ("explique", "guide", "fait")
AUTONOMIES = ("suggère", "valide", "autonome")
TICKET_SOURCES = ("jira", "github", "trello", "aucune")
KEYS = ("niveau", "guidage", "autonomie", "ticket_source", "providers", "include", "exclude")

HEADER = (
    "# EpiFlow : réglages de votre projet.\n"
    "# Modifiez une valeur puis relancez : %s\n"
    "# niveau : débutant | intermédiaire | avancé\n"
    "# guidage : explique | guide | fait\n"
    "# autonomie : suggère | valide | autonome\n"
    "# ticket_source : jira | github | trello | aucune\n"
    "# providers : claude | gemini (Antigravity agy) | codex (une ou plusieurs)\n"
    "# include / exclude : noms d'éléments du catalogue à ajouter ou à retirer\n"
)


class ConfigError(Exception):
    """Configuration invalide (message en francais)."""


def _fold(text):
    """Minuscules sans accents (comparaison tolerante)."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def canonical(value, valid):
    """Valeur canonique (accentuee) pour une saisie : normalisee en NFC, et acceptee
    sans accents ni casse. Une valeur inconnue est retournee normalisee, telle quelle."""
    if not isinstance(value, str):
        return value
    v = unicodedata.normalize("NFC", value).strip()
    if v in valid:
        return v
    folded = _fold(v)
    for candidate in valid:
        if _fold(candidate) == folded:
            return candidate
    return v


def load(path):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError("%s : fichier illisible (%s)" % (path, e))
    try:
        data = yamlmini.loads(text)
    except yamlmini.YamlError as e:
        raise ConfigError("%s : %s" % (path, e))
    if not isinstance(data, dict):
        raise ConfigError("%s : un mapping est attendu" % path)
    return data


def export_command(project):
    """Commande reelle (chemins absolus) pour reexporter depuis le projet."""
    launcher = Path(__file__).resolve().parent.parent / "epiflow.py"
    return "python3 %s --project %s --export-only" % (
        shlex.quote(str(launcher)), shlex.quote(str(Path(project).resolve())))


def write(path, cfg):
    body = yamlmini.dumps({k: cfg[k] for k in KEYS})
    header = HEADER % export_command(Path(path).resolve().parent)
    Path(path).write_text(header + body, encoding="utf-8")


def default_for(level, catalog=None):
    if catalog is None:
        from core.catalog import load_catalog
        catalog = load_catalog(Path(__file__).resolve().parent.parent / "catalog")
    level = canonical(level, LEVELS)
    if level not in LEVELS:
        raise ConfigError("niveau inconnu '%s' (valeurs : %s)" % (level, ", ".join(LEVELS)))
    d = (catalog.levels.get(level) or {}).get("defaults") or {}
    return {
        "niveau": level,
        "guidage": d.get("guidage", "explique"),
        "autonomie": d.get("autonomie", "suggère"),
        "ticket_source": "aucune",
        "providers": [],
        "include": [],
        "exclude": [],
    }


def _choice(cfg, key, valid):
    if key in cfg:
        cfg[key] = canonical(cfg[key], valid)
    if cfg.get(key) not in valid:
        raise ConfigError("%s inconnu : '%s' (valeurs : %s)" % (key, cfg.get(key), ", ".join(valid)))


def validate(cfg, catalog):
    for key in KEYS:
        if key not in cfg:
            raise ConfigError("réglage manquant : '%s'" % key)
    _choice(cfg, "niveau", LEVELS)
    _choice(cfg, "guidage", GUIDAGES)
    _choice(cfg, "autonomie", AUTONOMIES)
    _choice(cfg, "ticket_source", TICKET_SOURCES)
    for key in ("providers", "include", "exclude"):
        if not isinstance(cfg[key], list) or not all(isinstance(v, str) for v in cfg[key]):
            raise ConfigError("%s doit être une liste de noms" % key)
    providers = sorted(ADAPTERS)
    for p in cfg["providers"]:
        if p not in providers:
            raise ConfigError("providers inconnu : '%s' (valeurs : %s)" % (p, ", ".join(providers)))
    names = sorted({name for (_, name) in catalog.items})
    for key in ("include", "exclude"):
        for n in cfg[key]:
            if n not in names:
                raise ConfigError("%s : élément inconnu '%s' (valeurs : %s)" % (key, n, ", ".join(names)))
