# Fournisseurs : Claude Code, Antigravity, Codex

EpiFlow écrit le même catalogue dans le format de chaque outil. Ce document donne les chemins exacts, ce que chaque outil sait faire et ce qui n'est pas encore vérifié.

## Résumé

| | Claude Code | Antigravity (`agy`) | Codex |
|---|---|---|---|
| Valeur de `--provider` | `claude` | `gemini` | `codex` |
| Skills et workflows | `.claude/skills/epiflow-<nom>/SKILL.md` | `.agents/skills/epiflow-<nom>/SKILL.md` | `.agents/skills/epiflow-<nom>/SKILL.md` |
| Agents | `.claude/agents/epiflow-<nom>.md` | `.agents/agents/epiflow-<nom>.md` | `.codex/agents/epiflow-<nom>.toml` |
| Fichier de contexte | `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` |
| Sous-agents | oui | oui | oui |

Dans le fichier de contexte, EpiFlow n'écrit que la section entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->`.

**Antigravity remplace Gemini CLI.** Google a remplacé Gemini CLI par Antigravity CLI (`agy`) le 18 juin 2026 pour les comptes gratuits, Pro et Ultra. La valeur de `--provider` reste `gemini` pour ne pas casser les `epiflow.yml` existants. Gemini CLI lui-même ne reste utilisable qu'avec des clés d'API payantes et n'est plus ciblé par EpiFlow. Antigravity lit aussi `GEMINI.md`, mais EpiFlow écrit dans `AGENTS.md`.

## Codex et Antigravity : chemins partagés

Codex et Antigravity lisent tous deux `.agents/skills/` et `AGENTS.md`. Quand vous configurez les deux fournisseurs :

- si le contenu à écrire pour un chemin est **identique**, le fichier est écrit une seule fois (pas de conflit, pas d'avertissement) ;
- si le contenu **diffère** (par exemple un workflow qui liste 3 implémenteurs pour Codex et 2 pour Antigravity), l'export est **annulé avant toute écriture**, avec une erreur qui nomme le chemin et les deux fournisseurs. La section gérée de `AGENTS.md` n'a qu'une paire de marqueurs : elle ne peut pas contenir deux versions, la même règle s'applique donc ;
- le nettoyage ne supprime jamais un fichier qu'un fournisseur configuré veut encore, et ne supprime que les fichiers portant l'en-tête EpiFlow.

En pratique, avec le catalogue complet (niveau avancé), les deux fournisseurs produisent des workflows différents : choisissez l'un ou l'autre pour un même projet.

## Abandonner un fournisseur

Le nettoyage d'EpiFlow porte sur tous les fournisseurs : si vous cessez d'en utiliser un, ses fichiers `epiflow-*` générés (skills et agents) sont supprimés au prochain export. Seule la section de son fichier de contexte reste : supprimez à la main la section entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->` de son fichier de contexte (`CLAUDE.md` ou `AGENTS.md`).

## Les paliers de modèles

Les agents du catalogue demandent un **palier** et non un modèle précis : `rapide`, `équilibré` ou `puissant`. Chaque adaptateur traduit le palier en modèle de son outil. Ainsi, quand un nom de modèle change, une seule ligne du code d'EpiFlow est à corriger.

| Palier | Claude Code | Antigravity (`agy`) | Codex |
|---|---|---|---|
| rapide | `haiku` | `flash` | `gpt-6-luna` |
| équilibré | `sonnet` | `flash` | `gpt-6.2-sol` |
| puissant | `opus` | `pro` | `gpt-6.2-astra` |

Utilisés ainsi :

- `lecteur-ticket` et `lecteur-code` : palier `rapide` (lecture seule, économique).
- `implementeur` : un agent par palier **réellement distinct** (`epiflow-implementeur-rapide`, `-equilibre`, `-puissant`), pour que le workflow choisisse selon la difficulté de la tâche.

**Cas d'Antigravity.** Le champ `model` d'un sous-agent accepte les alias `inherit` (défaut), `flash` et `pro`. Les paliers `rapide` et `équilibré` pointent donc vers `flash` et sont fusionnés : Antigravity reçoit **2 implémenteurs** (équilibré et puissant) au lieu de 3. Nous utilisons des alias plutôt que des identifiants précis, car le modèle disponible dépend du compte : Hydrogen est le modèle par défaut des comptes Free et Plus, Neon et Carbon exigent un abonnement payant Pro ou plus (documentation officielle). Un identifiant épinglé pourrait ne pas exister chez vous.

## Le repli séquentiel

Si un fournisseur ne savait pas déléguer à des sous-agents, EpiFlow n'exporterait aucun agent pour lui et le workflow garderait ses passages « séquentiels » : l'IA lit le ticket, explore le code et écrit le code elle-même, dans le même ordre. Les trois fournisseurs actuels gèrent les sous-agents, mais le même repli s'applique aussi à un agent absent de votre niveau (par exemple si vous avez exclu `lecteur-code`).

## Ce qui n'est pas vérifié

Soyons honnêtes :

- **Codex** : le chemin des skills (`.agents/skills`), le format des agents (TOML) et les modèles `gpt-6-luna` et `gpt-6.2-sol` sont confirmés par la documentation officielle. Seul `gpt-6.2-astra` (palier puissant) reste marqué `TODO(verify)` dans `adapters/codex.py` : son identifiant vient d'une page résumée. Sa disponibilité dépend de votre abonnement. Détails : [provider-verification.md](provider-verification.md).
- **Antigravity** : chemins, format des skills et des sous-agents, et alias `flash`/`pro` viennent de la documentation officielle. Restent à vérifier : la sortie exacte de `agy models`, l'acceptation d'identifiants gemini-4 précis dans `model`, et le modèle derrière chaque alias. Voir [provider-verification.md](provider-verification.md).
- **Claude Code** : les alias `haiku`, `sonnet`, `opus` sont ceux de la documentation officielle.

Les choix « palier vers modèle » restent des décisions du projet : vous pouvez les adapter.
