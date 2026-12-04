"""Adaptateur Codex (OpenAI Codex CLI)."""

import json

from adapters.base import GENERATED_MARK, Adapter, Output, build_fields, markdown_document, register

# Confirme le 2026-12-03 : Codex scanne .agents/skills du repertoire courant jusqu'a la racine
# du depot ; SKILL.md exige name et description en frontmatter YAML.
# Source : https://developers.openai.com/codex/skills (redirige vers
# https://learn.chatgpt.com/docs/build-skills) ; recoupe avec le depot openai/codex
# (codex-rs/app-server/tests/suite/v2/skills_list.rs, codex-rs/skills/src/parser.rs).
CODEX_SKILLS_DIR = ".agents/skills"

# Confirme le 2026-12-03 d'apres https://developers.openai.com/codex/models (redirige vers
# https://learn.chatgpt.com/docs/models) et l'exemple de https://developers.openai.com/codex/subagents.
# Deux paliers peuvent partager un modele (fusionnes par effective_tiers()).
# gpt-6-luna (agents rapides, cibles) et gpt-6.2-sol (agents equilibres du quotidien) sont
# confirmes par la documentation officielle. model_reasoning_effort (low, medium, high, xhigh,
# max, ultra) n'est pas emis par defaut.
# TODO(verify) : l'identifiant gpt-6.2-astra (nom affiche "GPT-6.2 Astra", travaux exigeants)
# ne vient que d'une page resumee, pas de la page officielle des modeles ; voir
# docs/provider-verification.md.
TIER_MODELS = {
    "rapide": "gpt-6-luna",  # agents rapides, cibles
    "équilibré": "gpt-6.2-sol",  # agents equilibres du quotidien
    "puissant": "gpt-6.2-astra",  # travaux exigeants
}

# Agents : fichiers TOML .codex/agents/*.toml (name, description, developer_instructions
# obligatoires ; model et model_reasoning_effort optionnels).
# Schema confirme le 2026-12-03 : https://developers.openai.com/codex/subagents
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
    output_roots = (CODEX_SKILLS_DIR, ".codex/agents")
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
