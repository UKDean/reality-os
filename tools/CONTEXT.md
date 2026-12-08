# tools/ context

**Job**: The automated quality gates and maintenance scripts — a strict SKILL.md frontmatter parser, the skill validator, and the protocol-file sync helper.

## Inputs

- `tools/frontmatter.py` — the strict frontmatter parser. Read before touching `tools/validate.py`; validation of frontmatter goes through it.
- `templates/skill/SKILL.md` — the known-good shape the gates enforce.
- `framework/reality-protocol.md` — the file `tools/sync_framework.py` copies into every skill's references folder.
- `docs/adr/decisions.md` — current decision record.

## Do NOT load

- `intel/` — the intelligence network; these scripts must stay import-free of it.
- `docs/architecture/` and `docs/requirements/` — historical drafts.
- `index/` and `site/` — build outputs.
- `skills/` — except when actually validating a skill.

## Rules

- [ADR-0003 — standard-library Python tooling](../docs/adr/decisions.md): only the Python standard library (no YAML module — `frontmatter.py` exists because of this).
- [ADR-0004 — strict frontmatter subset](../docs/adr/decisions.md): one-level `metadata` mapping, nothing else; reject, never guess.
- [ADR-0005 — deterministic gates](../docs/adr/decisions.md): identical input produces the identical verdict.

## Check

```
python3 tools/validate.py
python3 tools/sync_framework.py --check
```

Exit code 0 = all gates passed.
