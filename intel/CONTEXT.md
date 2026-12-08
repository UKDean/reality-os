# intel/ context

**Job**: The Skills Intelligence Network — discover, inspect, analyze, index, compose and install third-party Agent Skills without ever executing them.

Start with the [repository entry map](../AGENTS.md), then read this file before touching any module here.

## Inputs

- `intel/registry.py` — install record and byte-exact backups. Read before touching `intel/install.py` or `intel/manage.py`; they update and roll back through it.
- `intel/net.py` — central network policy (the only module allowed to open connections). Read before any change that fetches.
- `intel/analyze.py` — produces the index record that `intel/store.py`, `intel/graph.py` and `intel/compose.py` consume.
- `docs/DESIGN-v0.2.md` — active product plan this code implements.
- `docs/adr/decisions.md` — current decision record.

## Do NOT load

- `docs/architecture/` — older proposals and planning reviews.
- `docs/requirements/` — earlier requirement drafts.
- `index/` and `site/` — build outputs of `directory.py`, not sources.
- `skills/` and `templates/` — content under analysis, not tooling.

## Rules

- [ADR-0003 — standard-library Python tooling](../docs/adr/decisions.md): no third-party runtime dependencies.
- [ADR-0006 — independent modules](../docs/adr/decisions.md): one service per module, no cross-imports.
- [ADR-0007 — third-party skills are untrusted](../docs/adr/decisions.md): text is read, never executed.
- [ADR-0008 — store metadata, not content](../docs/adr/decisions.md); [ADR-0010 — composites reference skills](../docs/adr/decisions.md).

## Check

```
python3 -m unittest discover -s tests -v
```

Every module change must keep the offline suite green.
