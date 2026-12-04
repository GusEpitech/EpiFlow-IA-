# Démarrage

Ce guide explique comment installer EpiFlow dans votre projet, ce que fait chaque option et ce qui change dans vos dossiers.

## Prérequis

- Python 3.7 ou plus récent pour lancer EpiFlow (rien d'autre à installer). Les tests du dépôt demandent Python 3.11 ou plus récent.
- Un projet existant (un dossier) et l'un des outils : Claude Code, Antigravity (`agy`) ou Codex.

## Première utilisation (mode interactif)

Depuis le clone d'EpiFlow-IA-, indiquez le dossier de **votre projet** :

```bash
python3 epiflow.py --project ~/mon-projet
```

Le script pose trois questions : votre **niveau** (débutant, intermédiaire ou avancé), vos **fournisseurs** (claude, gemini pour Antigravity, codex, séparés par des virgules) et votre **source de tickets** (jira, github, trello ou aucune). Il écrit ensuite `epiflow.yml` dans votre projet et exporte les fichiers.

**Attention : relancer l'onboarding (avec ou sans options) recrée `epiflow.yml` à partir de vos réponses et des options données.** Les réglages modifiés à la main, en particulier `include` et `exclude`, sont perdus, et le guidage, l'autonomie et la source de tickets repartent des valeurs du niveau si vous ne les redonnez pas. Pour garder vos modifications, éditez le fichier puis utilisez `--export-only` (voir plus bas), ou repassez vos `--include` / `--exclude`.

Sans `--project`, le dossier courant est utilisé. Si vous lancez la commande depuis le clone d'EpiFlow lui-même, elle refuse (voir « Garanties »).

## Toutes les options

| Option | Rôle |
|---|---|
| `--project` | Dossier de votre projet (défaut : dossier courant). |
| `--niveau` | `débutant`, `intermédiaire` ou `avancé`. |
| `--provider` | Fournisseur : `claude`, `gemini` (Antigravity `agy`) ou `codex`. À répéter pour en avoir plusieurs. |
| `--tickets` | Source de tickets : `jira`, `github`, `trello` ou `aucune`. |
| `--guidage` | `explique`, `guide` ou `fait` (remplace la valeur du niveau). |
| `--autonomie` | `suggère`, `valide` ou `autonome` (remplace la valeur du niveau). |
| `--include` | Ajoute un élément du catalogue. À répéter. |
| `--exclude` | Retire un élément du catalogue. À répéter. |
| `--non-interactive` | Ne pose aucune question (utile en script). |
| `--export-only` | Relit `epiflow.yml` et réexporte. Les autres options de réglage (`--niveau`, `--provider`, `--tickets`, `--guidage`, `--autonomie`, `--include`, `--exclude`) sont alors ignorées sans message ; seuls `--project` et `--dry-run` comptent. |
| `--dry-run` | Simule sans rien écrire. |
| `-h` / `--help` | Affiche l'aide. |

Exemples :

```bash
python3 epiflow.py --project ~/mon-projet --niveau intermédiaire --provider claude
python3 epiflow.py --project ~/mon-projet --provider claude --provider gemini
python3 epiflow.py --project ~/mon-projet --tickets github
python3 epiflow.py --project ~/mon-projet --guidage guide --autonomie valide
python3 epiflow.py --project ~/mon-projet --include pr-github --exclude slides
python3 epiflow.py --project ~/mon-projet --dry-run
```

Les options que vous ne donnez pas sont posées en question (mode interactif), ou prennent la valeur par défaut de votre niveau pour `--guidage` et `--autonomie`.

## Mode sans question

```bash
python3 epiflow.py --project ~/mon-projet --non-interactive --niveau débutant --provider claude --tickets aucune
```

En mode `--non-interactive`, `--niveau` et au moins un `--provider` sont obligatoires, sinon le script s'arrête avec un message d'erreur. Sans `--tickets`, la source reste `aucune`.

## Changer un réglage plus tard

Ouvrez `epiflow.yml` dans votre projet, modifiez une valeur (par exemple `guidage: guide`), puis relancez :

```bash
python3 epiflow.py --project ~/mon-projet --export-only
```

`--export-only` relit `epiflow.yml` sans poser de question. **Avec `--export-only`, seul `epiflow.yml` compte : `--niveau`, `--provider`, `--guidage`, `--include` et les autres options de réglage sont ignorées sans message.** Modifiez le fichier, ne les passez pas. Seuls `--project` et `--dry-run` restent pris en compte. Les réglages sont écrits en toutes lettres dans les fichiers exportés : il faut donc réexporter pour qu'un changement soit pris en compte.

## Tester sans risque

```bash
python3 epiflow.py --project ~/mon-projet --export-only --dry-run
```

`--dry-run` affiche ce qui serait écrit, inchangé ou supprimé, sans toucher à rien.

## Mettre à jour EpiFlow

Quand le catalogue évolue, récupérez les nouveautés puis réexportez :

```bash
git pull
python3 epiflow.py --project ~/mon-projet --export-only
```

Vos réglages (`epiflow.yml`) sont conservés. Les fichiers `epiflow-` obsolètes (par exemple après un changement de niveau ou un `exclude`) sont supprimés, y compris ceux d'un fournisseur que vous avez abandonné (seuls les fichiers portant l'en-tête EpiFlow sont supprimés : vos propres fichiers ne sont jamais touchés).

### Passer de Gemini CLI à Antigravity

Antigravity CLI (`agy`) remplace Gemini CLI depuis le 18 juin 2026. Le fournisseur s'appelle toujours `gemini` dans `epiflow.yml`, mais les fichiers sont maintenant écrits dans `.agents/` (et plus `.gemini/`) et la section est dans `AGENTS.md`. Si vous aviez exporté avec une ancienne version d'EpiFlow, supprimez à la main les dossiers `.gemini/skills/epiflow-*`, `.gemini/agents/epiflow-*` et la section de `GEMINI.md` : EpiFlow ne les nettoie plus.

### Arrêter d'utiliser un fournisseur

Si vous retirez un fournisseur (par exemple vous relancez avec `--provider claude` après avoir utilisé claude et gemini), EpiFlow supprime au prochain export les fichiers `epiflow-*` générés de `.agents/` (skills et agents d'Antigravity). En revanche la section de `AGENTS.md` reste en place : **supprimez-la à la main**, c'est-à-dire la section entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->` dans son fichier de contexte.

## Ce qui apparaît dans votre projet

- `epiflow.yml` : vos réglages (niveau, guidage, autonomie, tickets, fournisseurs, include, exclude).
- Pour Claude Code : `.claude/skills/epiflow-*/SKILL.md`, `.claude/agents/epiflow-*.md` et `CLAUDE.md`.
- Pour Antigravity (`agy`, fournisseur `gemini`) : `.agents/skills/epiflow-*/SKILL.md`, `.agents/agents/epiflow-*.md` et `AGENTS.md`.
- Pour Codex : `.agents/skills/epiflow-*/SKILL.md`, `.codex/agents/epiflow-*.toml` et `AGENTS.md`.

Le script termine par un petit rapport : fichiers écrits, inchangés, supprimés, et d'éventuels avertissements. Relancer deux fois la même commande n'écrit rien la seconde fois.

## Garanties pour vos fichiers

- **Jamais d'écrasement de vos fichiers.** EpiFlow n'écrit que des fichiers dont le nom commence par `epiflow-` et qui portent sa marque de génération. Si un fichier à vous porte déjà un tel nom, il est laissé intact et un avertissement s'affiche.
- **Une section délimitée seulement** dans `CLAUDE.md` et `AGENTS.md`, entre `<!-- epiflow:start -->` et `<!-- epiflow:end -->`. Le reste du fichier vous appartient. Si ces marqueurs sont abîmés, l'export s'arrête sans rien écrire : corrigez à la main puis relancez.
- **Liens symboliques jamais suivis** et rien n'est écrit en dehors de votre projet.
- **Le clone d'EpiFlow est refusé** comme dossier de projet, pour ne pas mélanger l'outil et votre travail.
- **Tout est vérifié avant d'écrire** : une erreur annule l'export entier.

## En cas d'erreur

Les messages commencent par `Erreur :` et disent quoi corriger (niveau inconnu, fournisseur manquant, dossier introuvable...). Le code de sortie est alors 2.
