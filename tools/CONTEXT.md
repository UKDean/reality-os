# Tooling context

## Job

`tools/` contains repository maintenance, synchronization and validation commands.

## Inputs

- Start with the [repository entry map](../AGENTS.md).
- Read `tools/validate.py` before changing repository quality gates.
- Read `tools/frontmatter.py` before changing frontmatter parsing or validation.
- Read `tools/sync_framework.py` and `framework/reality-protocol.md` before changing synchronization.
- Read `tests/test_validate.py` for validator behavior and fixtures.

## Do NOT load

- Do not load `docs/architecture/` or `docs/requirements/` for routine tooling edits; prefer current docs and accepted ADRs.
- Do not load `index/` or `site/` unless the task changes generated output.
- Do not add code that executes imported third-party skills.

## Rules

- [ADR-0003: standard-library tooling](../docs/adr/decisions.md#adr-0003--standard-library-python-tooling-2026-11-23-accepted) keeps tools dependency-free.
- [ADR-0007: untrusted skills](../docs/adr/decisions.md#adr-0007--third-party-skills-are-untrusted-and-never-executed-2026-11-23-accepted) requires static handling of imported skills.

## Check

Run `python3 tools/validate.py` from the repository root.
