# REALITY OS

[English](README.md) | [简体中文](README.zh-CN.md) | [العربية](README.ar.md)

**Intelligence That Works in the Real World.**

Open-source [Agent Skills](https://agentskills.io) for real-life problems: scams, money, travel, work, research and more. Every skill follows one method and labels what it actually knows.

> **Status: v0.1.1.** `inspect` (GitHub links and local folders), `export` and `install` (Claude Code) work. One pilot skill exists; more are planned. See the [changelog](CHANGELOG.md) and the [roadmap](ROADMAP.md).
>
> **Contributors welcome.** Read [CONTRIBUTING.md](CONTRIBUTING.md) and look for issues labeled `good first issue`.

## Inspect a skill before you install it

Found a skill on GitHub? See exactly what it is before you give it to your AI agent:

```bash
python3 -m intel inspect https://github.com/anthropics/skills/tree/main/skills/pdf
```

The **Trust Report** shows:
- the exact commit everything was read from, and a pinned link;
- the license;
- every file with its hash, and any file that could not be scanned;
- what the skill can make an agent do (scripts, commands that run when it loads, hooks, tool permissions);
- security findings and quality checks;
- which agents would load it from each install folder;
- a verdict: `NO_KNOWN_ISSUES`, `NEEDS_REVIEW` or `BLOCKED`.

It also works on a **folder on your computer**, with no network. Symlinks and special files are flagged and never followed, and operating-system files (`.DS_Store`, `._*`, `.git/`) are listed as excluded:

```bash
python3 -m intel inspect ~/.claude/skills/some-skill
```

Add `--json` for machine-readable output. The exit code is 0, 1 or 2 for the three verdicts (3 on error), so you can use it in scripts and CI. Nothing is installed and nothing is executed.

> **Static inspection only. Not proof of safety.** Always read a skill before you install it.

### Export for Claude.ai or ChatGPT

```bash
python3 -m intel export https://github.com/anthropics/skills/tree/main/skills/pdf --out ~/Downloads
```

This writes a ZIP of the exact inspected files, plus its Trust Report, for you to **upload manually**. Blocked skills, and skills with files that could not be scanned, are never exported. See [docs/EXPORT.md](docs/EXPORT.md).

### Install for Claude Code

```bash
python3 -m intel install https://github.com/anthropics/skills/tree/main/skills/pdf --scope user
```

- `--scope user` installs into `~/.claude/skills/<name>/`; `--scope project` into `<project>/.claude/skills/<name>/`.
- `--agent agents` installs into the shared `.agents/skills/` folder instead (`~/.agents/skills/` or `<project>/.agents/skills/`), which OpenAI Codex, Gemini CLI, GitHub Copilot CLI and others read. The agents that read the folder are shown before you confirm.
- Before anything is written, you see the destination, which other agents read that folder, and what the skill can do. You then **type the skill name** to confirm.
- Files are **copied, never linked**, and verified after writing. An existing skill folder is never replaced, and nothing is installed through a symlinked folder.
- Tool permissions the skill asks for (`allowed-tools`) must be approved by repeating them with `--approve-tools`.
- The same rules as `export` apply: no `BLOCKED` skills, `NEEDS_REVIEW` only with `--accept-review`, no unscanned files.

Nothing is executed by REALITY OS. Claude Code (and the other agents listed) may run a skill's scripts with their own permissions.

### Update

```bash
python3 -m intel update pdf
```

- Fetches the skill again from where it was installed (the same branch, or a local folder), at one pinned commit.
- Shows what changed before anything is written: files added, removed and modified; new or removed scripts; load-time `!` commands; hooks; tool permissions; and the verdict before and after.
- The same rules as `install`: no `BLOCKED` version, `NEEDS_REVIEW` only with `--accept-review`, tool permissions approved with `--approve-tools`, and you type the skill name to confirm.
- Refused if you changed the installed files. The current version keeps its backup, so `rollback` restores it. A failed update leaves the old version in place.
- Updates never run on their own. Use `--ref BRANCH` to follow another branch, or a skill installed from a fixed commit.

### Roll back or uninstall

```bash
python3 -m intel rollback pdf     # restore the previous version
python3 -m intel uninstall pdf    # remove it
```

- Only skills that REALITY OS installed (they are in `~/.reality-os/installs.json`). Other skill folders are never touched.
- Only if the folder is **unchanged** since install. If you edited, added or removed a file, the command lists the changes and stops: your edits are never deleted.
- `rollback` goes one version back. The backup is inspected again with the same rules as `install`, staged, verified, then swapped in.
- You type the skill name to confirm. Backups are kept, so a removed version can be installed again.
- If the same name is installed in two places, pick one with `--path`.

## Why it's different

Most skill collections tell an agent *what to say*. REALITY OS skills make the agent **prove what it says**:

| Every skill must… | Enforced by |
|---|---|
| Follow six steps: **Understand → Investigate → Reason → Plan → Execute → Verify** | Required sections (CI) |
| Label claims as `VERIFIED` (with source and date), `ASSUMPTION`, `ESTIMATE` or `UNKNOWN` | [The protocol](framework/reality-protocol.md), shipped inside each skill |
| Never invent sources, prices, laws or completed actions | The protocol + eval cases |
| Define edge cases, failure handling and safety boundaries | Required sections (CI) |
| Ship test cases, including adversarial and safety ones | `evals/evals.json` gate (CI) |
| Contain no secrets, hidden characters, injection phrases or unsafe scripts | Security gates (CI) |

## Skills

| Skill | Domain | Risk | Status |
|---|---|---|---|
| [`scam-check`](skills/scam-check/SKILL.md) | Digital literacy | high | Pilot: passes automated gates; behavioral evals not yet run |

The 14 planned skills are listed in the [report](docs/research/phase-1-2-report.md#5-proposed-initial-15-skills).

## Try it now (manual install)

A skill is just a folder. Copy it to the folder your agent reads:

```bash
cp -R skills/scam-check ~/.claude/skills/
```

The paths below are based on the linked vendor docs. The Cursor, Copilot CLI, and Gemini CLI entries were checked against those docs on **2026-12-07**. This is a documentation check, not an installation test; Phase 7 will test these agents.

| Agent | Project folder | User folder | Source |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | Anthropic docs |
| OpenAI Codex | `.agents/skills/` | `~/.agents/skills/` | [Codex docs](https://learn.chatgpt.com/docs/build-skills.md) |
| Cursor (Grok Build desktop) | `.cursor/skills/`, `.agents/skills/` | `~/.cursor/skills/`, `~/.agents/skills/` | [Grok Build desktop docs](https://docs.grok.com/build/agents-window/skills) |
| GitHub Copilot CLI | `.github/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.copilot/skills/`, `~/.agents/skills/` | [GitHub Copilot CLI docs](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) |
| Gemini CLI | `.gemini/skills/`, `.agents/skills/` | `~/.gemini/skills/`, `~/.agents/skills/` | [Gemini CLI docs](https://geminicli.com/docs/cli/skills/) |

Note: the Gemini CLI page states that Gemini CLI was replaced by Antigravity CLI on 2026-06-18 for some account types (checked 2026-12-08).

## Skills Intelligence Network (prototype)

REALITY OS also discovers third-party skills on GitHub, analyzes them **without trusting or running them**, maps their relationships, and composes them into versioned workflows. Original files are never copied; composites only reference them. See the [architecture](docs/intel/architecture.md).

```bash
python3 -m intel run --query "topic:agent-skills" --max-repos 5
```

```bash
python3 -m intel compose "I want to start a small bakery business"
```

`run` writes `index/skills.json` (metadata + analysis), `index/graph.json` (duplicate, complementary, workflow, depends and conflict edges) and `site/directory.html` (a searchable static directory). Set `GITHUB_TOKEN` for higher rate limits (optional). Categories, quality scores and conflicts are **heuristics**, and the directory labels them that way.

## Develop and validate

Requires Python 3.10+ and nothing else.

```bash
python3 tools/sync_framework.py
```

```bash
python3 tools/validate.py
```

```bash
python3 -m unittest discover -s tests -v
```

The validator also checks repository routing files: relative Markdown links and
backticked paths listed under an `Inputs` heading in `AGENTS.md` and
`CONTEXT.md` files outside `skills/` must exist. `CLAUDE.md` must contain only
`@AGENTS.md`, and the root `AGENTS.md` is limited to 60 lines. Findings use
`RT001` (broken link), `RT002` (missing input), `RT003` (invalid `CLAUDE.md`),
`RT004` (oversized `AGENTS.md`), and `RT005` (unreadable routing file).

To start a new skill, copy [`templates/skill/`](templates/skill/SKILL.md) and follow the comment at the top.

## Documents

- [v0.1 design: inspect a skill before you install it](docs/DESIGN-v0.1.md)
- [Roadmap](ROADMAP.md)
- [Planning archive (background, mostly proposals)](docs/architecture/README.md)
- [Research, competitive analysis & architecture](docs/research/phase-1-2-report.md)
- [Architecture decisions](docs/adr/decisions.md)
- [Reality Verification Protocol](framework/reality-protocol.md)

## Contributing

Help is welcome with skills, security rules, agent support, documentation and bug fixes.

- How to start: [CONTRIBUTING.md](CONTRIBUTING.md)
- What we are building next: [ROADMAP.md](ROADMAP.md)
- Reporting a vulnerability: [SECURITY.md](SECURITY.md) (please do not use public issues)
- Community rules: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## License

[MIT](LICENSE)
