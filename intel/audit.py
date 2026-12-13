"""Read-only audit of installed skills (issue #19).

    python3 -m intel audit [--json] [--project-dir PATH]

Lists every skill in the known agent folders with its verdict, its origin
(installed by REALITY OS or by something else) and its drift since install.

Rules:
- never writes anything: no files, no folders, no state;
- never follows symlinks: a symlinked skill is reported with its target, not inspected.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from . import install as installer
from .install import STAGING_PREFIX
from .manage import ASIDE_PREFIX, _lstat

AGENTS = ("claude-code", "agents")
SCOPES = ("user", "project")


def skill_folders(home: Path, project_dir: Path | None) -> list[Path]:
    """The skills folders to look in, each listed once."""
    folders = []
    for agent in AGENTS:
        for scope in SCOPES:
            anchor, parts = installer.skills_dir(scope, home, project_dir, agent)
            folder = Path(os.path.abspath(anchor.joinpath(*parts)))
            if folder not in folders:
                folders.append(folder)
    return folders


def _item(path: Path, kind: str, **extra) -> dict:
    return {"name": path.name, "path": str(path), "kind": kind, **extra}


def scan_folder(folder: Path) -> list[dict]:
    """What one skills folder holds, looked at with lstat only: nothing is followed or opened."""
    st = _lstat(folder)
    if st is None:
        return []
    if stat.S_ISLNK(st.st_mode):
        return [_item(folder, "symlink", target=os.readlink(folder))]
    if not stat.S_ISDIR(st.st_mode):
        return [_item(folder, "not a folder")]
    items = []
    for name in sorted(os.listdir(folder)):
        path = folder / name
        st = os.lstat(path)
        if name.startswith((STAGING_PREFIX, ASIDE_PREFIX)):
            items.append(_item(path, "leftover"))
        elif stat.S_ISLNK(st.st_mode):
            items.append(_item(path, "symlink", target=os.readlink(path)))
        elif stat.S_ISDIR(st.st_mode):
            items.append(_item(path, "skill"))  # TODO: verdict, origin, drift; `synced`
    return items


def audit(home=None, project_dir=None, state=None, now=None) -> list[dict]:
    """Everything in the known skills folders. Reads only."""
    home = Path(home) if home else Path.home()
    results = []
    for folder in skill_folders(home, project_dir):
        results += scan_folder(folder)
    return results