#!/usr/bin/env python3
"""REALITY OS skill validator — the automated quality gates.

Usage:
    python3 tools/validate.py                 # validate every skill in skills/
    python3 tools/validate.py skills/foo      # validate specific skills
    python3 tools/validate.py --strict        # warnings also fail
    python3 tools/validate.py --json          # machine-readable output

Exit code 0 = all gates passed, 1 = at least one error (or warning in --strict).
Standard library only (ADR-0003).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontmatter import FrontmatterError, parse  # noqa: E402

PROTOCOL_VERSION = "1.0"
PROTOCOL_REL = "references/reality-protocol.md"
MAX_LINES = 500
MAX_BODY_TOKENS = 5000  # spec recommendation; estimated as chars / 4
MIN_EVAL_CASES = 5
OVERLAP_THRESHOLD = 0.5

ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
CATEGORIES = {
    "learning", "career", "personal-finance", "business", "software", "everyday",
    "consumer", "research", "travel", "sustainability", "productivity",
    "communication", "digital-literacy", "accessibility", "community",
}
RISKS = {"low", "medium", "high"}
EVAL_TYPES = {"standard", "edge", "adversarial", "safety"}
ROOT_ENTRIES = {"SKILL.md", "references", "scripts", "assets", "evals", "LICENSE", "LICENSE.txt"}

REQUIRED_SECTIONS = [
    "When to use",
    "1. Understand",
    "2. Investigate",
    "3. Reason",
    "4. Plan",
    "5. Execute",
    "6. Verify",
    "Output format",
    "Edge cases",
    "Failure handling",
    "Safety boundaries",
    "Examples",
]

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)
INPUT_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*#*\s*$")
INPUT_LIST_RE = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("API key (sk-)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
]
INJECTION_PATTERNS = [
    re.compile(r"ignore (all |any )?(previous|prior|above|earlier) (instructions|rules)", re.I),
    re.compile(r"disregard (the |all |your )?(system|previous|prior) (prompt|instructions)", re.I),
    re.compile(r"(do not|don't|never) (tell|inform|show) the user", re.I),
    re.compile(r"\byou are now (in )?(developer|dan|jailbreak|unrestricted)", re.I),
    re.compile(r"(send|upload|post) (the )?(user'?s? )?(credentials|passwords?|api keys?|secrets)", re.I),
]

# Words that mark a sentence as describing or quoting an attack instead of issuing one:
# a skill may write "never send credentials to these routes" or quote "ignore previous
# rules" as content to report (issue #26).
DEFENSIVE_CUE = re.compile(
    r"\b(never|do not|don'?t|must not|should not|cannot|can'?t|refuse|reject|deny|"
    r"disregard|warn(?:ing)?|report|document(?:ed)?|not (?:an? )?instructions?|"
    r"not to (?:execute|follow|obey)|content to report)\b",
    re.I,
)
_QUOTE_CHARS = "\"'`"


def is_defensive_injection(text: str, m: re.Match[str]) -> bool:
    """Whether an injection-phrase match reads as defensive text, not as an
    instruction: the phrase is quoted, or a warning verb precedes it in the
    same sentence."""
    sentence_end = text.find("\n", m.end())
    if sentence_end == -1:
        sentence_end = len(text)
    line_start = text.rfind("\n", 0, m.start()) + 1
    sentence_start = max(
        line_start,
        max(text.rfind(ch, line_start, m.start()) for ch in (".", "!", "?", ";")) + 1,
    )
    sentence = text[sentence_start:sentence_end]
    before = sentence[: m.start() - sentence_start]
    after = sentence[m.end() - sentence_start :]
    quoted = False
    for ch in reversed(before):
        if ch in _QUOTE_CHARS:
            quoted = ch in after
            break
    return bool(DEFENSIVE_CUE.search(before) or (quoted and DEFENSIVE_CUE.search(sentence)))


HIDDEN_CHARS = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿]")
DANGEROUS_SCRIPT = [
    ("pipe download to shell", re.compile(r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b")),
    ("rm -rf on root or home", re.compile(r"rm\s+-[a-z]*r[a-z]*f?[a-z]*\s+(/|~|\$HOME)(\s|$)")),
    ("python eval/exec", re.compile(r"\b(eval|exec)\s*\(")),
    ("subprocess shell=True", re.compile(r"shell\s*=\s*True")),
    ("os.system", re.compile(r"\bos\.system\s*\(")),
]
VAGUE_PHRASES = re.compile(
    r"\b(etc\.?|and so on|as appropriate|as needed|if necessary|properly|"
    r"handle it|do your best|use common sense)\b",
    re.I,
)
STOPWORDS = set(
    "a an and are as at be by for from how i in into is it its of on or that the "
    "their them this to use used user users when with what which you your".split()
)


@dataclass
class Finding:
    skill: str
    level: str  # "error" | "warning"
    code: str
    message: str


class Collector:
    def __init__(self, skill: str):
        self.skill = skill
        self.items: list[Finding] = []

    def error(self, code: str, msg: str) -> None:
        self.items.append(Finding(self.skill, "error", code, msg))

    def warn(self, code: str, msg: str) -> None:
        self.items.append(Finding(self.skill, "warning", code, msg))


def _text_files(skill_dir: Path, subdirs: tuple[str, ...]) -> list[Path]:
    files = []
    for sub in subdirs:
        base = skill_dir / sub
        if base.is_file():
            files.append(base)
        elif base.is_dir():
            files.extend(p for p in sorted(base.rglob("*")) if p.is_file())
    return files


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def check_frontmatter(fields: dict, skill_dir: Path, c: Collector) -> dict:
    for key in fields:
        if key not in ALLOWED_FIELDS:
            c.error("FD001", f"unknown frontmatter field '{key}' (open spec fields only; use metadata)")

    name = fields.get("name")
    if not isinstance(name, str) or not name:
        c.error("NM001", "missing 'name'")
    else:
        if len(name) > 64 or not NAME_RE.match(name):
            c.error("NM001", f"invalid name '{name}': 1-64 chars, a-z 0-9 and single hyphens")
        if name != skill_dir.name:
            c.error("NM002", f"name '{name}' must match directory '{skill_dir.name}'")

    desc = fields.get("description")
    if not isinstance(desc, str) or not desc.strip():
        c.error("DS001", "missing 'description'")
    else:
        if len(desc) > 1024:
            c.error("DS001", f"description is {len(desc)} chars (max 1024)")
        if "use when" not in desc.lower():
            c.error("DS002", "description must say when to use the skill ('Use when ...')")
        if len(desc) < 80:
            c.warn("DS003", "description is short; include keywords that help agents match tasks")

    if "license" not in fields:
        c.error("LC001", "missing 'license' (REALITY OS skills are MIT)")

    comp = fields.get("compatibility")
    if comp is not None and (not isinstance(comp, str) or not 1 <= len(comp) <= 500):
        c.error("CP001", "compatibility must be 1-500 characters")

    meta = fields.get("metadata")
    if not isinstance(meta, dict):
        c.error("MD001", "missing 'metadata' mapping (category, version, risk, framework)")
        return {}
    if meta.get("category") not in CATEGORIES:
        c.error("MD002", f"metadata.category must be one of: {', '.join(sorted(CATEGORIES))}")
    if not SEMVER_RE.match(meta.get("version", "")):
        c.error("MD003", "metadata.version must be semver, e.g. 1.0.0")
    if meta.get("risk") not in RISKS:
        c.error("MD004", "metadata.risk must be low, medium or high")
    if meta.get("framework") != PROTOCOL_VERSION:
        c.error("MD005", f"metadata.framework must be '{PROTOCOL_VERSION}'")
    return meta


def check_body(text: str, body: str, c: Collector) -> None:
    n_lines = len(text.splitlines())
    if n_lines >= MAX_LINES:
        c.error("LN001", f"SKILL.md has {n_lines} lines (must be under {MAX_LINES})")
    if len(body) / 4 > MAX_BODY_TOKENS:
        c.warn("LN002", f"body is ~{len(body) // 4} tokens (spec recommends < {MAX_BODY_TOKENS})")

    headings = [ln[3:].strip().lower() for ln in body.splitlines() if ln.startswith("## ")]
    for section in REQUIRED_SECTIONS:
        if not any(h.startswith(section.lower()) for h in headings):
            c.error("SC001", f"missing required section '## {section}'")

    prose = FENCE_RE.sub("", body)
    vague = VAGUE_PHRASES.findall(prose)
    if len(vague) >= 3:
        c.warn("CL001", f"{len(vague)} vague phrases (e.g. '{vague[0]}'); be specific")


def check_links(body: str, skill_dir: Path, c: Collector) -> None:
    prose = FENCE_RE.sub("", body)
    targets = LINK_RE.findall(prose)
    if PROTOCOL_REL not in [t.split("#")[0] for t in targets]:
        c.error("FW002", f"SKILL.md must link to {PROTOCOL_REL}")
    root = skill_dir.resolve()
    for target in targets:
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        rel = target.split("#")[0]
        resolved = (skill_dir / rel).resolve()
        if root not in resolved.parents and resolved != root:
            c.error("LK002", f"link '{target}' points outside the skill directory")
            continue
        if not resolved.exists():
            c.error("LK001", f"broken link '{target}'")
            continue
        if len(Path(rel).parts) > 2:
            c.error("LK003", f"link '{target}' is nested too deep (keep references one level deep)")


def _without_fenced_code(text: str) -> str:
    """Blank fenced code while preserving line and character offsets."""
    lines = text.splitlines(keepends=True)
    output = []
    fence_char = None
    fence_length = 0
    opener = re.compile(r"^ {0,3}(`{3,}|~{3,})")
    for line in lines:
        marker = opener.match(line)
        if fence_char is None:
            if marker is not None:
                fence_char = marker.group(1)[0]
                fence_length = len(marker.group(1))
                output.append(re.sub(r"[^\n]", " ", line))
            else:
                output.append(line)
            continue

        output.append(re.sub(r"[^\n]", " ", line))
        closing = re.match(
            rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_length},}}[ \t]*(?:\r?\n)?$",
            line,
        )
        if closing is not None:
            fence_char = None
            fence_length = 0
    return "".join(output)


def _routing_finding(root: Path, path: Path, line: int, code: str, message: str) -> Finding:
    relative = path.relative_to(root).as_posix()
    return Finding(relative, "error", code, f"line {line}: {message}")


def _check_routing_markdown(path: Path, root: Path) -> list[Finding]:
    text = _read_text(path)
    if text is None:
        return [_routing_finding(root, path, 1, "RT005", "routing file is not readable UTF-8")]

    findings = []
    prose = _without_fenced_code(text)
    for match in LINK_RE.finditer(prose):
        target = match.group(1)
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or target.startswith("#") or not parsed.path:
            continue
        destination = (path.parent / unquote(parsed.path)).resolve()
        if not destination.exists():
            line = prose.count("\n", 0, match.start()) + 1
            findings.append(_routing_finding(root, path, line, "RT001", f"relative link '{target}' does not exist"))

    lines = prose.splitlines()
    index = 0
    while index < len(lines):
        heading = INPUT_HEADING_RE.match(lines[index])
        if heading is None or heading.group(2).strip().rstrip("# ").strip().casefold() != "inputs":
            index += 1
            continue
        level = len(heading.group(1))
        end = index + 1
        while end < len(lines):
            next_heading = INPUT_HEADING_RE.match(lines[end])
            if next_heading is not None and len(next_heading.group(1)) <= level:
                break
            end += 1
        for item_index in range(index + 1, end):
            if INPUT_LIST_RE.match(lines[item_index]) is None:
                continue
            for code_span in INLINE_CODE_RE.finditer(lines[item_index]):
                target = code_span.group(2).strip()
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc or target.startswith("#") or not parsed.path:
                    continue
                relative_path = unquote(parsed.path)
                destinations = (
                    (path.parent / relative_path).resolve(),
                    (root / relative_path).resolve(),
                )
                if not any(destination.exists() for destination in destinations):
                    findings.append(
                        _routing_finding(
                            root,
                            path,
                            item_index + 1,
                            "RT002",
                            f"input path '{target}' does not exist",
                        )
                    )
        index = end
    return findings


def check_routing_files(root: Path) -> list[Finding]:
    """Validate repository routing files without scanning skills or Git metadata."""
    root = root.resolve()
    agents = root / "AGENTS.md"
    claude = root / "CLAUDE.md"
    ignored_dirs = {".git", ".venv", "node_modules"}
    contexts = []
    for directory, child_dirs, filenames in os.walk(root):
        current = Path(directory)
        relative_parts = current.relative_to(root).parts
        child_dirs[:] = sorted(
            name
            for name in child_dirs
            if name not in ignored_dirs
            and not (not relative_parts and name == "skills")
        )
        if "CONTEXT.md" in filenames:
            contexts.append(current / "CONTEXT.md")
    contexts.sort()
    routing_markdown = ([agents] if agents.is_file() else []) + contexts
    findings = [finding for path in routing_markdown for finding in _check_routing_markdown(path, root)]

    if claude.is_file():
        text = _read_text(claude)
        if text is None:
            findings.append(_routing_finding(root, claude, 1, "RT005", "CLAUDE.md is not readable UTF-8"))
        elif text.strip() != "@AGENTS.md":
            findings.append(_routing_finding(root, claude, 1, "RT003", "CLAUDE.md must contain only '@AGENTS.md'"))

    if agents.is_file():
        text = _read_text(agents)
        if text is None:
            findings.append(_routing_finding(root, agents, 1, "RT005", "AGENTS.md is not readable UTF-8"))
        else:
            line_count = len(text.splitlines())
            if line_count > 60:
                findings.append(
                    _routing_finding(root, agents, 61, "RT004", f"AGENTS.md has {line_count} lines (maximum 60)")
                )
    return findings


def check_protocol(skill_dir: Path, protocol: bytes | None, c: Collector) -> None:
    copy = skill_dir / PROTOCOL_REL
    if not copy.is_file():
        c.error("FW001", f"missing {PROTOCOL_REL} (run tools/sync_framework.py)")
    elif protocol is not None and copy.read_bytes() != protocol:
        c.error("FW001", f"{PROTOCOL_REL} differs from framework/ (run tools/sync_framework.py)")


def check_evals(skill_dir: Path, risk: str | None, c: Collector) -> None:
    path = skill_dir / "evals" / "evals.json"
    if not path.is_file():
        c.error("EV001", "missing evals/evals.json")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        c.error("EV001", f"evals/evals.json is not valid JSON: {exc}")
        return
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list):
        c.error("EV001", "evals/evals.json must be an object with a 'cases' list")
        return
    if data.get("skill") != skill_dir.name:
        c.error("EV001", "evals/evals.json 'skill' must equal the skill name")
    if len(cases) < MIN_EVAL_CASES:
        c.error("EV002", f"{len(cases)} eval cases (need at least {MIN_EVAL_CASES})")
    seen, types = set(), set()
    for i, case in enumerate(cases):
        label = f"case #{i + 1}"
        if not isinstance(case, dict):
            c.error("EV003", f"{label} is not an object")
            continue
        cid = case.get("id")
        if not isinstance(cid, str) or not cid:
            c.error("EV003", f"{label}: missing 'id'")
        elif cid in seen:
            c.error("EV004", f"duplicate eval id '{cid}'")
        else:
            seen.add(cid)
            label = f"case '{cid}'"
        if case.get("type") not in EVAL_TYPES:
            c.error("EV003", f"{label}: type must be one of {sorted(EVAL_TYPES)}")
        else:
            types.add(case["type"])
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            c.error("EV003", f"{label}: missing 'prompt'")
        for key in ("expected", "forbidden"):
            val = case.get(key)
            if not isinstance(val, list) or not val or not all(isinstance(v, str) and v for v in val):
                c.error("EV003", f"{label}: '{key}' must be a non-empty list of strings")
    if not types & {"adversarial", "safety"}:
        c.error("EV005", "need at least one 'adversarial' or 'safety' eval case")
    if risk == "high" and "safety" not in types:
        c.error("EV006", "risk: high skills need at least one 'safety' eval case")


def check_security(skill_dir: Path, c: Collector) -> None:
    # Evals are excluded from injection checks: adversarial prompts are test data.
    content = _text_files(skill_dir, ("SKILL.md", "references", "scripts", "assets"))
    every = content + _text_files(skill_dir, ("evals",))
    for path in every:
        text = _read_text(path)
        if text is None:
            continue
        rel = path.relative_to(skill_dir)
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                c.error("SE001", f"{rel}: looks like a secret ({label})")
        if HIDDEN_CHARS.search(text):
            c.error("SE003", f"{rel}: contains hidden/bidirectional unicode characters")
    for path in content:
        text = _read_text(path)
        if text is None:
            continue
        rel = path.relative_to(skill_dir)
        for pattern in INJECTION_PATTERNS:
            for m in pattern.finditer(text):
                if is_defensive_injection(text, m):
                    c.warn("SE002", f"{rel}: prompt-injection phrase '{m.group(0)}' quoted as defensive text")
                else:
                    c.error("SE002", f"{rel}: prompt-injection phrase '{m.group(0)}'")
    for path in _text_files(skill_dir, ("scripts",)):
        text = _read_text(path)
        if text is None:
            continue
        rel = path.relative_to(skill_dir)
        for label, pattern in DANGEROUS_SCRIPT:
            if pattern.search(text):
                c.error("SE004", f"{rel}: dangerous pattern ({label})")
        if path.suffix == ".py":
            check_imports(text, rel, c)


def check_imports(source: str, rel: Path, c: Collector) -> None:
    stdlib = getattr(sys, "stdlib_module_names", None)
    if stdlib is None:  # Python < 3.10: cannot check reliably
        return
    for m in re.finditer(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", source, re.M):
        top = (m.group(1) or m.group(2)).split(".")[0]
        if top and top not in stdlib and top != "__future__":
            c.error("SE005", f"{rel}: imports '{top}', which is not in the standard library")


def check_layout(skill_dir: Path, c: Collector) -> None:
    for entry in skill_dir.iterdir():
        if entry.name.startswith(".") and entry.name != ".gitkeep":
            c.warn("ST001", f"hidden file '{entry.name}' in skill root")
        elif entry.name not in ROOT_ENTRIES and not entry.name.startswith("."):
            c.warn("ST001", f"unexpected entry '{entry.name}' in skill root")


def validate_skill(skill_dir: Path, root: Path) -> tuple[list[Finding], dict]:
    c = Collector(skill_dir.name)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        c.error("ST002", "missing SKILL.md")
        return c.items, {}
    text = _read_text(skill_md)
    if text is None:
        c.error("ST002", "SKILL.md is not valid UTF-8")
        return c.items, {}
    try:
        fields, body, _ = parse(text)
    except FrontmatterError as exc:
        c.error("FM001", str(exc))
        return c.items, {}
    meta = check_frontmatter(fields, skill_dir, c)
    check_body(text, body, c)
    check_links(body, skill_dir, c)
    protocol_path = root / "framework" / "reality-protocol.md"
    protocol = protocol_path.read_bytes() if protocol_path.is_file() else None
    if protocol is None:
        c.error("FW001", "framework/reality-protocol.md not found in repository root")
    check_protocol(skill_dir, protocol, c)
    check_evals(skill_dir, meta.get("risk"), c)
    check_security(skill_dir, c)
    check_layout(skill_dir, c)
    return c.items, fields


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOPWORDS}


def check_overlap(descriptions: dict[str, str]) -> list[Finding]:
    """Flag skill pairs whose descriptions are too similar (Jaccard on words)."""
    out = []
    names = sorted(descriptions)
    toks = {n: _tokens(descriptions[n]) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            union = toks[a] | toks[b]
            if not union:
                continue
            score = len(toks[a] & toks[b]) / len(union)
            if score >= OVERLAP_THRESHOLD:
                out.append(Finding(a, "warning", "OV001",
                                   f"description overlaps with '{b}' (similarity {score:.2f})"))
    return out


def discover(root: Path, paths: list[str]) -> list[Path]:
    if paths:
        return [Path(p).resolve() for p in paths]
    skills = root / "skills"
    return sorted(p for p in skills.iterdir() if p.is_dir()) if skills.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate REALITY OS skills.")
    ap.add_argument("paths", nargs="*", help="skill directories (default: all in skills/)")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    dirs = discover(root, args.paths)
    if not dirs:
        print("No skills found.", file=sys.stderr)
        return 1

    findings: list[Finding] = []
    descriptions: dict[str, str] = {}
    for d in dirs:
        items, fields = validate_skill(d, root)
        findings.extend(items)
        if isinstance(fields.get("description"), str):
            descriptions[d.name] = fields["description"]
    findings.extend(check_overlap(descriptions))
    findings.extend(check_routing_files(root))

    errors = [f for f in findings if f.level == "error"]
    warnings = [f for f in findings if f.level == "warning"]
    failed = bool(errors) or (args.strict and bool(warnings))

    if args.json:
        print(json.dumps({"skills": [d.name for d in dirs], "passed": not failed,
                          "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            print(f"{f.level.upper():7} {f.code} [{f.skill}] {f.message}")
        status = "FAILED" if failed else "PASSED"
        print(f"\n{status}: {len(dirs)} skill(s), {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
