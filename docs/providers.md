# Fournisseurs : Claude Code, Gemini CLI, Codex

EpiFlow écrit le même catalogue dans le format de chaque outil. Ce document donne les chemins exacts, ce que chaque outil sait faire et ce qui n'est pas encore vérifié.

## Résumé

| | Claude Code | Gemini CLI | Codex |
|---|---|---|---|
| Valeur de `--provider` | `claude` | `gemini` | `codex` |
| Skills et workflows | `.claude/skills/epiflow-<nom>/SKILL.md` | `.gemini/skills/epiflow-<nom>/SKILL.md` | `.agents/skills/epiflow-<nom>/SKILL.md` |
| Agents | `.claude/agents/epiflow-<nom>.md` | `.gemini/agents/epiflow-<nom>.md` | `.codex/agents/epiflow-<nom>.toml` |
| Fichier de contexte | `CLAUDE.md` | `GEMINI.md` | `AGENTS.md` |
| Sous-agents | oui | oui | oui |

Dans le fichier de contexte, EpiFlow n'écrit que la section entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->`.

## Abandonner un fournisseur

Le nettoyage d'EpiFlow porte sur tous les fournisseurs : si vous cessez d'en utiliser un, ses fichiers `epiflow-*` générés (skills et agents) sont supprimés au prochain export. Seule la section de son fichier de contexte reste : supprimez à la main la section entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->` de son fichier de contexte (`CLAUDE.md`, `GEMINI.md` ou `AGENTS.md`).

## Les paliers de modèles

Les agents du catalogue demandent un **palier** et non un modèle précis : `rapide`, `équilibré` ou `puissant`. Chaque adaptateur traduit le palier en modèle de son outil. Ainsi, quand un nom de modèle change, une seule ligne du code d'EpiFlow est à corriger.

| Palier | Claude Code | Gemini CLI | Codex |
|---|---|---|---|
| rapide | `haiku` | `gemini-3-flash-preview` | `gpt-6-luna` |
| équilibré | `sonnet` | `gemini-3-flash-preview` | `gpt-6.2-sol` |
| puissant | `opus` | `gemini-3-pro-preview` | `gpt-6.2-astra` |

Utilisés ainsi :

- `lecteur-ticket` et `lecteur-code` : palier `rapide` (lecture seule, économique).
- `implementeur` : un agent par palier **réellement distinct** (`epiflow-implementeur-rapide`, `-equilibre`, `-puissant`), pour que le workflow choisisse selon la difficulté de la tâche.

**Cas de Gemini.** Sa documentation ne cite que deux modèles distincts. Les paliers `rapide` et `équilibré` pointent donc vers le même modèle et sont fusionnés : Gemini reçoit **2 implémenteurs** (équilibré et puissant) au lieu de 3.

## Le repli séquentiel

Si un fournisseur ne savait pas déléguer à des sous-agents, EpiFlow n'exporterait aucun agent pour lui et le workflow garderait ses passages « séquentiels » : l'IA lit le ticket, explore le code et écrit le code elle-même, dans le même ordre. Les trois fournisseurs actuels gèrent les sous-agents, mais le même repli s'applique aussi à un agent absent de votre niveau (par exemple si vous avez exclu `lecteur-code`).

## Ce qui n'est pas vérifié

Soyons honnêtes :

- **Codex** : le chemin des skills (`.agents/skills`) et le format des agents (TOML) sont confirmés. Mais les noms de modèles `gpt-6-luna`, `gpt-6.2-sol` et `gpt-6.2-astra` sont marqués `TODO(verify)` dans le code : ils viennent de la documentation en ligne, pas d'un recoupement avec le dépôt officiel, et leur disponibilité dépend de votre abonnement. Si un nom ne fonctionne pas chez vous, il peut être corrigé dans `adapters/codex.py`. Détails : [provider-verification.md](provider-verification.md).
- **Gemini** : les identifiants `gemini-3-flash-preview` et `gemini-3-pro-preview` sont des noms de préversion, susceptibles de changer.
- **Claude Code** : les alias `haiku`, `sonnet`, `opus` sont ceux de la documentation officielle.

Les choix « palier vers modèle » restent des décisions du projet : vous pouvez les adapter.
