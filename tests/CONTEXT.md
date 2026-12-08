# Test suite context

## Job

`tests/` verifies the intelligence package and the repository's deterministic quality gates.

## Inputs

- Start with the [repository entry map](../AGENTS.md).
- Read `tests/test_intel.py` before changing intelligence behavior or its test fixtures.
- Read `tests/test_validate.py` before changing validator behavior or its fixtures.
- Read the implementation under test and the relevant ADR before changing expected behavior.
- Keep tests offline and use temporary directories for filesystem state.

## Do NOT load

- Do not load `docs/architecture/` or `docs/requirements/` unless a test concerns a specific historical decision.
- Do not load `index/` or `site/` for ordinary test changes.
- Do not execute imported skill scripts in tests; assert that inspection stays static.

## Rules

- [ADR-0003: standard-library tooling](../docs/adr/decisions.md#adr-0003--standard-library-python-tooling-2026-11-23-accepted) keeps the test suite dependency-free.
- [ADR-0007: untrusted skills](../docs/adr/decisions.md#adr-0007--third-party-skills-are-untrusted-and-never-executed-2026-11-23-accepted) forbids running third-party skill code.

## Check

Run `python3 -m unittest discover -s tests -v` from the repository root.
