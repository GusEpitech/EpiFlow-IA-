"""Adaptateur Gemini CLI."""

from adapters.base import GENERATED_MARK, Adapter, Output, frontmatter, register
from core.templating import provider_overrides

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
_MANAGED = {"name", "description"}


@register
class GeminiAdapter(Adapter):
    name = "gemini"
    context_file = "GEMINI.md"
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = AGENT_FIELDS

    def convert(self, item, rendered_body):
        name = "epiflow-" + item.name
        fields = {"name": name, "description": item.description}
        is_agent = item.kind == "agent"
        allowed = AGENT_FIELDS if is_agent else SKILL_FIELDS
        if is_agent:
            model = self.model_for(item)
            if model:
                fields["model"] = model
        for key, value in provider_overrides(item, self.name).items():
            if key in _MANAGED:
                self.warn("%s : champ '%s' géré par EpiFlow, override ignoré" % (item.source, key))
            elif key in allowed:
                fields[key] = value
            else:
                self.warn("%s : champ '%s' non supporté par Gemini CLI, ignoré" % (item.source, key))
        if is_agent:
            path = ".gemini/agents/%s.md" % name
        else:  # skills et workflows
            path = ".gemini/skills/%s/SKILL.md" % name
        content = "%s\n<!-- %s -->\n%s" % (frontmatter(fields), GENERATED_MARK, rendered_body)
        if not content.endswith("\n"):
            content += "\n"
        return [Output(path, content, False)]
