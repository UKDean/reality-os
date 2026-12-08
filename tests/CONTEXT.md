# tests/ context

**Job**: Offline unittest suites — `test_intel.py` exercises the intelligence network against a fake GitHub and synthetic skills; `test_validate.py` breaks exactly one rule at a time and asserts the validator reports that rule's code.

## Inputs

- `tools/validate.py` — the quality gates under test. Read before touching `tests/test_validate.py`.
- `templates/skill/SKILL.md` — the known-good skill the tests copy and mutate.
- `intel/registry.py` — install record format; read before changing `tests/test_intel.py` cases that touch install state.
- `docs/adr/decisions.md` — the rules each test enforces.

## Do NOT load

- `intel/net.py` — tests are offline by design; network is faked, never imported.
- `docs/architecture/` and `docs/requirements/` — historical drafts.
- `index/` and `site/` — build outputs.
- `skills/` — except for fixture copies.

## Rules

- [ADR-0005 — deterministic gates](../docs/adr/decisions.md): every gate change needs a test that breaks exactly one rule.
- Tests must never require a network connection or execute third-party content.

## Check

```
python3 -m unittest discover -s tests -v
```

Run from the repository root; both suites must pass.
