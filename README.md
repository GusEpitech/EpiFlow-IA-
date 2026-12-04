# EpiFlow-IA

**EpiFlow-IA est une boîte à outils, pas une application.** C'est un dépôt qui contient un catalogue de *skills* (des consignes que votre IA sait suivre), d'*agents* (des assistants spécialisés) et d'un *workflow* (une façon de travailler en plusieurs étapes). Un petit script Python les copie dans **votre** projet, au format attendu par votre outil IA.

## Pour qui ?

Pour tous les étudiants d'Epitech, quel que soit leur niveau avec l'IA et le codage agentique : vous découvrez l'IA, vous l'utilisez déjà un peu, ou vous voulez orchestrer un travail complet à partir d'un ticket. Vous choisissez votre niveau, EpiFlow installe ce qui vous convient.

## Les trois fournisseurs

- **Claude Code** (fichier de contexte `CLAUDE.md`)
- **Antigravity CLI** (`agy`, fournisseur `gemini`, fichier de contexte `AGENTS.md`) : il remplace Gemini CLI depuis le 18 juin 2026
- **Codex** (fichier de contexte `AGENTS.md`)

Vous pouvez en choisir un seul ou plusieurs (attention : Codex et Antigravity partagent `.agents/skills` et `AGENTS.md`, voir [docs/providers.md](docs/providers.md)). Détails dans [docs/providers.md](docs/providers.md).

## Démarrage rapide

```bash
git clone https://github.com/GusEpitech/EpiFlow-IA-.git EpiFlow-IA-
cd EpiFlow-IA-
python3 epiflow.py --project /chemin/vers/mon-projet
# répondez aux questions : niveau, fournisseur(s), source de tickets
# ouvrez ensuite votre projet avec Claude Code, Antigravity (`agy`) ou Codex
```

Rien à installer : Python 3 suffit (aucune bibliothèque externe). Le guide complet est dans [docs/demarrage.md](docs/demarrage.md).

## Le catalogue

| Nom | Type | Niveau | À quoi ça sert |
|---|---|---|---|
| `compagnon` | skill | débutant | Point d'entrée général : posez n'importe quelle question sur votre projet. |
| `pedagogue` | skill | débutant | Explique un point en profondeur (notion, erreur, bout de code). |
| `slides` | skill | débutant | Prépare les slides de la mi-parcours ou de la soutenance. |
| `journal` | skill | débutant | Tient le journal des décisions du projet (`docs/journal.md`). |
| `guide-implementation` | skill | intermédiaire | Vous guide pas à pas pour implémenter une fonctionnalité, avec tests. |
| `pr-github` | skill | avancé | Ouvre une pull request propre avec `gh`, après confirmation. |
| `workflow-orchestration` | workflow | avancé | Du ticket à la pull request : lecture, plan, implémentation, validation. |
| `lecteur-ticket` | agent | avancé | Lit un ticket et en rend un résumé court (lecture seule). |
| `lecteur-code` | agent | avancé | Explore le code concerné et le résume (lecture seule). |
| `implementeur` | agent | avancé | Écrit le code d'un plan que vous avez déjà approuvé. |

Le niveau indiqué est celui à partir duquel l'élément est installé par défaut. Voir [docs/niveaux-et-reglages.md](docs/niveaux-et-reglages.md).

## Pour les débutants : l'IA vous guide, elle ne travaille pas à votre place

Au niveau débutant, le mode « apprentissage » est actif : l'IA explique, pose des questions, donne des indices, mais **n'écrit pas la solution à votre place** et **ne lance rien sans votre accord**. L'objectif est que vous compreniez votre code, pas seulement qu'il fonctionne. Plus tard, vous pourrez donner plus de liberté à l'IA avec deux réglages (guidage et autonomie).

## Mettre à jour

```bash
git pull
python3 epiflow.py --project /chemin/vers/mon-projet --export-only
```

Voir [docs/demarrage.md](docs/demarrage.md) pour le détail.

## Sécurité pour votre projet

EpiFlow n'écrase jamais vos fichiers : il ne touche qu'aux fichiers préfixés `epiflow-` et à une section délimitée de `CLAUDE.md` ou `AGENTS.md`. Il refuse aussi de s'exporter dans son propre dossier.

## Ce qui n'est pas dans la v1

- pas d'interface web ;
- pas de serveur MCP pour le catalogue ;
- pas de CLI npm ;
- pas d'enregistrement brut des conversations (transcripts).

## Documentation

- [Démarrage](docs/demarrage.md) : toutes les options, mise à jour, fichiers créés, garanties.
- [Niveaux et réglages](docs/niveaux-et-reglages.md) : niveaux, guidage, autonomie, `include`/`exclude`.
- [Ajouter un élément](docs/ajouter-un-element.md) : écrire un skill, un agent ou un workflow.
- [Fournisseurs](docs/providers.md) : chemins, modèles, limites de chaque outil IA.
- [Tickets](docs/tickets.md) : Jira, GitHub, Trello et le workflow avancé.
- [Vérification des fournisseurs](docs/provider-verification.md) : ce qui est confirmé ou non.
