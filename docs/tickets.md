# Tickets : Jira, GitHub, Trello

Le workflow avancé (`workflow-orchestration`) part d'un **ticket** : une tâche décrite dans un outil de suivi. EpiFlow ne lit pas les tickets lui-même : il dit à votre IA **comment** les lire, selon la source choisie (`--tickets` ou `ticket_source` dans `epiflow.yml`).

## Les quatre sources

| Valeur | Comment l'IA lit le ticket |
|---|---|
| `github` | Avec la commande `gh issue view`. |
| `jira` | Avec les outils du serveur MCP officiel de Jira. |
| `trello` | Avec les outils du serveur MCP officiel de Trello. |
| `aucune` | Vous collez le texte du ticket dans la conversation. |

Un **serveur MCP** est un module que l'on branche à son outil IA pour lui donner accès à un service (ici Jira ou Trello).

## GitHub

1. Installez GitHub CLI (`gh`) en suivant le site officiel.
2. Connectez-vous : `gh auth login`.
3. Choisissez la source :

```bash
python3 epiflow.py --project ~/mon-projet --niveau avancé --provider claude --tickets github
```

À la fin de l'export, EpiFlow vérifie `gh` et vous prévient si l'outil est absent ou si vous n'êtes pas connecté.

## Jira et Trello

1. Activez le **serveur MCP officiel** de Jira ou de Trello dans votre outil IA (Claude Code, Antigravity (`agy`) ou Codex), en suivant la documentation de l'éditeur et de votre outil.
2. Choisissez `--tickets jira` ou `--tickets trello`.

EpiFlow n'écrit **aucune configuration MCP** et ne connaît pas vos identifiants : cette étape est à faire vous-même.

## Sans outil : coller le ticket

Avec `aucune`, ou si l'accès ne fonctionne pas, copiez le texte du ticket dans la conversation. L'IA le résume de la même façon. C'est aussi le repli quand aucun outil n'est disponible.

## Changer de source

Modifiez `ticket_source` dans `epiflow.yml`, puis :

```bash
python3 epiflow.py --project ~/mon-projet --export-only
```

## Confidentialité

EpiFlow ne stocke **aucun identifiant, jeton ou mot de passe**. L'authentification reste entre vous et `gh`, ou entre vous et votre outil IA pour le MCP.

## Le workflow en bref

1. Lire le ticket (résumé court).
2. Lire le code concerné.
3. Construire un plan avec vous.
4. Implémenter (selon vos réglages de guidage et d'autonomie).
5. Faire valider le résultat, puis ouvrir la pull request avec `pr-github`.

Les étapes se font avec des sous-agents quand ils sont installés, sinon l'IA les fait elle-même dans l'ordre. Voir [providers.md](providers.md).
