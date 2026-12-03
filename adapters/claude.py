"""Adaptateur Claude Code."""

from adapters.base import Adapter, Output, markdown_document, register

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


@register
class ClaudeAdapter(Adapter):
    name = "claude"
    display_name = "Claude Code"
    context_file = "CLAUDE.md"
    output_roots = (".claude/skills", ".claude/agents")
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = NATIVE_FIELDS

    def convert(self, item, rendered_body):
        name, content = markdown_document(self, item, rendered_body)
        if item.kind == "agent":
            path = ".claude/agents/%s.md" % name
        else:  # skills et workflows
            path = ".claude/skills/%s/SKILL.md" % name
        return [Output(path, content, False)]
