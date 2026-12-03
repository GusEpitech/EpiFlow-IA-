# Verification des fournisseurs (Codex)

Verifie le 2026-12-03.

Confirme :
- Skills de projet : `.agents/skills/<nom>/SKILL.md`, frontmatter `name` et `description` (https://developers.openai.com/codex/skills ; depot openai/codex).
- Agents : `.codex/agents/*.toml`, `name`, `description`, `developer_instructions` obligatoires, `model` et `model_reasoning_effort` optionnels, la valeur du fichier l'emporte (https://developers.openai.com/codex/subagents ; depot openai/codex, `agent_role_config.rs`).

Non recoupe (TODO(verify)) :
- Les noms de modeles `gpt-6-luna`, `gpt-6.2-sol`, `gpt-6.2-astra` viennent des pages de documentation (redirigees vers learn.chatgpt.com) ; les exemples du depot openai/codex citent encore `gpt-5.x`. La disponibilite depend du plan et du client.
- Le choix palier -> modele (rapide = luna, equilibre = sol, puissant = astra) est une decision du projet.
