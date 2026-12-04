# Skill `rapport-diff` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Add a beginner-level catalog skill `rapport-diff` that analyses a git diff and produces a textual report in the conversation plus a self-contained HTML page with charts and diagrams.

**Architecture:** One new neutral skill file (`SKILL.md` only: the exporter copies nothing else). Numbers come from git commands the AI runs; the HTML is written by the AI from a fixed template embedded in the skill. No code, no exporter change.

**Tech Stack:** Markdown skill, stdlib `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-04-rapport-diff-design.md`

## Global Constraints

- Catalog prompts in English, replies and generated report in French (spec 2026-12-03 §9). No model names in the catalog.
- Skill frontmatter: `name`, `description`, `level: débutant`. Body uses `{{niveau}}`, `{{guidage}}`, `{{guidage_text}}`, `{{autonomie}}`, `{{autonomie_text}}` like `catalog/skills/slides/SKILL.md` (copy its "Behavior rules" shape).
- Read-only on the student's code. HTML: single file, inline CSS and SVG, no CDN, no network, no JavaScript required, light/dark via `prefers-color-scheme`, any text taken from code or git is HTML-escaped.
- Numbers only from git (`git diff --numstat`); never invent figures; say "non mesuré" if a command fails.
- Output path `docs/rapports/rapport-AAAA-MM-JJ-HHMM.html`, never overwrite; writing the file and opening the browser follow `{{autonomie}}` (under `suggère`, give the path and the open command, run nothing).
- The report must send the student back to their code (files/lines to open) and ask one or two comprehension questions (anti-goal: understanding nothing by reading the report).
- `levels.yml` lists are cumulative and authoritative: the new item goes in all three levels. The README catalog table must list exactly the catalog (existing test).
- Run `python3 -m unittest discover -s tests` (237 pass now) after each task; commit with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

## Review Focus

- A diff containing HTML or script text (`<script>`, `</svg>`) must not break or inject into the generated page: the skill must tell the AI to escape. Pinned by a content test.
- Empty diff (nothing changed, no commit): the skill must say so and stop instead of producing an empty report.
- Huge diff (hundreds of files) and binary files (numstat prints `-`): the skill limits to the most-changed files and handles `-`.
- Non-git directory or git missing: clear French message, no report.
- Student on `suggère`/`explique` must not get a file written or a browser opened without consent.

---

### Task 1: The skill, its level entries and content tests

**Files:**
- Create: `catalog/skills/rapport-diff/SKILL.md`
- Modify: `catalog/levels.yml` (add `rapport-diff` after `journal` in the three levels)
- Modify: `catalog/skills/compagnon/SKILL.md` (list `epiflow-rapport-diff` among the skills it points to, with its purpose; an existing test requires every installed skill to be named)
- Modify: `tests/test_catalog_content.py`, `tests/test_end_to_end.py` (hardcoded sets)

**Interfaces:**
- Consumes: catalog loader and templating (unchanged). Existing tests `test_compagnon_mentions_each_installed_skill` and `test_beginner_set_matches_spec` fix the contract.
- Produces: skill name `rapport-diff` (level débutant); items count per level +1.

- [ ] **Step 1: Write failing tests** in `tests/test_catalog_content.py`: add `"rapport-diff": "débutant"` to `LEARNING_SKILLS`; update `test_beginner_set_matches_spec` expected list to `["compagnon", "journal", "pedagogue", "rapport-diff", "slides"]`; add `test_rapport_diff_guards` asserting the body (lowercased where useful) contains: `docs/rapports/`, `numstat`, `escape`, `prefers-color-scheme`, `non mesuré`, `read-only` or `never modif`, `no cdn` or `no external`, and that it asks the student questions (`question`) and sends them back to their code (`open`); and that it contains no `<script src` and no `http://`/`https://` URLs. Add `rapport-diff` to `BEGINNER` in `tests/test_end_to_end.py`. Run: expect failures (skill missing).
- [ ] **Step 2: Create `catalog/skills/rapport-diff/SKILL.md`** (frontmatter + body in English; report text it tells the AI to write is French). Required content, in this order: (1) Behavior rules as in `slides` (French replies, the four settings variables, read-only: never edit the student's code; learning-mode rule: when guidance is `explique`/`guide`, explain and ask rather than judging; no invented numbers). (2) Step 1 choose the diff source: uncommitted changes (`git status --short`, `git diff`, untracked files listed), else last commit, else a range the student names; not a git repo or no changes → say so in French and stop. (3) Step 2 measure with git only: `git diff --numstat` (handle `-` for binary files; renames), `git diff --stat`, group by top-level directory; more than ~15 files → keep the most changed and say so. (4) Step 3 the textual report (French, short): one-sentence essence, touched files with their role, 3 to 5 changes each explained with the why, one point of attention, one or two comprehension questions, a "files to open in your code" list. (5) Step 4 the HTML page: write it to `docs/rapports/rapport-AAAA-MM-JJ-HHMM.html` (never overwrite; create the folder; autonomy rule for writing and opening: under `suggère` print the path and the open command, run nothing). Embed a complete minimal HTML template in a fenced block with: `<meta charset>`, inline `<style>` using CSS variables and `@media (prefers-color-scheme: dark)`, sections Résumé, "Qui a bougé ?" (inline SVG horizontal bars, green additions / red deletions, width proportional to numstat, one bar per file, with `<title>` tooltips), "Carte des fichiers" (inline SVG or nested list grouping files by folder), "Avant → après" (short escaped `<pre>` excerpts), Glossaire, "À toi de jouer" (the questions). Rules: every piece of text that comes from code, file names, commit messages or the diff MUST be HTML-escaped (`&`, `<`, `>`, `"`); no external resources, no CDN, no web fonts; works offline; friendly but sober tone, a few emoji at most. (6) Step 5 close: summarize in the conversation where the file is and invite the student to open the listed files.
- [ ] **Step 3: Edit `catalog/levels.yml`** (all three levels) and `catalog/skills/compagnon/SKILL.md` (one bullet in its list of skills, same style as the others).
- [ ] **Step 4: Run** `python3 -m unittest discover -s tests`. Expected: all green. Then render the skill for the three providers with a temp project (`python3 epiflow.py --project "$(mktemp -d)" --niveau débutant --provider claude --provider codex --provider gemini --guidage explique --autonomie suggère --tickets aucune` or the exact flags from `python3 epiflow.py --help`) and check `epiflow-rapport-diff` appears in `.claude/skills` and `.agents/skills`, with no `{{` left. Do not leave temp files in the repo.
- [ ] **Step 5: Commit** (`feat: add rapport-diff skill`).

### Task 2: Documentation and docs tests

**Files:**
- Modify: `README.md` (catalog table row `rapport-diff`, level table "Installé par défaut" for débutant), `docs/niveaux-et-reglages.md` (débutant list and any level table), `docs/demarrage.md` (only if it enumerates the débutant files created), `tests/test_docs.py` if hardcoded lists need the new name
- Create: none

**Interfaces:**
- Consumes: the skill from Task 1. Existing test `test_docs_catalog_names_exist` requires the README table to list exactly the catalog names (rows matching `` | `name` | ``).
- Produces: docs mention `rapport-diff` wherever the débutant set is listed; one short paragraph in `docs/niveaux-et-reglages.md` describing the skill (what it does, where the report is written, that `suggère` means the AI will not write or open anything without consent).

- [ ] **Step 1: Run the docs tests first** to see which fail now (README table vs catalog): `python3 -m unittest tests.test_docs`. Expected: `test_docs_catalog_names_exist` fails.
- [ ] **Step 2: Update** the README row (`| \`rapport-diff\` | skill | débutant | Analyse vos modifications et produit un rapport visuel (texte + page HTML). |`), the README level table, `docs/niveaux-et-reglages.md` and any other place listing the four débutant skills (`grep -rn "journal" docs README.md`); French with accents; keep fenced shell lines starting with `python3 epiflow.py` only for real commands.
- [ ] **Step 3: Run** the full suite; expect green.
- [ ] **Step 4: Commit** (`docs: document rapport-diff`).
