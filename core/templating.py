"""Templating a l'export : variables {{x}} et blocs d'override par fournisseur.

Reste neutre vis-a-vis des fournisseurs : recoit un nom de fournisseur et ne fait
que garder ou retirer des blocs.
"""

import re

from core.catalog import TIER_SLUGS, TIERS

# Agent du catalogue decline en un implementeur par palier effectif (expand_tiers).
IMPLEMENTER = "implementeur"
# Difficulte de tache couverte par chaque palier (prompt, en anglais).
TIER_HINTS = {
    "rapide": "mechanical or small changes (one file, a rename, a simple fix, a straightforward test)",
    "équilibré": "typical multi-file features that follow existing patterns, with their tests",
    "puissant": "design-heavy or risky changes (new architecture, tricky algorithms, memory or "
                "concurrency issues, security, wide refactors)",
}

_BLOCK = re.compile(r"<!--\s*epiflow:([\w-]+)\s*-->(.*?)<!--\s*/epiflow:\1\s*-->", re.S)
_VAR = re.compile(r"\\\{\{|\{\{\s*([\w]+)\s*\}\}")


_MARKER = re.compile(r"<!--\s*/?epiflow:[^>]*-->")


class SettingsError(ValueError):
    """Reglage manquant ou invalide (message en francais)."""


class BlockError(ValueError):
    """Bloc d'override non apparie ou mal imbrique (message en francais)."""


class UnknownVariableError(Exception):
    """Variable de template inconnue (message en francais)."""


def provider_overrides(item, provider):
    value = item.overrides.get(provider) if item.overrides else None
    return dict(value) if isinstance(value, dict) else {}


def _strip_blocks(item, body, provider, supports_subagents, installed_agents):
    """Garde ou retire les blocs : <fournisseur>, sequential / subagents, et
    if-<agent> / ifnot-<agent> selon que l'agent du catalogue est installe."""
    def repl(m):
        name = m.group(1)
        if name == "sequential":
            keep = not supports_subagents
        elif name == "subagents":
            keep = supports_subagents
        elif name.startswith(("if-", "ifnot-")):
            if installed_agents is None:
                raise SettingsError("%s : le bloc epiflow:%s exige la liste des agents installes"
                                    % (item.source, name))
            negate, agent = name.split("-", 1)
            keep = (agent in installed_agents) != (negate == "ifnot")
        else:
            keep = name == provider
        if not keep:
            return ""
        return _strip_blocks(item, m.group(2), provider, supports_subagents, installed_agents)
    return _BLOCK.sub(repl, body)


def _need(settings, key):
    value = settings.get(key)
    if value is None or value == "":
        raise SettingsError("reglage manquant : '%s'" % key)
    return value


def _text(catalog_settings, section, key):
    texts = catalog_settings.get(section) or {}
    if key not in texts:
        raise SettingsError("valeur invalide pour '%s' : '%s' (valeurs : %s)"
                            % (section, key, ", ".join(texts)))
    return texts[key]


def _variables(item, settings, catalog_settings):
    guidage = _need(settings, "guidage")
    autonomie = _need(settings, "autonomie")
    niveau = _need(settings, "niveau")
    ticket = _need(settings, "ticket_source")
    instructions = catalog_settings.get("ticket_instructions") or {}
    if ticket == "aucune":
        ticket_text = instructions.get("aucune") or catalog_settings.get("ticket_fallback", "")
    elif ticket in instructions:
        ticket_text = instructions[ticket]
    else:
        raise SettingsError("valeur invalide pour 'ticket_source' : '%s' (valeurs : %s)"
                            % (ticket, ", ".join(instructions)))
    return {
        "guidage": guidage,
        "autonomie": autonomie,
        "niveau": niveau,
        "ticket_source": ticket,
        "guidage_text": _text(catalog_settings, "guidage", guidage),
        "autonomie_text": _text(catalog_settings, "autonomie", autonomie),
        "ticket_instructions": ticket_text,
    }


def implementer_agents(item, tiers):
    """Liste des implementeurs installes, du moins au plus puissant, avec la difficulte
    de tache de chacun. tiers : paliers effectifs du fournisseur ([] : aucun)."""
    if tiers is None:
        raise SettingsError("%s : {{implementer_agents}} exige la liste des paliers des implementeurs"
                            % item.source)
    for tier in tiers:
        if tier not in TIERS:
            raise SettingsError("palier inconnu '%s' (valeurs : %s)" % (tier, ", ".join(TIERS)))
    if not tiers:
        return "- none: no implementer sub-agent is installed, so implement the approved plan yourself."
    lines = []
    for tier in sorted(set(tiers), key=TIERS.index):
        lines.append("- `epiflow-%s-%s`: %s." % (IMPLEMENTER, TIER_SLUGS[tier], TIER_HINTS[tier]))
    return "\n".join(lines)


def render(item, provider, settings, catalog_settings, supports_subagents=True, implementer_tiers=None,
           installed_agents=None):
    """installed_agents : noms (sans prefixe) des agents du catalogue exportes pour ce
    fournisseur ; exige seulement si le corps contient un bloc if-/ifnot-."""
    body = _strip_blocks(item, item.body, provider, supports_subagents, installed_agents)
    stray = _MARKER.search(body)
    if stray:
        raise BlockError("%s : marqueur de bloc non apparie ou mal imbrique : %s"
                         % (item.source, stray.group(0)))
    values = _variables(item, settings, catalog_settings)

    def repl(m):
        if m.group(1) is None:
            return "{{"
        name = m.group(1)
        if name == "implementer_agents":  # calcule seulement si utilise
            return implementer_agents(item, implementer_tiers)
        if name not in values:
            raise UnknownVariableError("%s : variable inconnue {{%s}}" % (item.source, name))
        return str(values[name])
    return _VAR.sub(repl, body)
