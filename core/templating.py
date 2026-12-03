"""Templating a l'export : variables {{x}} et blocs d'override par fournisseur.

Reste neutre vis-a-vis des fournisseurs : recoit un nom de fournisseur et ne fait
que garder ou retirer des blocs.
"""

import re

_BLOCK = re.compile(r"<!--\s*epiflow:([\w-]+)\s*-->(.*?)<!--\s*/epiflow:\1\s*-->", re.S)
_VAR = re.compile(r"\\\{\{|\{\{\s*([\w]+)\s*\}\}")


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
        return m.group(2) if keep else ""
    return _BLOCK.sub(repl, body)


def _variables(item, settings, catalog_settings):
    guidage = settings.get("guidage", "")
    autonomie = settings.get("autonomie", "")
    ticket = settings.get("ticket_source") or "aucune"
    instructions = (catalog_settings.get("ticket_instructions") or {})
    ticket_text = instructions.get(ticket)
    if ticket_text is None or ticket == "aucune":
        ticket_text = instructions.get("aucune") or catalog_settings.get("ticket_fallback", "")
    return {
        "guidage": guidage,
        "autonomie": autonomie,
        "niveau": settings.get("niveau", ""),
        "ticket_source": ticket,
        "guidage_text": (catalog_settings.get("guidage") or {}).get(guidage, ""),
        "autonomie_text": (catalog_settings.get("autonomie") or {}).get(autonomie, ""),
        "ticket_instructions": ticket_text,
    }


def render(item, provider, settings, catalog_settings, supports_subagents=True):
    body = _strip_blocks(item.body, provider, supports_subagents)
    values = _variables(item, settings, catalog_settings)

    def repl(m):
        if m.group(1) is None:
            return "{{"
        name = m.group(1)
        if name not in values:
            raise UnknownVariableError("%s : variable inconnue {{%s}}" % (item.source, name))
        return str(values[name])
    return _VAR.sub(repl, body)
