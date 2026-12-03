# EpiFlow-IA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a toolbox repo: one neutral catalog of skills/agents/workflows, exported by a stdlib-only Python launcher (`epiflow.py`) into a student's project for Claude Code, Gemini CLI or Codex.

**Architecture:** `catalog/` is the single source (markdown + frontmatter, `levels.yml`, `settings.yml`). `core/` holds the loader, templating, config and managed-file logic. `adapters/{claude,gemini,codex}.py` are the only places that know provider paths, formats and model names. `epiflow.py` does onboarding (writes `epiflow.yml`) and export (idempotent, never overwrites unmanaged files).

**Tech Stack:** Python 3 stdlib only (`unittest`, `argparse`, `tempfile`, `shutil`, `subprocess`); no pip dependencies, no build step.

**Spec:** `docs/superpowers/specs/2026-12-03-epiflow-design.md`

## Global Constraints

- Python stdlib only; launched from a clone (`python3 epiflow.py`); no external dependency, account or heavy configuration.
- Not an app: NO web UI, NO catalog MCP server, NO npm CLI, NO raw transcript logging, NO provider beyond Claude, Gemini, Codex (all out of v1).
- Catalog written once in neutral format; provider specifics live ONLY in `adapters/`. No provider-specific logic in `core/` or `epiflow.py`.
- Catalog speaks of model tiers `rapide` / `équilibré` / `puissant`, never model names; each adapter holds its own tier -> model table in one place. If a provider lacks three distinct tiers, the implementers merge.
- Language: skill/agent internal prompts in English; onboarding, docs and replies to students in French.
- Levels: `débutant` / `intermédiaire` / `avancé` set install DEFAULTS only; `include` / `exclude` in `epiflow.yml` add/remove anything. Nothing locked.
- Two settings, 3 values each: guidage `explique` / `guide` / `fait`; autonomie `suggère` / `valide` / `autonome`. Defaults: débutant = explique + suggère; intermédiaire = guide + valide; avancé = fait + valide. Beginner default is learning mode. Prompt text only: NO provider permission settings (allowed-tools, approval modes).
- Settings are templated into exported text at export time (not read at runtime); `epiflow.yml` is the source; changing a setting = edit it and re-run export (idempotent).
- Export never replaces an unmanaged file. In `CLAUDE.md`, `GEMINI.md`, `AGENTS.md` it only adds/updates a marker-delimited section. Generated skills/agents carry the `epiflow-` prefix and are the only files it rewrites.
- A neutral field a provider cannot express is ignored with a printed warning. Elements may carry a per-provider override block.
- Ticket access: onboarding prints connection instructions (Jira/Trello official MCP, `gh auth login`) and checks `gh` is installed and authenticated; it writes NO MCP config and NO credentials. No ticket source -> user pastes ticket text.
- Orchestration: skill naming sub-agents + generated agents (ticket reader, code reader, three implementers `implementeur-rapide`, `implementeur-equilibre`, `implementeur-puissant`). Sequential fallback chosen per provider inside the adapter (not detected).
- Onboarding interactive by default, with CLI flags to run without questions.
- No commits are made while writing this plan; the commit steps below are for execution.

## Review Focus

1. Target project has no `CLAUDE.md`/`GEMINI.md`/`AGENTS.md`, or has one with user content and no markers: file is created / section appended, user content byte-identical (Task 7).
2. Marker section damaged (only a start marker, or duplicated): export refuses with a clear French error and does not touch the file (Task 7).
3. Level lowered or item moved to `exclude` between runs: stale `epiflow-` generated files are pruned, user files with the same dir but no generated header are left alone (Task 7).
4. `epiflow.yml` hand-edited with a typo (unknown level, unknown include name, bad guidage value): exit non-zero with a French message listing valid values, nothing written (Task 8).
5. Student lacks `gh`, or `gh` unauthenticated, or runs on a project path that does not exist / is the clone itself: onboarding warns/degrades, export still succeeds, refuses to export into the epiflow clone (Task 8).

---

## File Structure

```
epiflow.py                     # launcher: argparse, onboarding, export entry
core/__init__.py
core/yamlmini.py               # restricted YAML subset parser/dumper (stdlib has no YAML)
core/catalog.py                # Item dataclass, load_catalog(), select_items()
core/templating.py             # render(text, settings), provider override blocks
core/config.py                 # epiflow.yml read/validate/write
core/managed.py                # marker sections, generated-file header, prune
core/export.py                 # orchestrates catalog -> adapter -> files
adapters/__init__.py           # ADAPTERS registry
adapters/base.py               # Adapter base class, Output dataclass
adapters/claude.py  adapters/gemini.py  adapters/codex.py
catalog/levels.yml  catalog/settings.yml
catalog/skills/<name>/SKILL.md  catalog/agents/<name>.md  catalog/workflows/<name>.md
tests/                         # unittest, one file per module + test_end_to_end.py
docs/                          # French docs (Task 13)
```

Run all tests with: `python3 -m unittest discover -s tests -v`

## Neutral format decisions (used by all tasks)

- Frontmatter: `name`, `description`, `level` (minimum: `débutant|intermédiaire|avancé`), optional `tier` (agents only), optional `expand_tiers: true` (agents only, mutually exclusive with `tier`; the exporter generates one agent per effective tier), optional `overrides:` mapping `<provider>: {field: value}` merged into that provider's frontmatter.
- Body override blocks: `<!-- epiflow:claude -->...<!-- /epiflow:claude -->`; kept only for that provider, stripped for others.
- Template variables in bodies: `{{guidage}}`, `{{autonomie}}`, `{{niveau}}`, `{{ticket_source}}`, `{{guidage_text}}`, `{{autonomie_text}}` (texts from `catalog/settings.yml`).
- Generated files start with a header line `epiflow:generated` (as comment or frontmatter-compatible field, adapter's choice) used by prune.

---

### Task 1: Scaffold and restricted YAML parser

**Files:**
- Create: `core/__init__.py`, `core/yamlmini.py`, `tests/__init__.py`, `tests/test_yamlmini.py`, `.gitignore`

**Interfaces:**
- Produces: `yamlmini.loads(text: str) -> dict | list`, `yamlmini.dumps(data: dict) -> str`, `class YamlError(ValueError)` (message includes line number). Subset: nested mappings by 2-space indent, `- ` lists of scalars, scalars (str, int, bool, null), `#` comments, quoted strings, inline `[a, b]` lists. Unicode keys/values (accents) must work.

- [ ] **Step 1: Write failing tests** in `tests/test_yamlmini.py`:
  - `test_nested_mapping`: `"a:\n  b: 1\n  c: [x, y]\n"` -> `{"a": {"b": 1, "c": ["x","y"]}}`
  - `test_block_list_and_comments`: list under key with trailing `# c` comment.
  - `test_accents_and_quotes`: `niveau: "débutant"` and unquoted `guidage: explique`.
  - `test_roundtrip`: `loads(dumps(d)) == d` for a config-shaped dict.
  - `test_error_has_line_number`: tab-indented / malformed line raises `YamlError` containing `"ligne 2"`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_yamlmini -v`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `core/yamlmini.py` per signatures above; line-based indentation parser, no recursion beyond nesting depth. Add `.gitignore` (`__pycache__/`).
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `git add core tests .gitignore && git commit -m "feat: scaffold and minimal YAML parser"`

### Task 2: Catalog format, `levels.yml` and loader

**Files:**
- Create: `core/catalog.py`, `catalog/levels.yml`, `catalog/settings.yml`, `tests/test_catalog.py`, `tests/fixtures/catalog_min/` (tiny catalog: 1 skill, 1 agent with `tier`, 1 workflow, levels, settings)

**Interfaces:**
- Consumes: `yamlmini.loads`.
- Produces:
  - `LEVELS = ("débutant", "intermédiaire", "avancé")`, `TIERS = ("rapide", "équilibré", "puissant")`
  - `@dataclass Item: kind ("skill"|"agent"|"workflow"), name: str, description: str, level: str, tier: str|None, expand_tiers: bool, overrides: dict, body: str, source: Path` (`CatalogError` if both `tier` and `expand_tiers` are set)
  - `@dataclass Catalog: items: dict[tuple[str,str], Item]; levels: dict; settings: dict`
  - `load_catalog(root: Path) -> Catalog` (raises `CatalogError` with file path on missing `name`/`description`/`level`, bad level, bad tier, or name != directory/file stem)
  - `select_items(catalog, level: str, include: list[str], exclude: list[str]) -> list[Item]` (defaults from `levels.yml[level].items`; `include`/`exclude` are item names; unknown name -> `CatalogError` listing valid names)
  - `levels.yml` shape: per level `defaults: {guidage, autonomie}` and `items: [names]`; `settings.yml`: `guidage: {explique: "<EN text>", guide: ..., fait: ...}`, `autonomie: {...}`.

- [ ] **Step 1: Write failing tests**: `test_load_min_catalog` (item count/kinds, body excludes frontmatter), `test_rejects_missing_description` (error names the file), `test_rejects_name_mismatch`, `test_select_defaults_for_level` (débutant selects only its list), `test_include_adds_and_exclude_removes`, `test_unknown_include_lists_valid_names`, `test_level_defaults` (débutant -> explique+suggère; intermédiaire -> guide+valide; avancé -> fait+valide).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_catalog -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `core/catalog.py`. Frontmatter split on leading `---` fences, parsed with `yamlmini`. Real `catalog/levels.yml` lists item names per spec section 7 (compagnon, slides, journal, pedagogue for débutant; + guide-implementation for intermédiaire; + pr-github, workflow-orchestration and agents for avancé); `settings.yml` real EN texts for the 6 values.
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: catalog format, levels and loader`

### Task 3: Templating and override blocks

**Files:**
- Create: `core/templating.py`, `tests/test_templating.py`

**Interfaces:**
- Consumes: `Item`, `Catalog.settings`.
- Produces:
  - `render(item: Item, provider: str, settings: dict, catalog_settings: dict) -> str` : substitutes template variables, keeps matching `epiflow:<provider>` blocks, strips others.
  - `provider_overrides(item: Item, provider: str) -> dict`
  - `UnknownVariableError` for an unknown `{{x}}` (fail loud rather than ship broken text).

- [ ] **Step 1: Write failing tests**: `test_substitutes_guidage_text` (`{{guidage_text}}` becomes the `explique` text for a débutant config), `test_unknown_variable_raises`, `test_keeps_only_matching_provider_block`, `test_empty_ticket_source_renders_paste_instruction` (`ticket_source: aucune` -> body contains the paste-the-ticket fallback sentence defined in settings.yml key `ticket_fallback`), `test_literal_braces_in_code_fences_untouched` (`{{` inside a fenced code block is left as-is only when escaped as `\{{`).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_templating -v`. Expected: FAIL.
- [ ] **Step 3: Implement** with `re`; escape syntax `\{{`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: export-time templating`

### Task 4: Adapter base and Claude adapter

**Files:**
- Create: `adapters/__init__.py`, `adapters/base.py`, `adapters/claude.py`, `tests/test_adapter_claude.py`, `tests/fixtures/expected/claude/` (golden outputs)

**Interfaces:**
- Consumes: `Item`, `templating.render`, `provider_overrides`.
- Produces:
  - `@dataclass Output: path: str (relative to project root), content: str, managed_section: bool` (True for global context file sections)
  - `class Adapter`: attrs `name: str`, `context_file: str`, `tier_models: dict[str,str|None]`, `supports_subagents: bool`, `native_fields: set[str]`; methods `convert(item, rendered_body: str) -> list[Output]`, `context_section(items, settings) -> str`, `warn(msg)` collecting into `self.warnings: list[str]`.
  - `ADAPTERS: dict[str, Adapter]` registry; `adapters.claude.ClaudeAdapter` with paths `.claude/skills/epiflow-<name>/SKILL.md`, `.claude/agents/epiflow-<name>.md`, context file `CLAUDE.md`. Agent frontmatter carries `model:` from `tier_models`. Workflows are exported as a skill (`epiflow-<name>`).
  - A neutral field not in `native_fields` -> `warn(...)`, not emitted.

- [ ] **Step 1: Write failing tests** against golden files: `test_skill_path_and_prefix`, `test_agent_has_model_from_tier` (rapide -> table value), `test_generated_header_present`, `test_unsupported_field_warns` (item with unknown override key produces warning containing field name), `test_context_section_lists_installed_skills`, `test_workflow_exported_as_skill`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_adapter_claude -v`. Expected: FAIL.
- [ ] **Step 3: Implement** base + Claude. Look up current Claude Code docs (Context7 or the docs site) for skill/agent frontmatter and current model aliases before filling `tier_models`; record the date and source in a comment next to the table.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: adapter base and Claude Code adapter`

### Task 5: Gemini CLI adapter

**Files:**
- Create: `adapters/gemini.py`, `tests/test_adapter_gemini.py`, `tests/fixtures/expected/gemini/`

**Interfaces:**
- Consumes: `Adapter`, `Output` from Task 4.
- Produces: `GeminiAdapter` with paths `.gemini/skills/epiflow-<name>/SKILL.md`, `.gemini/agents/epiflow-<name>.md`, context file `GEMINI.md`; `tier_models` table; `supports_subagents` value.

- [ ] **Step 1: Write failing tests** mirroring Task 4 (`test_skill_path_and_prefix`, `test_agent_model_from_tier`, `test_context_file_is_gemini_md`, `test_unsupported_field_warns`, `test_tiers_merge_when_provider_lacks_distinct_models` asserts that when two tiers map to the same model the three implementers collapse to the distinct set and the workflow body lists only those).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_adapter_gemini -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `GeminiAdapter`. Verify against current Gemini CLI docs: skills and subagent file format and frontmatter fields, model identifiers; record source/date in a comment. The merge-of-tiers logic goes in `base.py` (`Adapter.effective_tiers() -> list[str]`) so Codex reuses it.
- [ ] **Step 4: Run** Gemini and Claude tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: Gemini CLI adapter`

### Task 6: Codex adapter

**Files:**
- Create: `adapters/codex.py`, `tests/test_adapter_codex.py`, `tests/fixtures/expected/codex/`

**Interfaces:**
- Consumes: `Adapter`, `Output`.
- Produces: `CodexAdapter`; constant `CODEX_SKILLS_DIR = ".agents/skills"` (PROVISIONAL, confirmed in Task 6b); agents emitted as `.codex/agents/epiflow-<name>.toml` (TOML written by hand: `name`, `description`, `developer_instructions` as multiline literal string, `model`); context file `AGENTS.md`.

- [ ] **Step 1: Write failing tests**: `test_agent_is_valid_toml` (parse with `tomllib`, assert `name`, `model`, and instructions equal rendered body, including body containing `"""` and backslashes), `test_skill_path_uses_constant`, `test_context_file_is_agents_md`, `test_unsupported_field_warns`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_adapter_codex -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `CodexAdapter`; TOML string escaping helper in the adapter (stdlib `tomllib` reads only, so write with a small escaper).
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: Codex adapter`

### Task 6b: Verify Codex skill path and model names against current docs

**Files:**
- Modify: `adapters/codex.py` (constant and tier table), `tests/fixtures/expected/codex/` if the path changes

**Interfaces:**
- Consumes: `CODEX_SKILLS_DIR`, `CodexAdapter.tier_models`.

- [ ] **Step 1: Look up** the current Codex documentation (official docs/repo) for: where project skills are read from (spec suggests `.agents/skills/`), whether skills use `SKILL.md` frontmatter, the `.codex/agents/*.toml` schema, and current model names. If docs are unreachable, keep the provisional value and add a `TODO(verify)` note to `docs/`.
- [ ] **Step 2: Update** the constant, table and golden files; add a comment with source and date.
- [ ] **Step 3: Run** `python3 -m unittest discover -s tests -v`. Expected: PASS.
- [ ] **Step 4: Commit** `chore: confirm Codex paths and models`

### Task 7: Exporter, managed sections, idempotency

**Files:**
- Create: `core/managed.py`, `core/export.py`, `tests/test_managed.py`, `tests/test_export.py`

**Interfaces:**
- Consumes: `load_catalog`, `select_items`, `render`, `ADAPTERS`, config dict `{niveau, guidage, autonomie, ticket_source, providers: [str], include: [str], exclude: [str]}`.
- Produces:
  - `managed.upsert_section(existing: str|None, body: str) -> str` with markers `<!-- epiflow:start -->` / `<!-- epiflow:end -->`; `ManagedSectionError` if markers damaged/duplicated.
  - `managed.is_generated(content: str) -> bool` (header check).
  - `export.run(project: Path, config: dict, catalog_root: Path, dry_run: bool = False) -> ExportReport` where `ExportReport: written: list[str], unchanged: list[str], pruned: list[str], warnings: list[str]`.
  - Behavior: refuses if `project` is the epiflow clone; writes a path only if absent or `is_generated`; an existing non-generated file at an `epiflow-` path is skipped with a warning (never overwritten); prunes generated `epiflow-*` files no longer selected; no write when content identical (mtime unchanged).

- [ ] **Step 1: Write failing tests**: `test_upsert_creates_section_in_empty_file`, `test_upsert_preserves_user_content_byte_identical` (before/after text outside markers equal), `test_upsert_replaces_existing_section`, `test_damaged_markers_raise_and_file_untouched`, `test_export_twice_is_idempotent` (second run: `written == []`, tree hash equal), `test_never_overwrites_unmanaged_epiflow_file`, `test_prune_after_level_lowered` (avancé then débutant removes pr-github files, leaves user-owned files), `test_exclude_removes_item`, `test_refuses_clone_as_target`, `test_dry_run_writes_nothing`, `test_matrix_provider_by_level_expected_tree` (3 providers x 3 levels vs expected file lists, using the fixture catalog).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_managed tests.test_export -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `core/managed.py` and `core/export.py`. Write files atomically (temp file + `os.replace`). Adapter warnings are copied to the report.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: idempotent exporter with managed sections`

### Task 8: `epiflow.yml`, onboarding and launcher

**Files:**
- Create: `core/config.py`, `epiflow.py`, `tests/test_config.py`, `tests/test_launcher.py`

**Interfaces:**
- Consumes: `yamlmini`, `export.run`, `catalog.LEVELS`, `ADAPTERS`.
- Produces:
  - `config.load(path) -> dict`, `config.write(path, cfg)`, `config.default_for(level) -> dict`, `config.validate(cfg, catalog) -> None` raising `ConfigError` (French message listing valid values for level, guidage, autonomie, ticket_source in `jira|github|trello|aucune`, providers, include/exclude names).
  - `epiflow.py` CLI: `python3 epiflow.py [--project PATH] [--niveau N] [--provider P ...] [--tickets S] [--guidage G] [--autonomie A] [--include X ...] [--exclude X ...] [--non-interactive] [--export-only] [--dry-run]`. With `--export-only` it reads existing `epiflow.yml` and re-exports (the "change a setting" path). Interactive questions in French (niveau, provider(s), source de tickets); `input` injected via `epiflow.main(argv, input_fn=input, out=sys.stdout)` for testing.
  - `epiflow.check_gh() -> str` returning `"ok" | "absent" | "non connecté"` via `shutil.which` and `gh auth status`; ticket connection instructions printed per source (Jira/Trello MCP official, `gh auth login`); never writes MCP config or credentials.
  - Exit codes: 0 ok, 2 invalid config/usage.

- [ ] **Step 1: Write failing tests**: `test_beginner_defaults_explique_suggere`, `test_levels_defaults_intermediate_advanced`, `test_interactive_answers_write_epiflow_yml` (scripted `input_fn`), `test_non_interactive_flags_no_prompt` (input_fn raises if called), `test_bad_level_exits_2_with_valid_values_in_french`, `test_unknown_include_exits_2_nothing_written`, `test_export_only_applies_edited_guidage` (edit file to `fait`, re-run, exported text changes), `test_gh_missing_warns_and_export_continues` (patch `check_gh`), `test_missing_project_path_error`, `test_tickets_none_prints_paste_hint`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_config tests.test_launcher -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `core/config.py` and `epiflow.py` (`argparse`; all user-facing strings in French; `epiflow.yml` written in project root with a French header comment).
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: onboarding, epiflow.yml and launcher`

### Task 9: Catalog content, part 1 (learning skills)

**Files:**
- Create: `catalog/skills/compagnon/SKILL.md`, `catalog/skills/pedagogue/SKILL.md`, `catalog/skills/guide-implementation/SKILL.md`, `catalog/skills/journal/SKILL.md`, `catalog/skills/slides/SKILL.md`; update `catalog/levels.yml`; Test: `tests/test_catalog_content.py`

**Interfaces:**
- Consumes: neutral format (Task 2), template variables (Task 3).
- Produces: five items. Levels: compagnon `débutant`, pedagogue `débutant`, guide-implementation `intermédiaire`, slides `débutant`, journal `débutant`. Bodies in English; they instruct the model to reply to the student in French. Each body includes `{{guidage_text}}` and `{{autonomie_text}}`. compagnon routes to the other installed skills by name. journal writes a decisions markdown (`docs/journal.md` in target), never raw transcripts. slides: Marp-style markdown deck (decision recorded in a body comment; PDF export left to the student's tooling), for mid-term and soutenance.

- [ ] **Step 1: Write failing tests** in `tests/test_catalog_content.py` over the real catalog: `test_real_catalog_loads`, `test_all_items_render_for_all_providers_and_settings` (3 providers x 3 guidage x 3 autonomie, no `UnknownVariableError`), `test_bodies_instruct_french_replies` (each skill body contains `French`), `test_journal_forbids_transcripts` (body contains "never" + "transcript"), `test_compagnon_mentions_each_installed_skill` (names in levels.yml for the level appear), `test_beginner_set_matches_spec` (débutant installs compagnon, pedagogue, slides, journal and not guide-implementation/pr-github/workflow-orchestration).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_catalog_content -v`. Expected: FAIL.
- [ ] **Step 3: Write** the five SKILL.md files and `levels.yml` lists. Keep each prompt short and focused on one role.
- [ ] **Step 4: Run** full suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: catalog skills for learning and companionship`

### Task 10: Catalog content, part 2 (pr-github and orchestration with sequential fallback)

**Files:**
- Create: `catalog/skills/pr-github/SKILL.md`, `catalog/workflows/workflow-orchestration.md`, `catalog/agents/lecteur-ticket.md`, `catalog/agents/lecteur-code.md`, `catalog/agents/implementeur.md` (template expanded into three agents); Modify: `core/export.py`, `adapters/base.py`, `catalog/levels.yml`, `tests/test_catalog_content.py`, `tests/test_export.py`

**Interfaces:**
- Consumes: `Adapter.supports_subagents`, `Adapter.effective_tiers()`, `tier` field.
- Produces:
  - `implementeur.md` sets `expand_tiers: true` (no `tier`): export expands it into `implementeur-rapide`, `implementeur-equilibre`, `implementeur-puissant` (accent-free names) one per effective tier, each with its own `model`.
  - `workflow-orchestration` body follows spec section 8 (steps 1-5), names the agents with the `epiflow-` prefix, uses `{{ticket_source}}` (gh for GitHub, MCP for Jira/Trello, paste fallback), and delegates PR to `epiflow-pr-github`. Contains an `epiflow:sequential` override block (single agent, same steps, no sub-agents) used when `adapter.supports_subagents` is False; the matching sub-agent block is stripped in that case, and reader/implementer agents are not generated.
  - `pr-github` uses `gh pr create`, asks for confirmation before creating, level `avancé`.
  - lecteur-ticket and lecteur-code have `tier: rapide`.

- [ ] **Step 1: Write failing tests**: `test_three_implementers_generated_per_provider` (names `epiflow-implementeur-rapide|equilibre|puissant` in each provider's output at avancé), `test_implementers_have_distinct_models_or_merge`, `test_readers_use_rapide_tier`, `test_workflow_names_existing_agents` (every `epiflow-*` agent named in the workflow body exists in the exported tree), `test_sequential_fallback_has_no_agent_references_and_no_agents_emitted` (force `supports_subagents=False`), `test_pr_github_requires_confirmation_and_gh` (body mentions `gh pr create` and asking the user first), `test_ticket_source_variants_render` (jira/github/trello/aucune each produce the right instruction), `test_advanced_set_complete`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_catalog_content tests.test_export -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the expansion and fallback in `core/export.py` (provider-neutral, driven by adapter attrs) and write the catalog files.
- [ ] **Step 4: Run** full suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: orchestration workflow, agents and pr-github`

### Task 11: End-to-end test

**Files:**
- Create: `tests/test_end_to_end.py`

**Interfaces:**
- Consumes: `epiflow.main`, real `catalog/`.

- [ ] **Step 1: Write tests** (subprocess `python3 epiflow.py --non-interactive ...` into a temp project): `test_e2e_each_provider_each_level` (exit 0; expected top-level dirs per provider; no file outside `.claude/.gemini/.codex/.agents`, context file, `epiflow.yml`), `test_e2e_existing_claude_md_preserved`, `test_e2e_second_run_idempotent`, `test_e2e_change_guidage_and_reexport` (text for `fait` appears, `explique` text gone), `test_e2e_no_third_party_imports` (scan all `.py` imports against `sys.stdlib_module_names`).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_end_to_end -v`. Expected: PASS if prior tasks are right; otherwise fix the failing earlier module, not the test.
- [ ] **Step 3: Commit** `test: end-to-end export coverage`

### Task 12: French documentation

**Files:**
- Create: `README.md`, `docs/demarrage.md`, `docs/niveaux-et-reglages.md`, `docs/ajouter-un-element.md`, `docs/providers.md`, `docs/tickets.md`; Test: `tests/test_docs.py`

**Interfaces:**
- Consumes: CLI flags (Task 8), catalog format (Task 2), levels.

- [ ] **Step 1: Write failing tests**: `test_docs_exist`, `test_readme_flags_match_cli` (every `--flag` in `epiflow.py --help` appears in `docs/demarrage.md`), `test_readme_mentions_update_policy` (contains `git pull` and the re-run of the export).
- [ ] **Step 2: Run** `python3 -m unittest tests.test_docs -v`. Expected: FAIL.
- [ ] **Step 3: Write** docs in French: what the repo is (a toolbox, not an app), quick start, the three levels and two settings, `include`/`exclude`, how to add a catalog element and per-provider override blocks, provider paths/limits and the sequential fallback, ticket connection instructions (no credentials stored), update policy (`git pull` then re-run `python3 epiflow.py --export-only`), out-of-v1 list.
- [ ] **Step 4: Run** full suite. Expected: PASS.
- [ ] **Step 5: Commit** `docs: French documentation`

---

## Self-Review

- **Spec coverage:** section 5 -> Tasks 2,4-6; 6 -> Task 8; 7 -> Tasks 9-10; 8 -> Task 10; 10 bullets: settings text only/templating -> Tasks 2,3,8; existing files/prefix/markers -> Task 7; fidelity/warnings/overrides -> Tasks 3,4; tickets/gh -> Task 8; tier names/merge -> Tasks 4-6, 6b; onboarding flags/include/exclude -> Tasks 2,8; section 11 items: Codex path -> 6b, slides format -> 9, exporter tests -> 7,11, update policy -> 12. Out-of-v1 respected (no task for UI/MCP/npm/transcripts).
- **Types:** `Item`, `Catalog`, `Output`, `Adapter` (`effective_tiers`, `supports_subagents`), `ExportReport`, config keys (`niveau, guidage, autonomie, ticket_source, providers, include, exclude`) are used identically across tasks.
- **Proportion:** signatures, test names and assertions only.

## Spec gaps / contradictions (decisions taken)

1. Stdlib has no YAML parser, yet the spec requires `levels.yml`, `epiflow.yml` and frontmatter: Task 1 adds a restricted YAML-subset parser.
2. Section 6 says skills "read" `epiflow.yml`; section 10 says settings are templated at export. Plan follows section 10.
3. Section 7 labels a "niveau par défaut" column while section 5 says frontmatter has "niveau minimal"; treated as the same field `level`.
4. Spec does not define the provider override block syntax or the generated-file marker; chosen in "Neutral format decisions".
5. Spec silent on pruning files when level/exclude changes; Task 7 prunes generated `epiflow-` files only.
6. Which level installs the helper agents is unspecified; they ship with `workflow-orchestration` at `avancé`. Intermediate students can `include` them.
7. Codex skill path and all model names are unverified; Task 6b and the per-adapter doc-lookup steps cover this.
