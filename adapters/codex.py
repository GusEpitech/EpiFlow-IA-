"""Adaptateur Codex (OpenAI Codex CLI)."""

import json

from adapters.base import GENERATED_MARK, Adapter, Output, build_fields, markdown_document, register

# TODO(verify) : repertoire des skills de projet non confirme, a valider en Task 6b.
CODEX_SKILLS_DIR = ".agents/skills"

# TODO(verify) : noms de modeles provisoires, a remplir en Task 6b.
# Deux paliers peuvent partager un modele (fusionnes par effective_tiers()).
TIER_MODELS = {
    "rapide": "gpt-5-codex-mini",
    "équilibré": "gpt-5-codex",
    "puissant": "gpt-5-codex",
}

# Agents : fichiers TOML .codex/agents/*.toml (name, description, developer_instructions
# obligatoires ; model et model_reasoning_effort optionnels).
AGENT_FIELDS = {"name", "description", "developer_instructions", "model", "model_reasoning_effort"}
# Skills : seuls name et description (meme forme markdown que les autres adaptateurs).
SKILL_FIELDS = {"name", "description"}


def toml_basic_string(text):
    """Chaine TOML basique (guillemets doubles), echappee."""
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append("\\u%04X" % ord(ch))
        else:
            out.append(ch)
    return '"%s"' % "".join(out)


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return json.dumps(value)
    return toml_basic_string(str(value))


def toml_multiline(text):
    """Chaine multiligne : litterale (''') si possible, sinon basique echappee."""
    has_ctrl = any((ord(c) < 0x20 and c not in "\n\t") or ord(c) == 0x7F for c in text)
    if "'''" not in text and not has_ctrl:
        # un retour a la ligne initial juste apres ''' est ignore par TOML
        return "'''\n%s'''" % text
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch in "\n\t":
            out.append(ch)
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append("\\u%04X" % ord(ch))
        else:
            out.append(ch)
    return '"""\n%s"""' % "".join(out)


@register
class CodexAdapter(Adapter):
    name = "codex"
    display_name = "Codex"
    context_file = "AGENTS.md"
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = AGENT_FIELDS
    skill_fields = SKILL_FIELDS
    # developer_instructions vient du corps : non surchargeable
    managed_fields = frozenset({"name", "description", "developer_instructions"})

    def convert(self, item, rendered_body):
        if item.kind != "agent":  # skills et workflows
            name, content = markdown_document(self, item, rendered_body)
            return [Output("%s/%s/SKILL.md" % (CODEX_SKILLS_DIR, name), content, False)]
        name, fields = build_fields(self, item)
        lines = ["# %s" % GENERATED_MARK]
        for key, value in fields.items():
            lines.append("%s = %s" % (key, toml_value(value)))
        lines.append("developer_instructions = %s" % toml_multiline(rendered_body))
        return [Output(".codex/agents/%s.toml" % name, "\n".join(lines) + "\n", False)]
