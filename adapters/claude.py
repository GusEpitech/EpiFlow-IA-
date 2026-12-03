"""Adaptateur Claude Code."""

from adapters.base import GENERATED_MARK, Adapter, Output, frontmatter, register
from core.templating import provider_overrides

# Alias de modeles Claude Code : sonnet, opus, haiku (fable aussi), ou ID complet.
# Source : Claude Code docs, https://code.claude.com/docs/en/sub-agents (via Context7), 2026-12-03.
TIER_MODELS = {
    "rapide": "haiku",
    "équilibré": "sonnet",
    "puissant": "opus",
}

# Champs de frontmatter natifs (skills + agents), meme source et date.
NATIVE_FIELDS = {
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools", "disallowed-tools",
    "disallowedTools", "tools", "model", "effort", "context", "agent", "background",
    "hooks", "paths", "shell", "metadata", "license", "compatibility", "permissionMode",
    "maxTurns", "skills", "mcpServers", "memory", "isolation", "color",
}
_MANAGED = {"name", "description"}


@register
class ClaudeAdapter(Adapter):
    name = "claude"
    context_file = "CLAUDE.md"
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = NATIVE_FIELDS

    def convert(self, item, rendered_body):
        name = "epiflow-" + item.name
        fields = {"name": name, "description": item.description}
        is_agent = item.kind == "agent"
        if is_agent:
            model = self.model_for(item)
            if model:
                fields["model"] = model
        for key, value in provider_overrides(item, self.name).items():
            if key in self.native_fields and key not in _MANAGED:
                fields[key] = value
            elif key in _MANAGED:
                self.warn("%s : champ '%s' géré par EpiFlow, override ignoré" % (item.source, key))
            else:
                self.warn("%s : champ '%s' non supporté par Claude Code, ignoré" % (item.source, key))
        if is_agent:
            path = ".claude/agents/%s.md" % name
        else:  # skills et workflows
            path = ".claude/skills/%s/SKILL.md" % name
        content = "%s\n<!-- %s -->\n%s" % (frontmatter(fields), GENERATED_MARK, rendered_body)
        if not content.endswith("\n"):
            content += "\n"
        return [Output(path, content, False)]
