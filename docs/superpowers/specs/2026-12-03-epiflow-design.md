# EpiFlow-IA — Design

Date : 2026-12-03 · Statut : brouillon à valider

## 1. Intention et pourquoi

Un repo open source, pour **tous les étudiants d'Epitech**, qui met à disposition des skills, agents et workflows IA. Chacun, quel que soit son niveau avec l'IA et le agentic coding, y trouve une base solide et modulaire, choisit ce qu'il veut et l'**exporte vers son propre projet**, pour **Claude Code, Gemini CLI ou Codex**.

Le repo est une **centrale d'outils**, pas une application. Il doit à la fois **accompagner** (le débutant apprend) et **exécuter à fond** (l'avancé délègue). Projet personnel : pas de deadline ni de rendu.

## 2. Objectifs, non-objectifs, anti-objectifs

**Objectifs**
- Un catalogue écrit **une seule fois** dans un format neutre, converti par provider.
- Un lanceur unique qui pose l'onboarding et installe le bon sous-ensemble dans le projet cible.
- Trois niveaux (débutant, intermédiaire, avancé) qui déterminent ce qui est installé par défaut, sans rien verrouiller.
- Deux réglages : **guidage** (de « explique » à « fais ») et **autonomie de l'IA** (de « suggère » à « code seule »).

**Non-objectifs (v1)**
- Pas d'interface web, pas de MCP maison pour servir le catalogue, pas de CLI npm.
- Pas d'historisation brute des transcripts.
- Pas de support de providers au-delà de Claude, Gemini et Codex.

**Anti-objectifs (ce qui serait un échec même si ça « marche »)**
- Un débutant qui laisse l'IA tout faire et n'apprend rien. Le mode par défaut du niveau débutant est l'apprentissage.
- Un catalogue qui diverge selon les providers (une version Claude riche, des versions Gemini/Codex délaissées).
- Un outil trop complexe à installer pour un étudiant (dépendances, comptes, configuration lourde).

## 3. Contraintes

- Le lanceur est un **script Python sans dépendance externe** (stdlib uniquement), lancé depuis un clone du repo.
- Les providers évoluent vite : toute spécificité provider vit dans une couche d'adaptateurs isolée.
- Les étudiants n'ont pas tous les mêmes comptes ni outils : tout doit se dégrader proprement.

## 4. Approches considérées

| | Approche | Verdict |
|---|---|---|
| **A** | Script Python sans dépendance, lancé depuis le clone | **Choisie** |
| B | CLI Node publiée sur npm (`npx epiflow`) | Meilleure expérience, mais lourde à publier/maintenir avant que le catalogue ait de la valeur. Reportable plus tard par-dessus le même catalogue. |
| C | Sorties pré-générées par provider, copie manuelle | Simple, mais l'onboarding adaptatif ne peut rien appliquer et les dossiers générés divergent de la source. |

Choix de l'utilisateur : **A**. Le catalogue et les adaptateurs étant indépendants du lanceur, B ou un site pourront venir s'ajouter sans réécriture.

## 5. Architecture

```
catalog/                 # source de vérité, format neutre
  skills/<nom>/SKILL.md  # frontmatter + corps markdown
  agents/<nom>.md        # frontmatter + corps (prompt système)
  workflows/<nom>.md     # enchaînements (ex. orchestration avancée)
  levels.yml             # quels éléments par niveau
adapters/                # un module par provider
  claude.py  gemini.py  codex.py
epiflow.py               # lanceur : onboarding + export
docs/
```

**Format neutre.** Chaque élément a un frontmatter commun (nom, description, niveau minimal, paliers de modèle éventuels) et un corps markdown. Les adaptateurs traduisent vers :

| Provider | Skills | Agents | Contexte global |
|---|---|---|---|
| Claude Code | `.claude/skills/<nom>/SKILL.md` | `.claude/agents/*.md` | `CLAUDE.md` |
| Gemini CLI | `.gemini/skills/<nom>/SKILL.md` | `.gemini/agents/*.md` | `GEMINI.md` |
| Codex | chemin à confirmer (`.agents/skills/` suggéré par la doc) | `.codex/agents/*.toml` | `AGENTS.md` |

> Note du 2026-12-04 : Gemini CLI est remplacé par Antigravity CLI (skills `.agents/skills`, agents `.agents/agents`, contexte `AGENTS.md`/`GEMINI.md`). Le chemin des skills Codex `.agents/skills` est confirmé.

**Paliers de modèle.** Le catalogue parle de paliers (`rapide`, `équilibré`, `puissant`), jamais de noms de modèles. Chaque adaptateur contient la table palier → modèle réel du provider, modifiable en un seul endroit.

## 6. Onboarding et configuration

Au premier lancement, le script demande :
1. Niveau avec l'IA : débutant / intermédiaire / avancé.
2. Provider(s) utilisé(s).
3. Source des tickets : Jira, issues GitHub, Trello, ou aucune.

Il écrit `epiflow.yml` dans le projet cible : niveau, guidage, autonomie, source de tickets, provider. Les skills lisent ce fichier pour adapter leur comportement. Les réglages peuvent être modifiés ensuite sans tout réinstaller.

## 7. Contenu du catalogue (v1)

| Élément | Rôle | Niveau par défaut |
|---|---|---|
| **compagnon** | Point d'entrée général : répond aux questions, explique, oriente vers les autres skills | Tous |
| **pédagogue** | Explique un point en détail | Débutant+ |
| **guide-implémentation** | Guide le code étape par étape, avec validation | Intermédiaire+ |
| **slides** | Génère les diapos de mid-term et de soutenance | Tous |
| **journal** | Tient un journal de décisions en markdown (ce qui est demandé/décidé), pas les transcripts bruts | Tous |
| **pr-github** | Crée la PR sur GitHub (via `gh`) | Avancé |
| **workflow-orchestration** | Workflow avancé décrit en 8 | Avancé |

Le niveau détermine l'installation **par défaut** ; l'étudiant peut ajouter ou retirer n'importe quel élément.

## 8. Workflow avancé (orchestration)

1. Un sous-agent **lecteur de ticket** (palier rapide) lit le ticket et résume à l'agent principal.
2. Un sous-agent **lecteur de code** (palier rapide) lit le code concerné et résume.
3. L'agent principal construit un **plan avec l'utilisateur** et itère jusqu'à validation.
4. L'agent principal choisit la difficulté de la tâche, et un sous-agent **implémenteur** du palier correspondant écrit le code.
5. L'utilisateur valide le résultat ; le skill **pr-github** ouvre la PR.

**Le modèle n'est pas choisissable au lancement partout.** Claude le permet ; pour Codex et Gemini, le modèle est fixé dans le fichier de chaque agent. Donc l'export génère **trois implémenteurs** (`implementeur-rapide`, `-equilibre`, `-puissant`), et l'agent principal appelle celui qui convient. Même comportement sur les trois providers.

**Lecture des tickets.** Jira et Trello passent par leur MCP officiel, GitHub par la CLI `gh`. L'onboarding configure la connexion correspondant à la source choisie. Si aucune source n'est disponible, l'utilisateur colle le texte du ticket.

**Dégradation.** Si un provider ne gère pas les sous-agents comme prévu, l'export produit une version séquentielle : un seul agent suit les mêmes étapes, sans parallélisme ni économie de modèle.

## 9. Décisions prises par l'utilisateur

- Format neutre unique, exporté vers chaque provider.
- Approche A (script Python sans dépendance).
- Public : tous les étudiants d'Epitech ; providers : Claude, Gemini, Codex.
- Niveau avancé = workflow d'orchestration (section 8) ; sources de tickets Jira, issues, Trello, demandées à l'onboarding.
- Un skill général « compagnon » pour être accompagné et poser des questions.
- MCP et interface web hors v1.

- **Langue :** prompts internes des skills et agents en anglais ; onboarding, documentation et réponses à l'étudiant en français. (Recommandation acceptée par l'utilisateur.)

## 10. Mes choix (à vérifier)

- Trois niveaux seulement ; deux réglages seulement (guidage, autonomie).
- Journal de décisions plutôt que transcripts bruts (fragile entre outils, enjeux de vie privée).
- Mode apprentissage par défaut pour les débutants.
- Compagnon comme point d'entrée qui oriente vers les autres skills.
- Paliers de modèle abstraits plutôt que noms de modèles.

Précisions ajoutées après relecture (mes choix) :

- **Guidage et autonomie = texte des prompts uniquement en v1.** Chacun prend 3 valeurs (guidage : `explique` / `guide` / `fait` ; autonomie : `suggère` / `valide` / `autonome`). Défauts : débutant = explique + suggère ; intermédiaire = guide + valide ; avancé = fait + valide. Aucun réglage de permissions provider (allowed-tools, modes d'approbation) : plus simple et plus sûr pour des débutants.
- **Les réglages sont intégrés au texte exporté** (templating à l'export), pas lus à l'exécution, parce qu'un modèle qui doit penser à lire un fichier est peu fiable. `epiflow.yml` reste la source ; pour changer un réglage, on le modifie et on relance l'export (idempotent).
- **Fichiers existants dans le projet cible :** l'export ne remplace jamais un fichier non géré. Dans `CLAUDE.md`, `GEMINI.md` et `AGENTS.md`, il ajoute ou met à jour uniquement une section délimitée par des marqueurs. Ses skills et agents portent un préfixe `epiflow-` et sont les seuls fichiers qu'il réécrit.
- **Fidélité entre providers :** un élément du catalogue peut contenir un bloc de surcharge propre à un provider. Un champ neutre qu'un provider ne sait pas exprimer est ignoré avec un avertissement affiché.
- **Workflow d'orchestration :** il devient un skill qui nomme les sous-agents, plus les agents générés (lecteurs, trois implémenteurs). Les sous-agents existent bien chez Gemini et Codex ; le repli séquentiel est choisi par provider dans l'adaptateur, pas détecté.
- **Accès aux tickets :** l'onboarding affiche les instructions de connexion (MCP Jira ou Trello, `gh auth login`) et vérifie que `gh` est installé et connecté. Il n'écrit ni configuration MCP ni identifiants.
- **Noms de modèles par palier :** à relever dans la doc de chaque provider au moment de l'implémentation ; si un provider n'a pas trois paliers distincts, les implémenteurs fusionnent.
  - *Note du 2026-12-04 : cette phrase est remplacée. Tous les fournisseurs exportent toujours les trois implémenteurs (rapide, équilibré, puissant), sans fusion ; sur Antigravity, deux d'entre eux pointent vers le même alias `flash`. Raison : Codex et Antigravity partagent `.agents/skills` et `AGENTS.md`, dont le contenu doit être identique.*
- **Onboarding :** interactif par défaut, avec des options en ligne de commande pour le relancer sans questions ; ajouter ou retirer des éléments passe par `include` / `exclude` dans `epiflow.yml`.

## 11. Laissé au constructeur

- Chemin exact des skills pour Codex (à vérifier dans la doc à jour).
- Syntaxe précise du frontmatter commun et du fichier `levels.yml`.
- Détails de l'interface d'onboarding en terminal.
- Choix du format des slides (Marp/markdown vers PDF, ou autre).
- Stratégie de tests de l'exporteur (au minimum : sortie attendue par provider et par niveau).
- Politique de mise à jour (`git pull` puis relance de l'export).

## 12. Hors v1

CLI npm, site statique de catalogue, MCP du catalogue, historisation brute, providers supplémentaires.
