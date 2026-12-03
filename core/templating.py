"""Templating a l'export : variables {{x}} et blocs d'override par fournisseur.

Reste neutre vis-a-vis des fournisseurs : recoit un nom de fournisseur et ne fait
que garder ou retirer des blocs.
"""

import re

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


def _strip_blocks(body, provider, supports_subagents):
    def repl(m):
        name = m.group(1)
        if name == "sequential":
            keep = not supports_subagents
        elif name == "subagents":
            keep = supports_subagents
        else:
            keep = name == provider
        if not keep:
            return ""
        return _strip_blocks(m.group(2), provider, supports_subagents)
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


def render(item, provider, settings, catalog_settings, supports_subagents=True):
    body = _strip_blocks(item.body, provider, supports_subagents)
    stray = _MARKER.search(body)
    if stray:
        raise BlockError("%s : marqueur de bloc non apparie ou mal imbrique : %s"
                         % (item.source, stray.group(0)))
    values = _variables(item, settings, catalog_settings)

    def repl(m):
        if m.group(1) is None:
            return "{{"
        name = m.group(1)
        if name not in values:
            raise UnknownVariableError("%s : variable inconnue {{%s}}" % (item.source, name))
        return str(values[name])
    return _VAR.sub(repl, body)
