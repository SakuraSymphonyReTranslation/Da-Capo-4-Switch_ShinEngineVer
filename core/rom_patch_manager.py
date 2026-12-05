from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple


LogFn = Callable[[str], None]

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mK]")
JUNK_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}
JUNK_EXTS = {".tmp", ".bak", ".orig", ".csv", ".txt", ".py", ".bat"}


def _clean_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


def _no_color_env() -> dict:
    env = os.environ.copy()
    env["NO_COLOR"] = "1"
    return env


@dataclass
class RomFileItem:
    rel_path: str
    size_bytes: int
    warning: str = ""


def extract_rom_archive(
    shin_tl_exe: Path,
    rom_path: Path,
    out_dir: Path,
    clean_first: bool = True,
    log: Optional[LogFn] = None,
) -> Path:
    if not str(rom_path).strip() or not rom_path.exists() or not rom_path.is_file():
        raise FileNotFoundError(f"Valid .rom file not found: {rom_path}")
    if clean_first and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(shin_tl_exe), "rom", "extract", str(rom_path), str(out_dir)]
    if log:
        log(f"> {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_no_color_env())
    out = _clean_ansi(proc.stdout).strip()
    err = _clean_ansi(proc.stderr).strip()
    if out and log:
        log(out)
    if err and log:
        log(err)
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl rom extract failed ({proc.returncode}): {err or out}")
    return out_dir


def get_rom_info(shin_tl_exe: Path, rom_path: Path) -> str:
    if not str(rom_path).strip() or not rom_path.exists() or not rom_path.is_file():
        raise FileNotFoundError(f"Valid .rom file not found: {rom_path}")
    cmd = [str(shin_tl_exe), "rom", "info", str(rom_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_no_color_env())
    out = _clean_ansi((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else ""))
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl rom info failed ({proc.returncode}): {out}")
    return out.strip()


def list_workspace_files(workspace_dir: Path) -> List[RomFileItem]:
    if not workspace_dir.exists():
        return []
    items: List[RomFileItem] = []
    for p in sorted(workspace_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(workspace_dir).as_posix()
        warn = ""
        name_low = p.name.lower()
        if name_low in JUNK_NAMES or p.suffix.lower() in JUNK_EXTS:
            warn = "Non-game / temporary file"
        elif any(part.endswith("_extracted") or part.endswith("_txa_out") for part in p.parts):
            warn = "Looks like an unpacked folder; move files to root or pack .txa first"
        items.append(RomFileItem(rel_path=rel, size_bytes=p.stat().st_size, warning=warn))
    return items


def validate_workspace_structure(workspace_dir: Path) -> Tuple[List[str], List[str]]:
    """
    Validates patch.rom workspace folder before packing.
    Returns (errors, warnings).
    """
    errors: List[str] = []
    warnings: List[str] = []
    if not workspace_dir.exists():
        errors.append(f"Workspace folder does not exist: {workspace_dir}")
        return errors, warnings

    items = list_workspace_files(workspace_dir)
    if not items:
        errors.append("Workspace folder is empty — nothing to pack into patch.rom.")
        return errors, warnings

    # Detect accidental double-wrapped root folder (e.g. patch_workspace/patch_extracted/main.snr)
    top_dirs = [d for d in workspace_dir.iterdir() if d.is_dir()]
    top_files = [f for f in workspace_dir.iterdir() if f.is_file()]
    if not top_files and len(top_dirs) == 1 and top_dirs[0].name not in {"movie", "picture", "bgm", "se", "voice", "bustup", "mask", "face"}:
        errors.append(
            f"Root folder looks double-nested ('{top_dirs[0].name}/'). "
            "Move main.snr / *.txa / movie/ directly to the root of the workspace!"
        )

    for it in items:
        if it.warning:
            warnings.append(f"{it.rel_path}: {it.warning}")

    return errors, warnings


def find_matching_rel_path(workspace_dir: Path, filename: str) -> str:
    """If filename already exists somewhere inside workspace_dir, return its relative path; else filename."""
    if workspace_dir.exists():
        for p in workspace_dir.rglob(filename):
            if p.is_file():
                return p.relative_to(workspace_dir).as_posix()
    return filename


def inject_file_into_workspace(
    workspace_dir: Path,
    src_file: Path,
    rel_target: Optional[str] = None,
) -> Path:
    if not src_file.exists() or not src_file.is_file():
        raise FileNotFoundError(f"Source file not found: {src_file}")
    workspace_dir.mkdir(parents=True, exist_ok=True)
    rel = (rel_target or "").strip().replace("\\", "/").lstrip("/")
    if not rel:
        rel = find_matching_rel_path(workspace_dir, src_file.name)
    dst = workspace_dir / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_file, dst)
    return dst


def clean_junk_files(workspace_dir: Path) -> List[str]:
    removed: List[str] = []
    if not workspace_dir.exists():
        return removed
    for p in list(workspace_dir.rglob("*")):
        if p.is_file() and (p.name.lower() in JUNK_NAMES or p.suffix.lower() in JUNK_EXTS):
            rel = p.relative_to(workspace_dir).as_posix()
            p.unlink()
            removed.append(rel)
    return removed


def pack_workspace_to_rom(
    shin_tl_exe: Path,
    workspace_dir: Path,
    out_rom: Path,
    rom_version: str = "dc4",
    log: Optional[LogFn] = None,
) -> Path:
    errors, warnings = validate_workspace_structure(workspace_dir)
    if warnings and log:
        for w in warnings:
            log(f"[WARN] {w}")
    if errors:
        raise ValueError("\n".join(errors))

    out_rom.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(shin_tl_exe),
        "rom",
        "create",
        "--rom-version",
        rom_version,
        str(workspace_dir),
        str(out_rom),
    ]
    if log:
        log(f"> {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_no_color_env())
    out = _clean_ansi(proc.stdout).strip()
    err = _clean_ansi(proc.stderr).strip()
    if out and log:
        log(out)
    if err and log:
        log(err)
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl rom create failed ({proc.returncode}): {err or out}")
    info = get_rom_info(shin_tl_exe, out_rom)
    if log:
        log("=== Verified ROM Info ===")
        log(info)
    return out_rom
