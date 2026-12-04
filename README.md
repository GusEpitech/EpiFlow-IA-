<div align="center">

# 🧰 EpiFlow-IA

**La boîte à outils IA des étudiants d'Epitech.**
Des skills, des agents et des workflows prêts à l'emploi pour Claude Code, Antigravity et Codex.

![Licence MIT](https://img.shields.io/badge/licence-MIT-blue)
![Python 3.7+](https://img.shields.io/badge/python-3.7%2B-3776AB?logo=python&logoColor=white)
![Aucune dépendance](https://img.shields.io/badge/dépendances-aucune-brightgreen)
![Fournisseurs](https://img.shields.io/badge/fournisseurs-Claude%20%C2%B7%20Antigravity%20%C2%B7%20Codex-8A2BE2)

[Démarrage rapide](#-démarrage-rapide) ·
[Catalogue](#-le-catalogue) ·
[Niveaux](#-trois-niveaux-deux-réglages) ·
[Documentation](#-documentation)

</div>

---

## ✨ En bref

EpiFlow-IA **n'est pas une application** : c'est un dépôt qui contient un catalogue de
*skills* (des consignes que votre IA sait suivre), d'*agents* (des assistants spécialisés)
et d'un *workflow* (une façon de travailler en plusieurs étapes).
Un petit script Python les copie dans **votre** projet, au format attendu par votre outil IA.

```mermaid
flowchart LR
    C["📚 Catalogue<br/>(format neutre)"] --> E["🐍 Script Python<br/>niveau · fournisseur · tickets"]
    E --> A["Claude Code<br/>.claude/ + CLAUDE.md"]
    E --> B["Antigravity (agy)<br/>.agents/ + AGENTS.md"]
    E --> D["Codex<br/>.agents/ + .codex/ + AGENTS.md"]
```

Le catalogue est écrit **une seule fois** ; des adaptateurs le convertissent pour chaque outil.
Vous restez libre : le niveau ne décide que de ce qui est installé *par défaut*.

## 🎯 Pour qui ?

Pour **tous les étudiants d'Epitech**, quel que soit leur niveau avec l'IA et le codage agentique :

| Vous… | EpiFlow vous donne… |
|---|---|
| découvrez l'IA | un compagnon qui **vous explique** et vous guide, sans coder à votre place |
| l'utilisez déjà un peu | un guide pas à pas pour implémenter, avec validation à chaque étape |
| voulez tout déléguer | un workflow complet du ticket à la pull request, avec sous-agents |

## 🚀 Démarrage rapide

```bash
git clone https://github.com/GusEpitech/EpiFlow-IA-.git EpiFlow-IA-
cd EpiFlow-IA-
python3 epiflow.py --project /chemin/vers/mon-projet
# répondez aux questions : niveau, fournisseur(s), source de tickets
# ouvrez ensuite votre projet avec Claude Code, Antigravity (`agy`) ou Codex
```

> **Rien à installer** : Python 3 suffit, sans bibliothèque externe.
> Le guide complet est dans [docs/demarrage.md](docs/demarrage.md).

<details>
<summary><b>🔄 Mettre à jour</b></summary>

```bash
git pull
python3 epiflow.py --project /chemin/vers/mon-projet --export-only
```

L'export est idempotent : le relancer ne change rien tant que rien n'a changé.
Voir [docs/demarrage.md](docs/demarrage.md) pour le détail.

</details>

## 🤖 Les trois fournisseurs

| Fournisseur | Dossiers dans votre projet | Fichier de contexte |
|---|---|---|
| **Claude Code** | `.claude/skills`, `.claude/agents` | `CLAUDE.md` |
| **Antigravity CLI** (`agy`, fournisseur `gemini`) | `.agents/skills`, `.agents/agents` | `AGENTS.md` |
| **Codex** | `.agents/skills`, `.codex/agents` | `AGENTS.md` |

Antigravity remplace Gemini CLI depuis le 18 juin 2026.
Vous pouvez en choisir un seul ou plusieurs : Codex et Antigravity partagent `.agents/skills`
et `AGENTS.md`, ce qui fonctionne tant que le contenu exporté est identique
(voir [docs/providers.md](docs/providers.md)).

## 📚 Le catalogue

| Nom | Type | Niveau | À quoi ça sert |
|---|---|---|---|
| `compagnon` | skill | débutant | Point d'entrée général : posez n'importe quelle question sur votre projet. |
| `pedagogue` | skill | débutant | Explique un point en profondeur (notion, erreur, bout de code). |
| `slides` | skill | débutant | Prépare les slides de la mi-parcours ou de la soutenance. |
| `journal` | skill | débutant | Tient le journal des décisions du projet (`docs/journal.md`). |
| `rapport-diff` | skill | débutant | Analyse vos modifications et produit un rapport visuel (texte + page HTML). |
| `guide-implementation` | skill | intermédiaire | Vous guide pas à pas pour implémenter une fonctionnalité, avec tests. |
| `pr-github` | skill | avancé | Ouvre une pull request propre avec `gh`, après confirmation. |
| `workflow-orchestration` | workflow | avancé | Du ticket à la pull request : lecture, plan, implémentation, validation. |
| `lecteur-ticket` | agent | avancé | Lit un ticket et en rend un résumé court (lecture seule). |
| `lecteur-code` | agent | avancé | Explore le code concerné et le résume (lecture seule). |
| `implementeur` | agent | avancé | Écrit le code d'un plan que vous avez déjà approuvé. |

Le niveau indiqué est celui à partir duquel l'élément est installé par défaut.

## 🎚️ Trois niveaux, deux réglages

| Niveau | Installé par défaut | Guidage | Autonomie de l'IA |
|---|---|---|---|
| 🌱 **Débutant** | compagnon, pédagogue, slides, journal, rapport-diff | `explique` | `suggère` |
| 🌿 **Intermédiaire** | + guide-implémentation | `guide` | `valide` |
| 🌳 **Avancé** | + pr-github, orchestration et ses agents | `fait` | `valide` |

- **Guidage** : de *« explique »* (l'IA vous apprend) à *« fait »* (l'IA exécute).
- **Autonomie** : de *« suggère »* (elle propose seulement) à *« autonome »* (elle code seule).

Les réglages sont intégrés au texte exporté. Pour les changer, modifiez `epiflow.yml`
et relancez l'export. Détails : [docs/niveaux-et-reglages.md](docs/niveaux-et-reglages.md).

### 🎓 Pour les débutants : l'IA vous guide, elle ne travaille pas à votre place

Au niveau débutant, le mode « apprentissage » est actif : l'IA explique, pose des questions,
donne des indices, mais **n'écrit pas la solution à votre place** et **ne lance rien sans votre accord**.
L'objectif est que vous compreniez votre code, pas seulement qu'il fonctionne.

### 🧭 Pour les avancés : du ticket à la PR

```mermaid
flowchart LR
    T["🎫 Ticket"] --> L1["Lecteur de ticket<br/>(modèle rapide)"]
    L1 --> L2["Lecteur de code<br/>(modèle rapide)"]
    L2 --> P["📝 Plan<br/>avec vous"]
    P -->|validé| I["Implémenteur<br/>(modèle adapté)"]
    I -->|validé| PR["🔀 Pull request"]
```

Jira, GitHub ou Trello, selon votre choix à l'onboarding. Voir [docs/tickets.md](docs/tickets.md).

## 🛡️ Sécurité pour votre projet

- EpiFlow **n'écrase jamais vos fichiers** : il ne touche qu'aux fichiers préfixés `epiflow-`
  et à une section délimitée de `CLAUDE.md` ou `AGENTS.md`.
- Il refuse de s'exporter dans son propre dossier.
- Il prépare toutes les écritures avant d'écrire, et abandonne sans rien modifier en cas de problème.

## 🚫 Ce qui n'est pas dans la v1

- pas d'interface web ;
- pas de serveur MCP pour le catalogue ;
- pas de CLI npm ;
- pas d'enregistrement brut des conversations (transcripts).

## 📖 Documentation

| Guide | Contenu |
|---|---|
| [Démarrage](docs/demarrage.md) | toutes les options, mise à jour, fichiers créés, garanties |
| [Niveaux et réglages](docs/niveaux-et-reglages.md) | niveaux, guidage, autonomie, `include` / `exclude` |
| [Ajouter un élément](docs/ajouter-un-element.md) | écrire un skill, un agent ou un workflow |
| [Fournisseurs](docs/providers.md) | chemins, modèles, limites de chaque outil IA |
| [Tickets](docs/tickets.md) | Jira, GitHub, Trello et le workflow avancé |
| [Vérification des fournisseurs](docs/provider-verification.md) | ce qui est confirmé ou non |

## 🤝 Contribuer

Une idée de skill, un fournisseur à ajouter, une erreur dans la doc ?
Ouvrez une issue ou une pull request. Pour écrire un nouvel élément du catalogue,
suivez [docs/ajouter-un-element.md](docs/ajouter-un-element.md).

## 📄 Licence

Distribué sous licence [MIT](LICENSE).
