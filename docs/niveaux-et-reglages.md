# Niveaux et réglages

EpiFlow s'adapte à vous avec **un niveau** et **deux réglages** (guidage et autonomie). Tout est enregistré dans `epiflow.yml`, à la racine de votre projet.

## Les trois niveaux

Chaque niveau contient celui d'avant, plus de nouveaux éléments.

### Débutant

Vous découvrez l'IA. Réglages par défaut : guidage `explique`, autonomie `suggère`.

Éléments installés : `compagnon`, `pedagogue`, `slides`, `journal`, `rapport-diff`.

Le skill `rapport-diff` analyse vos modifications (celles de l'IA ou les vôtres) avec `git diff` et vous en rend un court rapport, puis une page HTML avec des graphiques simples, écrite dans `docs/rapports/rapport-AAAA-MM-JJ-HHMM.html`. La page est autonome : elle s'ouvre hors ligne, sans rien d'autre à installer. Avec l'autonomie `suggère`, l'IA n'écrit ni n'ouvre rien sans votre accord et vous donne le contenu du rapport à la place.

> Les agents demandent un palier de modèle (`rapide`, `équilibré`, `puissant`) traduit par chaque outil : voir [providers.md](providers.md). L'agent `implementeur` donne toujours trois agents (rapide, équilibré, puissant), même si deux paliers partagent le même modèle (Antigravity : `rapide` et `équilibré` pointent vers le même alias `flash`).

### Intermédiaire

Vous savez travailler avec l'IA et voulez être guidé pour implémenter. Réglages par défaut : guidage `guide`, autonomie `valide`.

Éléments installés : ceux du débutant, plus `guide-implementation`.

### Avancé

Vous orchestrez un travail complet. Réglages par défaut : guidage `fait`, autonomie `valide`.

Éléments installés : ceux de l'intermédiaire, plus `pr-github`, `workflow-orchestration`, `lecteur-ticket`, `lecteur-code` et `implementeur`.

## Le guidage : qui écrit le code ?

| Valeur | Ce que fait l'IA |
|---|---|
| `explique` | Explique les notions, pose des questions, **n'écrit pas la solution**. |
| `guide` | Donne des indices et des exemples partiels ; vous écrivez l'essentiel du code et elle le relit avec vous. |
| `fait` | Implémente directement, puis explique brièvement ses choix. |

## L'autonomie : qui décide d'agir ?

| Valeur | Ce que fait l'IA |
|---|---|
| `suggère` | Propose des actions et des commandes, **sans rien lancer ni modifier**. |
| `valide` | Propose chaque action et **attend votre accord** avant de la lancer. |
| `autonome` | Agit seule et vous rend compte ; ne demande que si elle est bloquée ou si l'action est destructrice. |

## Valeurs par défaut

| Niveau | guidage | autonomie |
|---|---|---|
| débutant | explique | suggère |
| intermédiaire | guide | valide |
| avancé | fait | valide |

Vous pouvez les changer à tout moment : option `--guidage` / `--autonomie` lors d'un nouvel onboarding (qui recrée `epiflow.yml`), ou modification d'`epiflow.yml` puis :

```bash
python3 epiflow.py --project ~/mon-projet --export-only
```

## Le fichier `epiflow.yml`

Clés : `niveau`, `guidage`, `autonomie`, `ticket_source`, `providers`, `include`, `exclude`. Exemple :

```yaml
niveau: intermédiaire
guidage: guide
autonomie: valide
ticket_source: github
providers: [claude]
include: []
exclude: []
```

## `include` et `exclude`

- `include` ajoute des éléments du catalogue à ceux de votre niveau.
- `exclude` en retire, y compris un élément ajouté par `include` : l'exclusion l'emporte toujours (vérifié dans le code).

**Attention :** relancer l'onboarding (avec ou sans options) recrée `epiflow.yml` et remet `include` et `exclude` à vide si vous ne les repassez pas. Pour garder un `include`/`exclude` écrit à la main, modifiez le fichier puis lancez `--export-only` (qui ignore toutes les autres options).

Les noms valides sont ceux du catalogue (voir le tableau du [README](../README.md)). Un nom inconnu provoque une erreur qui liste les noms valides.

```bash
python3 epiflow.py --project ~/mon-projet --niveau débutant --provider claude --exclude slides
```

## Ajouter le workflow avancé au niveau intermédiaire

Le workflow `workflow-orchestration` est installé par défaut au niveau avancé seulement. Pour l'avoir en intermédiaire, ajoutez-le avec ses petits assistants et `pr-github` :

```bash
python3 epiflow.py --project ~/mon-projet --niveau intermédiaire --provider claude --tickets github --include workflow-orchestration --include lecteur-ticket --include lecteur-code --include implementeur --include pr-github
```

Sans les agents (`lecteur-ticket`, `lecteur-code`, `implementeur`), le workflow fonctionne quand même : l'IA fait alors chaque étape elle-même, l'une après l'autre. Voir [docs/tickets.md](tickets.md) pour la source de tickets.
