# Ajouter un élément au catalogue

Un « élément » est un **skill**, un **agent** ou un **workflow**. Vous les écrivez une seule fois, en markdown, et EpiFlow les convertit pour Claude Code, Antigravity (`agy`) et Codex.

## Où les ranger

```text
catalog/
  skills/mon-skill/SKILL.md      # un skill : un dossier avec SKILL.md
  agents/mon-agent.md            # un agent : un fichier
  workflows/mon-workflow.md      # un workflow : un fichier
  levels.yml                     # quel niveau installe quoi
  settings.yml                   # textes des réglages (guidage, autonomie, tickets)
```

Dans le projet de l'étudiant, le nom exporté reçoit toujours le préfixe `epiflow-` (`mon-skill` devient `epiflow-mon-skill`).

## Le début du fichier (frontmatter)

Un bloc entre deux lignes `---`, puis le texte.

```markdown
---
name: mon-skill
description: "Quand l'utiliser, en une ou deux phrases. L'IA s'en sert pour décider d'appeler le skill."
level: intermédiaire
---
# Titre

Consignes pour l'IA...
```

| Champ | Obligatoire | Rôle |
|---|---|---|
| `name` | oui | Identique au nom du dossier (skill) ou du fichier (agent, workflow). |
| `description` | oui | Quand utiliser l'élément. |
| `level` | oui | Niveau minimal : `débutant`, `intermédiaire` ou `avancé`. |
| `tier` | non, agents seulement | Puissance du modèle : `rapide`, `équilibré` ou `puissant`. |
| `expand_tiers` | non, agents seulement | `true` : crée un agent par palier disponible (un `epiflow-implementeur-rapide`, `-equilibre`, `-puissant`...). Incompatible avec `tier`. |
| `overrides` | non | Champs spécifiques à un fournisseur (voir plus bas). |

Les corps des éléments du catalogue sont écrits en anglais (c'est la langue des consignes données à l'IA) et demandent à l'IA de répondre à l'étudiant en français.

## Les variables

Dans le texte, ces variables sont remplacées à l'export par les réglages de l'étudiant :

| Variable | Remplacée par |
|---|---|
| `{{niveau}}`, `{{guidage}}`, `{{autonomie}}`, `{{ticket_source}}` | La valeur choisie. |
| `{{guidage_text}}`, `{{autonomie_text}}` | La consigne correspondante de `catalog/settings.yml`. |
| `{{ticket_instructions}}` | Comment lire un ticket avec la source choisie. |
| `{{implementer_agents}}` | La liste des agents `implementeur` installés (pour le workflow). |

Une variable inconnue fait échouer l'export avec un message clair. Pour écrire littéralement `{{`, tapez `\{{`.

## Les blocs par fournisseur et par capacité

Des balises de commentaire HTML gardent ou retirent un morceau de texte :

```markdown
<!-- epiflow:claude -->Texte seulement pour Claude Code.<!-- /epiflow:claude -->
<!-- epiflow:gemini -->Texte seulement pour Antigravity (fournisseur `gemini`).<!-- /epiflow:gemini -->
<!-- epiflow:codex -->Texte seulement pour Codex.<!-- /epiflow:codex -->

<!-- epiflow:subagents -->Gardé si le fournisseur sait déléguer à des sous-agents.<!-- /epiflow:subagents -->
<!-- epiflow:sequential -->Gardé sinon (repli séquentiel : l'IA fait tout elle-même).<!-- /epiflow:sequential -->

<!-- epiflow:if-lecteur-code -->Gardé si l'agent lecteur-code est installé.<!-- /epiflow:if-lecteur-code -->
<!-- epiflow:ifnot-lecteur-code -->Gardé s'il n'est pas installé.<!-- /epiflow:ifnot-lecteur-code -->
```

Chaque balise ouvrante doit avoir sa balise fermante, sans chevauchement, sinon l'export s'arrête avec une erreur.

## Les overrides dans le frontmatter

Pour régler un champ propre à un fournisseur (par exemple pour un agent) :

```yaml
overrides:
  claude:
    effort: low
```

Le champ est ajouté à l'élément exporté pour ce fournisseur, seulement s'il fait partie des champs que cet outil comprend. Sinon il est ignoré avec un avertissement. Les champs gérés par EpiFlow (`name`, `description`, et pour Codex `developer_instructions`) ne peuvent pas être remplacés.

## Déclarer l'élément dans `levels.yml`

Les listes de `catalog/levels.yml` sont **cumulatives** : chaque niveau écrit tout ce qu'il installe, y compris ce qui vient du niveau précédent. Ajoutez le nom de votre élément dans la liste de son niveau **et** des niveaux au-dessus. Son `level` doit être le plus bas niveau qui le liste. Exemple pour un élément `intermédiaire` : ajoutez-le sous `intermédiaire` et sous `avancé`.

## Tester

Python 3.11 ou plus récent est nécessaire pour les tests (EpiFlow lui-même tourne dès Python 3.7).

```bash
python3 -m unittest discover -s tests -v
```

Les tests chargent le catalogue réel : un nom incohérent, un niveau incorrect ou un bloc mal fermé les fait échouer. Essayez aussi dans un projet de test :

```bash
python3 epiflow.py --project ~/projet-de-test --niveau avancé --provider claude --non-interactive --dry-run
```
