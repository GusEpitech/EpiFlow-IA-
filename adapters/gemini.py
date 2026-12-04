"""Adaptateur Antigravity CLI (`agy`), qui remplace Gemini CLI depuis le 2026-06-18.

L'identifiant de fournisseur reste `gemini` (compatibilite avec les epiflow.yml existants)."""

from adapters.base import Adapter, Output, markdown_document, register

# Source : documentation officielle Antigravity (antigravity.google/docs), verifiee le 2026-12-03.
# - skills de projet : .agents/skills/<nom>/SKILL.md (frontmatter : description obligatoire,
#   name optionnel) ; le dossier est le meme que celui de Codex ;
# - sous-agents : .agents/agents/<nom>.md (frontmatter YAML name et description obligatoires,
#   tools et model optionnels ; le corps est le prompt systeme) ;
# - contexte : AGENTS.md et GEMINI.md sont tous deux lus (espace de travail et parents).
# Le champ `model` documente accepte `inherit` (defaut), `flash` et `pro`. Ces alias evitent
# d'epingler un identifiant que l'etudiant n'aurait pas (Hydrogen est le modele par defaut des
# comptes Free/Plus ; Neon et Carbon exigent un abonnement Pro ou plus). rapide et équilibré
# partagent donc le meme alias (deux agents distincts, meme modele : pas de fusion).
TIER_MODELS = {
    "rapide": "flash",
    "équilibré": "flash",
    "puissant": "pro",
}

# Skills : name et description.
SKILL_FIELDS = {"name", "description"}
# Agents : champs documentes du frontmatter (corps = prompt systeme).
AGENT_FIELDS = {"name", "description", "tools", "model"}

MODEL_ALIASES = {"inherit", "flash", "pro"}

SKILLS_DIR = ".agents/skills"
AGENTS_DIR = ".agents/agents"


@register
class GeminiAdapter(Adapter):
    name = "gemini"
    display_name = "Antigravity (agy)"
    context_file = "AGENTS.md"
    output_roots = (SKILLS_DIR, AGENTS_DIR)
    tier_models = TIER_MODELS
    supports_subagents = True
    native_fields = AGENT_FIELDS
    skill_fields = SKILL_FIELDS

    def override_error(self, key, value):
        if key == "model" and value not in MODEL_ALIASES:
            return "modèle '%s' invalide pour %s (valeurs : %s)" % (
                value, self.display_name, ", ".join(sorted(MODEL_ALIASES)))
        return None

    def convert(self, item, rendered_body):
        name, content = markdown_document(self, item, rendered_body)
        if item.kind == "agent":
            path = "%s/%s.md" % (AGENTS_DIR, name)
        else:  # skills et workflows
            path = "%s/%s/SKILL.md" % (SKILLS_DIR, name)
        return [Output(path, content, False)]
