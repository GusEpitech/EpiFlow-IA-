"""Chargement du catalogue neutre (skills, agents, workflows) et selection par niveau."""

from dataclasses import dataclass, field
from pathlib import Path

from core import yamlmini

LEVELS = ("débutant", "intermédiaire", "avancé")
TIERS = ("rapide", "équilibré", "puissant")  # ordre croissant de puissance
# suffixe sans accent des agents derives par palier (expand_tiers)
TIER_SLUGS = {"rapide": "rapide", "équilibré": "equilibre", "puissant": "puissant"}

_KINDS = (
    ("skill", "skills"),
    ("agent", "agents"),
    ("workflow", "workflows"),
)


class CatalogError(Exception):
    """Erreur de catalogue ; le message (en francais) nomme le fichier fautif."""


@dataclass
class Item:
    kind: str
    name: str
    description: str
    level: str
    tier: "str | None"
    expand_tiers: bool
    overrides: dict
    body: str
    source: Path


@dataclass
class Catalog:
    items: dict = field(default_factory=dict)
    levels: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)


def _read_yaml(path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise CatalogError("%s : fichier illisible (%s)" % (path, e))
    try:
        data = yamlmini.loads(text)
    except yamlmini.YamlError as e:
        raise CatalogError("%s : %s" % (path, e))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CatalogError("%s : un mapping est attendu" % path)
    return data


def _split_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise CatalogError("%s : frontmatter manquant (--- attendu en premiere ligne)" % path)
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            meta = "\n".join(lines[1:i])
            body = "\n".join(lines[i + 1:]).strip("\n") + "\n"
            try:
                data = yamlmini.loads(meta)
            except yamlmini.YamlError as e:
                raise CatalogError("%s : frontmatter invalide (%s)" % (path, e))
            if not isinstance(data, dict):
                raise CatalogError("%s : frontmatter invalide" % path)
            return data, body
    raise CatalogError("%s : frontmatter non ferme (--- manquant)" % path)


def _load_item(kind, path, expected_name):
    meta, body = _split_frontmatter(path)
    for key in ("name", "description", "level"):
        if not meta.get(key):
            raise CatalogError("%s : champ obligatoire manquant : %s" % (path, key))
    name = str(meta["name"])
    if name != expected_name:
        raise CatalogError("%s : le nom '%s' ne correspond pas a '%s'" % (path, name, expected_name))
    if meta["level"] not in LEVELS:
        raise CatalogError("%s : niveau invalide '%s' (valeurs : %s)" % (path, meta["level"], ", ".join(LEVELS)))
    tier = meta.get("tier")
    expand = meta.get("expand_tiers", False)
    if tier is not None and tier not in TIERS:
        raise CatalogError("%s : palier invalide '%s' (valeurs : %s)" % (path, tier, ", ".join(TIERS)))
    if expand not in (True, False):
        raise CatalogError("%s : expand_tiers doit etre true ou false" % path)
    if (tier is not None or expand) and kind != "agent":
        raise CatalogError("%s : tier / expand_tiers sont reserves aux agents" % path)
    if tier is not None and expand:
        raise CatalogError("%s : tier et expand_tiers sont exclusifs" % path)
    overrides = meta.get("overrides") or {}
    if not isinstance(overrides, dict):
        raise CatalogError("%s : overrides doit etre un mapping" % path)
    return Item(kind, name, str(meta["description"]), meta["level"], tier, bool(expand), overrides, body, path)


def load_catalog(root):
    root = Path(root)
    items = {}
    for kind, dirname in _KINDS:
        d = root / dirname
        if not d.is_dir():
            continue
        if kind == "skill":
            for sub in sorted(p for p in d.iterdir() if p.is_dir()):
                f = sub / "SKILL.md"
                if f.is_file():
                    items[(kind, sub.name)] = _load_item(kind, f, sub.name)
        else:
            for f in sorted(d.glob("*.md")):
                items[(kind, f.stem)] = _load_item(kind, f, f.stem)

    levels = _read_yaml(root / "levels.yml")
    settings = _read_yaml(root / "settings.yml")

    by_name = {}
    for (_, name), it in items.items():
        by_name.setdefault(name, it)
    first_level = {}
    for lvl in LEVELS:
        entry = levels.get(lvl)
        if not isinstance(entry, dict):
            raise CatalogError("%s : niveau '%s' manquant" % (root / "levels.yml", lvl))
        for name in entry.get("items") or []:
            if name not in by_name:
                raise CatalogError("%s : l'element '%s' (niveau %s) n'existe pas dans le catalogue"
                                   % (root / "levels.yml", name, lvl))
            first_level.setdefault(name, lvl)
    for name, lvl in first_level.items():
        it = by_name[name]
        if it.level != lvl:
            raise CatalogError("%s : niveau '%s' different de levels.yml ('%s' pour '%s')"
                               % (it.source, it.level, lvl, name))
    return Catalog(items, levels, settings)


def select_items(catalog, level, include, exclude):
    if level not in LEVELS:
        raise CatalogError("niveau inconnu '%s' (valeurs : %s)" % (level, ", ".join(LEVELS)))
    valid = sorted({name for (_, name) in catalog.items})
    for name in list(include) + list(exclude):
        if name not in valid:
            raise CatalogError("element inconnu '%s' (valides : %s)" % (name, ", ".join(valid)))
    wanted = list(catalog.levels[level].get("items") or [])
    for name in include:
        if name not in wanted:
            wanted.append(name)
    wanted = [n for n in wanted if n not in exclude]
    return [it for (_, n), it in sorted(catalog.items.items()) if n in wanted]
