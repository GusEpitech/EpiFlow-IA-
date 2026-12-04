# Vérification des fournisseurs (Codex, Antigravity)

Vérifié le 2026-12-03.

## Codex

Confirmé :
- Skills de projet : `.agents/skills/<nom>/SKILL.md`, frontmatter `name` et `description` (https://developers.openai.com/codex/skills ; dépôt openai/codex).
- Agents : `.codex/agents/*.toml`, `name`, `description`, `developer_instructions` obligatoires, `model` et `model_reasoning_effort` optionnels, la valeur du fichier l'emporte (https://developers.openai.com/codex/subagents ; dépôt openai/codex, `agent_role_config.rs`).
- Modèles `gpt-6-luna` (agents rapides, ciblés) et `gpt-6.2-sol` (agents équilibrés du quotidien) : documentation officielle des modèles.
- `model_reasoning_effort` accepte `low`, `medium`, `high`, `xhigh`, `max`, `ultra` (EpiFlow ne l'émet pas par défaut).

Non recoupé (TODO(verify)) :
- L'identifiant `gpt-6.2-astra` (nom affiché « GPT-6.2 Astra », travaux exigeants) ne vient que d'une page résumée. La disponibilité dépend du plan et du client.
- Le choix palier -> modèle (rapide = luna, équilibré = sol, puissant = astra) est une décision du projet.

## Antigravity (`agy`, fournisseur `gemini`)

Antigravity CLI remplace Gemini CLI depuis le 2026-06-18 (comptes gratuits, Pro et Ultra). Gemini CLI ne reste utilisable qu'avec des clés d'API payantes.

Confirmé (documentation officielle, antigravity.google/docs) :
- Skills de projet : `.agents/skills/<nom>/SKILL.md` (et non `.gemini/skills`), frontmatter `description` obligatoire, `name` optionnel.
- Sous-agents : `.agents/agents/<nom>.md`, frontmatter YAML `name` et `description` obligatoires, `tools` et `model` optionnels, le corps est le prompt système.
- Contexte : `AGENTS.md` et `GEMINI.md` sont lus (espace de travail et dossiers parents) ; EpiFlow écrit dans `AGENTS.md`.
- Champ `model` : `inherit` (défaut), `flash`, `pro`.
- Hydrogen est le modèle par défaut des comptes Free et Plus ; Neon et Carbon exigent un abonnement payant Pro ou plus. EpiFlow utilise des alias pour ne pas épingler un identifiant que l'étudiant n'aurait pas.

Non vérifié :
- La sortie exacte de la commande `agy models`.
- Si `model` accepte des identifiants gemini-4-* concrets (EpiFlow n'en émet pas).
- Quel modèle gemini-4 se cache derrière `flash` et `pro`.
- Le choix palier -> alias (rapide et équilibré = `flash`, puissant = `pro`) est une décision du projet.

## Chemins partagés

Codex et Antigravity écrivent tous deux `.agents/skills/epiflow-<nom>/SKILL.md` et la section gérée de `AGENTS.md`. Contenu identique : écrit une fois. Contenu différent : export annulé avant toute écriture (voir providers.md).
