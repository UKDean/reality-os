"""Skill intelligence engine: static analysis of an untrusted third-party skill.

Turns a RawSkill into an index record: capabilities (terms), category, workflow
stage, spec compatibility, heuristic quality, dependencies, maintenance,
security risk and license class. Reads text only — never runs anything.
Categories, stages and quality are keyword heuristics, labeled as such.
"""

from __future__ import annotations

import posixpath
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate as _gates  # noqa: E402  (shared security patterns, ADR-0003)

PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0",
              "Unlicense", "0BSD", "Zlib", "MIT-0", "BSL-1.0"}
COPYLEFT_PREFIXES = ("GPL-", "AGPL-", "LGPL-", "MPL-", "EPL-", "CC-BY-SA-")
SPDX_TOKEN = re.compile(r"\b(MIT|Apache-2\.0|BSD-[23]-Clause|ISC|CC0-1\.0|Unlicense|0BSD|"
                        r"Zlib|MIT-0|BSL-1\.0|[AL]?GPL-[23]\.0[-a-z]*|MPL-2\.0|EPL-2\.0|"
                        r"CC-BY-SA-4\.0)\b", re.I)

CATEGORY_KEYWORDS = {
    "software": "code coding developer git test debug api deploy refactor typescript python "
                "javascript react frontend backend database sql docker kubernetes pull request repo",
    "research": "research paper study literature scientific citation academic evidence analysis data",
    "business": "business startup market marketing sales customer company competitor strategy "
                "revenue pricing product entrepreneur formation incorporate",
    "personal-finance": "budget finance financial money tax invoice accounting expense investment "
                        "savings cash loan",
    "legal": "legal law contract compliance regulation license terms policy gdpr privacy",
    "learning": "learn learning course teach tutor study lesson education quiz curriculum",
    "career": "resume career job interview hiring linkedin recruiter cover letter",
    "communication": "email write writing negotiation presentation slides message communication "
                     "meeting memo",
    "productivity": "productivity task todo calendar schedule plan planning notes organize",
    "documents": "pdf docx word excel xlsx spreadsheet pptx powerpoint document documents",
    "design": "design ui ux figma brand logo color typography css layout",
    "travel": "travel trip flight hotel itinerary visa",
    "digital-literacy": "scam phishing security fraud privacy password",
    "accessibility": "accessibility a11y wcag screen reader contrast alt text",
    "sustainability": "sustainability carbon energy climate emissions recycling",
}
STAGES = ["investigate", "analyze", "plan", "produce", "verify"]
STAGE_KEYWORDS = {
    "investigate": "research search gather collect find discover explore fetch scrape lookup sources",
    "analyze": "analyze analysis evaluate assess compare model forecast calculate financial risk "
               "metrics",
    "plan": "plan planning design strategy roadmap outline architecture spec requirements",
    "produce": "write generate create build draft implement compose produce make document",
    "verify": "review test verify check audit validate lint qa proofread",
}
STOPWORDS = _gates.STOPWORDS | set(
    "skill skills agent agents claude can should will also any all more other such these those "
    "using based only must not into over like then than each have has been was were who "
    "want need would small big new get help please make sure way thing things just".split())

BLOCKING_SCRIPT = {"pipe download to shell", "rm -rf on root or home"}
EXTRA_PATTERNS = [
    # (code, risk, label, regex, where) where: "scripts" | "all"
    ("SE010", "medium", "network access in script",
     re.compile(r"(\bimport\s+(requests|httpx|aiohttp|urllib3|socket)\b|\bfrom\s+(requests|httpx|aiohttp)\b|"
                r"\brequests\.|urllib\.request|http\.client|\bfetch\(|\baxios\b|\bcurl\s|\bwget\s|\bsocket\.)"),
     "scripts"),
    ("SE011", "high", "reads credential files",
     # ".env" files (".env", "~/.env", "config/.env", "secrets.env") but not environment
     # variables in code (process.env, context.env, dependencies.env, process.env.HOME).
     re.compile(r"(\.ssh/|\.aws/credentials|\.netrc|keychain|id_rsa|\.npmrc|\.pypirc|"
                r"(?<![\w$])\.env\b|"
                r"(?<=[/\"'`\s])(?!(?:process|context|ctx|options|opts|this|self|dependencies|deps|meta)"
                r"\.env\b)[\w-]+\.env\b(?![\w(.\[]))"),
     "scripts"),
    ("SE012", "high", "asks to bypass agent permissions or sandbox",
     re.compile(r"(dangerously-skip-permissions|bypassPermissions|--yolo|disable (the )?sandbox|"
                r"skip (all )?(permission|approval) (prompts|checks))", re.I), "all"),
    ("SE014", "medium", "long encoded blob (possible obfuscation)",
     re.compile(r"[A-Za-z0-9+/]{200,}={0,2}"), "all"),
    ("SE019", "high", "sets up persistence outside the agent",
     # Writes or registrations that make code run again later without the agent:
     # shell profile writes, cron installs/edits, launchd loads, systemd enables,
     # Windows scheduled tasks, Run-key registrations and Startup-folder writes.
     # Reads (cat ~/.bashrc, crontab -l, systemctl status) are not flagged.
     re.compile(r"("
                r"(?:>>|[^\w=<>-]>)\s*[\"']?(?:~\/|\$HOME\/|/home/[\w.-]+\/|/root\/)?[\"']?\.(?:bashrc|zshrc|profile|bash_profile|zshenv|zprofile)\b"
                r"|\bcrontab\b(?!\s+-l\b)"
                r"|/etc/cron(?:\.d|tab)?\b"
                r"|\blaunchctl\s+(?:load|bootstrap|submit|enable)\b"
                r"|(?:~/)?Library/Launch(?:Agents|Daemons)/"
                r"|\bsystemctl\s+(?:enable|mask)\b"
                r"|(?:/etc/systemd/|~?/\.config/systemd/|/usr/lib/systemd/system/)"
                r"|\bschtasks\b\s+/create\b"
                r"|\breg(?:\.exe)?\s+add\b[^\n]*\\(?:RunOnce|Run)\b"
                r"|(?:Programs[/\\]Startup|Shell:startup)"
                r")", re.I),
     "scripts"),
]
RISK_ORDER = ["low", "medium", "high", "blocked"]
SCRIPT_EXT = {".py", ".sh", ".bash", ".zsh", ".fish", ".js", ".mjs", ".cjs", ".ts", ".rb",
              ".ps1", ".pl", ".php", ".bat", ".cmd"}
SAFETY_NOTE = "Static inspection only. Not proof of safety."
# Claude Code runs !`command` lines in a skill before the model sees the content.
# The "!" must start the token: `!` inside a code span (Dart's `!`) or after a word
# (Rust's `assert_eq!`) is code being discussed, not a command.
LOAD_COMMAND_RE = re.compile(r"(?<![`\w])!`([^`\n]+)`")


def capabilities(skill_md: str, texts: dict, fields: dict) -> dict:
    """What a skill can make an agent do, as declared or visible in its files."""
    commands = []
    for name, text in {"SKILL.md": skill_md, **texts}.items():
        if name == "SKILL.md" or name.lower().endswith((".md", ".markdown")):
            commands += [{"file": name, "command": m.group(1).strip()[:120]}
                         for m in LOAD_COMMAND_RE.finditer(text)]
    hooks = fields.get("hooks")
    return {
        "load_time_commands": commands,
        "hooks": bool(hooks) and hooks not in ("[]", "{}", "null", "~"),
        "allowed_tools": str(fields.get("allowed-tools") or "") or None,
        "scripts": sorted(n for n, t in texts.items() if is_script(n, t)),
    }


def is_script(path: str, text: str = "") -> bool:
    """Files an agent could run: anything under scripts/, script extensions, or a shebang."""
    return (path.startswith("scripts/") or posixpath.splitext(path)[1].lower() in SCRIPT_EXT
            or text.startswith("#!"))


def verdict(risk: str, coverage_complete: bool) -> str:
    """BLOCKED, NEEDS_REVIEW or NO_KNOWN_ISSUES. Never NO_KNOWN_ISSUES if any file went unscanned."""
    if risk == "blocked":
        return "BLOCKED"
    if risk in ("medium", "high") or not coverage_complete:
        return "NEEDS_REVIEW"
    return "NO_KNOWN_ISSUES"


# ---------------------------------------------------------------------------
def lenient_frontmatter(text: str) -> tuple[dict, str, str | None]:
    """Parse common YAML frontmatter shapes found in the wild without executing YAML.

    Supports scalars, quoted strings, block scalars (| and >) and one-level
    mappings. Lists and deeper nesting are skipped. Returns (fields, body, error).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text, "no frontmatter"
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text, "frontmatter not closed"
    fields: dict = {}
    i = 1
    while i < end:
        line = lines[i]
        m = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        i += 1
        if val in ("", "|", ">", "|-", ">-", "|+", ">+"):
            block = []
            while i < end and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i])
                i += 1
            if val == "" and block and re.match(r"^\s+[\w-]+:\s", block[0]):
                sub = {}
                for b in block:
                    mm = re.match(r"^\s+([\w-]+):\s*(.*)$", b)
                    if mm:
                        sub[mm.group(1)] = _unquote(mm.group(2).strip())
                fields[key] = sub
            elif val == "" and block and block[0].strip().startswith("- "):
                fields[key] = [b.strip()[2:].strip() for b in block if b.strip().startswith("- ")]
            else:
                parts = [b.strip() for b in block]
                fields[key] = ("\n" if val.startswith("|") else " ").join(p for p in parts if p).strip()
        else:
            fields[key] = _unquote(val)
    return fields, "\n".join(lines[end + 1:]), None


def _unquote(v: str) -> str:
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z][a-z0-9]{2,}", text.lower()) if w not in STOPWORDS]


def _best(keyword_map: dict, toks: Counter, default: str) -> str:
    scores = {k: sum(toks[w] for w in v.split()) for k, v in keyword_map.items()}
    best = max(scores, key=lambda k: (scores[k], -list(keyword_map).index(k)))
    return best if scores[best] > 0 else default


def classify_license(repo_spdx: str | None, declared: str | None) -> tuple[str, str | None, str]:
    """Return (license_class, effective_license, note). Conservative on any doubt."""
    repo_spdx = None if repo_spdx in (None, "", "NOASSERTION") else repo_spdx
    note = ""
    effective = repo_spdx
    if declared:
        m = SPDX_TOKEN.search(declared)
        if m:
            declared_id = m.group(1)
            if repo_spdx and declared_id.lower() != repo_spdx.lower():
                return "unknown", repo_spdx, (f"skill declares {declared_id} but repository is "
                                              f"{repo_spdx}: human review needed")
            effective = effective or declared_id
        else:
            return "unknown", repo_spdx, "skill declares custom terms: read them at the source"
    if not effective:
        return "unknown", None, "no license found: all rights reserved by default"
    if effective in PERMISSIVE or effective.upper() in {p.upper() for p in PERMISSIVE}:
        return "permissive", effective, note
    if effective.upper().startswith(tuple(p.upper() for p in COPYLEFT_PREFIXES)):
        return "copyleft", effective, "copyleft: conditions apply to redistribution"
    return "unknown", effective, f"license {effective} not in policy: human review needed"


def maintenance(pushed_at: str | None, archived: bool, now: datetime) -> str:
    if archived:
        return "archived"
    if not pushed_at:
        return "unknown"
    try:
        pushed = datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    days = (now - pushed).days
    return "active" if days <= 180 else "stale" if days <= 730 else "abandoned"


def security_scan(skill_md: str, texts: dict, fields: dict) -> tuple[str, list[dict]]:
    findings: list[dict] = []

    def add(code, risk, file, message):
        findings.append({"code": code, "risk": risk, "file": file, "message": message})

    scripts = {name: text for name, text in texts.items() if is_script(name, text)}
    everything = {"SKILL.md": skill_md, **texts}
    for name, text in everything.items():
        for label, pat in _gates.SECRET_PATTERNS:
            if pat.search(text):
                add("SE001", "blocked", name, f"secret-like string ({label})")
        if _gates.HIDDEN_CHARS.search(text):
            add("SE003", "blocked", name, "hidden or bidirectional unicode characters")
        for pat in _gates.INJECTION_PATTERNS:
            m = pat.search(text)
            if m:
                add("SE002", "blocked", name, f"prompt-injection phrase: {m.group(0)[:60]!r}")
        for code, risk, label, pat, where in EXTRA_PATTERNS:
            if (where == "all" or name in scripts) and pat.search(text):
                add(code, risk, name, label)
    for name, text in scripts.items():
        for label, pat in _gates.DANGEROUS_SCRIPT:
            if pat.search(text):
                add("SE004", "blocked" if label in BLOCKING_SCRIPT else "high", name, label)
    tools = str(fields.get("allowed-tools", ""))
    if re.search(r"(^|\s)Bash(\(\*\))?(\s|$)", tools):
        add("SE013", "medium", "SKILL.md", "allowed-tools grants unrestricted shell")
    caps = capabilities(skill_md, texts, fields)
    for c in caps["load_time_commands"]:
        add("SE015", "high", c["file"],
            f"runs a shell command when the skill loads: {c['command'][:60]!r}")
    if caps["hooks"]:
        add("SE016", "high", "SKILL.md", "declares hooks (commands that run on agent events)")
    risk = max((f["risk"] for f in findings), key=RISK_ORDER.index, default="low")
    return risk, findings


def dependencies(files: list, texts: dict) -> dict:
    stdlib = getattr(sys, "stdlib_module_names", set())
    py, node = set(), set()
    for name, text in texts.items():
        if name.endswith(".py"):
            for m in re.finditer(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", text, re.M):
                top = (m.group(1) or m.group(2)).split(".")[0]
                if top and top != "__future__" and (not stdlib or top not in stdlib):
                    py.add(top)
        if posixpath.splitext(name)[1] in {".js", ".mjs", ".cjs", ".ts"}:
            for m in re.finditer(r"(?:require\(|from\s+)['\"]([^'\".][^'\"]*)['\"]", text):
                node.add(m.group(1).split("/")[0])
    dep_files = sorted(f for f in files if posixpath.basename(f) in
                       {"requirements.txt", "package.json", "pyproject.toml", "Gemfile", "go.mod"})
    return {"python": sorted(py), "node": sorted(node), "files": dep_files}


def spec_check(fields: dict, path: str, repo: str, error: str | None) -> dict:
    issues = []
    if error:
        return {"compliant": False, "issues": [error]}
    name, desc = fields.get("name"), fields.get("description")
    dirname = posixpath.basename(path) if path else repo.split("/")[-1]
    if not isinstance(name, str) or not _gates.NAME_RE.match(name) or len(name) > 64:
        issues.append("name missing or not lowercase-hyphen (max 64)")
    elif name != dirname:
        issues.append(f"name '{name}' does not match directory '{dirname}'")
    if not isinstance(desc, str) or not desc.strip():
        issues.append("description missing")
    elif len(desc) > 1024:
        issues.append("description longer than 1024 characters")
    comp = fields.get("compatibility")
    if comp is not None and (not isinstance(comp, str) or len(comp) > 500):
        issues.append("compatibility longer than 500 characters")
    return {"compliant": not issues, "issues": issues}


def quality(spec: dict, desc: str, body: str, files: list, maint: str, lic_class: str) -> dict:
    heads = " ".join(h.lower() for h in re.findall(r"^#{1,3}\s+(.+)$", body, re.M))
    n_lines = len(body.splitlines())
    signals = {
        "spec_compliant": (20, spec["compliant"]),
        "says_when_to_use": (15, bool(re.search(r"\b(use (this )?when|when to use|use for|trigger)", desc + heads, re.I))),
        "reasonable_size": (15, 15 <= n_lines < 500),
        "has_examples": (10, "example" in heads),
        "has_edge_or_failure_guidance": (10, bool(re.search(r"edge|error|fail|limit|troubleshoot|safety|caveat", heads))),
        "has_supporting_files": (10, any(f.startswith(("references/", "scripts/", "assets/")) for f in files)),
        "actively_maintained": (10, maint == "active"),
        "clear_license": (10, lic_class in ("permissive", "copyleft")),
    }
    return {"score": sum(w for w, ok in signals.values() if ok),
            "signals": {k: ok for k, (_, ok) in signals.items()},
            "note": "heuristic indicator, not a human review"}


DIRECTIVE_RE = re.compile(r"\b(always|never|do not|don't|must not|must)\s+((?:[a-z]+\s+){1,3}[a-z]+)", re.I)
MENTION_RE = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`(?:\s+skill)|\bskill[:\s]+`?([a-z0-9]+(?:-[a-z0-9]+)+)`?", re.I)


def analyze(raw, now: datetime | None = None) -> dict:
    """Build an index record from a RawSkill (see docs/intel/architecture.md)."""
    now = now or datetime.now(timezone.utc)
    fields, body, err = lenient_frontmatter(raw.skill_md)
    desc = fields.get("description") if isinstance(fields.get("description"), str) else ""
    name = fields.get("name") if isinstance(fields.get("name"), str) and fields.get("name") else (
        posixpath.basename(raw.path) or raw.repo.split("/")[-1])
    meta = fields.get("metadata") if isinstance(fields.get("metadata"), dict) else {}
    toks = Counter(tokens(f"{name.replace('-', ' ')} {desc} {desc} " +
                         " ".join(re.findall(r"^#{1,3}\s+(.+)$", body, re.M))))
    spec = spec_check(fields, raw.path, raw.repo, err)
    lic_class, lic, lic_note = classify_license(raw.repo_meta.get("license"),
                                                fields.get("license") if isinstance(fields.get("license"), str) else None)
    maint = maintenance(raw.repo_meta.get("pushed_at"), raw.repo_meta.get("archived", False), now)
    risk, findings = security_scan(raw.skill_md, raw.texts, fields)
    extra = list(getattr(raw, "extra_findings", []) or [])  # e.g. symlinks found while reading files
    if extra:
        findings = findings + extra
        risk = max((f["risk"] for f in findings), key=RISK_ORDER.index, default="low")
    unscanned = dict(getattr(raw, "unscanned", {}) or {})
    coverage = {"scanned": 1 + len(raw.texts), "unscanned": unscanned, "complete": not unscanned}
    result = verdict(risk, coverage["complete"])
    directives = sorted({(("-" if m.group(1).lower() in ("never", "do not", "don't", "must not") else "+"),
                          " ".join(tokens(m.group(2)))) for m in DIRECTIVE_RE.finditer(body)} - {("+", ""), ("-", "")})
    mentions = sorted({(m.group(1) or m.group(2)).lower() for m in MENTION_RE.finditer(body)} - {name})
    deps = dependencies(raw.files, raw.texts)
    deps["skills"] = mentions
    return {
        "id": raw.id, "name": name, "source": raw.source, "repo": raw.repo, "author": raw.owner,
        "path": raw.path, "url": raw.url, "license": lic, "license_class": lic_class,
        "license_note": lic_note, "description": desc or None,
        "version": {"blob_sha": raw.blob_sha, "commit": getattr(raw, "commit", "") or None,
                    "declared": meta.get("version")},
        "repo_pushed_at": raw.repo_meta.get("pushed_at"), "archived": raw.repo_meta.get("archived", False),
        "stars": raw.repo_meta.get("stars", 0),
        "category": _best(CATEGORY_KEYWORDS, toks, "other"),
        "stage": _best(STAGE_KEYWORDS, toks, "produce"),
        "terms": [w for w, _ in toks.most_common(25)],
        "spec": spec, "quality": quality(spec, desc, body, raw.files, maint, lic_class),
        "maintenance": maint, "dependencies": deps,
        "security": {"risk": risk, "findings": findings, "coverage": coverage,
                     "verdict": result, "note": SAFETY_NOTE,
                     "capabilities": capabilities(raw.skill_md, raw.texts, fields)},
        "trust": "untrusted",
        "requires_approval": risk in ("high", "blocked") or not coverage["complete"],
        "directives": [list(d) for d in directives[:40]],
        "warnings": raw.warnings,
    }
