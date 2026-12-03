"""Adaptateur Gemini CLI."""

from adapters.base import Adapter, Output, markdown_document, register

# Source : Gemini CLI docs (via Context7, depot google-gemini/gemini-cli :
# docs/core/subagents.md, docs/cli/creating-skills.md, docs/reference/configuration.md),
# verifie le 2026-12-03.
# La doc ne cite que deux modeles distincts (flash-preview, pro-preview) : rapide et
# équilibré partagent donc le meme modele et seront fusionnes par effective_tiers().
TIER_MODELS = {
    "rapide": "gemini-3-flash-preview",
    "équilibré": "gemini-3-flash-preview",
    "puissant": "gemini-3-pro-preview",
}

# Skills : seuls name et description sont lus par Gemini CLI.
SKILL_FIELDS = {"name", "description"}
# Agents : champs documentes du frontmatter (corps = prompt systeme).
AGENT_FIELDS = {
    "name", "description", "kind", "tools", "mcpServers", "model",
    "temperature", "max_turns", "timeout_mins",
}


@register
class GeminiAdapter(Adapter):
    name = "gemini"
    display_name = "Gemini CLI"
    context_file = "GEMINI.md"
    output_roots = (".gemini/skills", ".gemini/agents")
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = AGENT_FIELDS
    skill_fields = SKILL_FIELDS

    def convert(self, item, rendered_body):
        name, content = markdown_document(self, item, rendered_body)
        if item.kind == "agent":
            path = ".gemini/agents/%s.md" % name
        else:  # skills et workflows
            path = ".gemini/skills/%s/SKILL.md" % name
        return [Output(path, content, False)]
