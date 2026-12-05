from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable, Optional


TOOL_DIR = Path(__file__).resolve().parent.parent


def _first_existing(candidates: Iterable[Path]) -> Optional[Path]:
    for c in candidates:
        if c and c.exists():
            return c
    return None


def auto_detect_paths(base_root: Optional[Path] = None) -> dict:
    """
    Auto-detect portable paths on any Windows/Linux PC without hardcoding user directories.
    Checks: TOOL_DIR, TOOL_DIR/tools, TOOL_DIR.parent, %APPDATA%/eden/dump/0100D8500EE14000/romfs, and PATH.
    """
    roots = []
    if base_root:
        roots.append(base_root)
    roots.extend([TOOL_DIR, TOOL_DIR.parent])

    appdata = os.environ.get("APPDATA", "")
    if appdata:
        for emu in ("eden", "yuzu", "suyu", "sudachi"):
            roots.append(Path(appdata) / emu / "dump" / "0100D8500EE14000" / "romfs")

    # Pick best workspace_root that contains data_extracted or data.rom
    ws_root = _first_existing(
        [r for r in roots if (r / "data_extracted").exists() or (r / "data.rom").exists()]
    ) or (base_root or (TOOL_DIR.parent if (TOOL_DIR.parent / "data_extracted").exists() else TOOL_DIR))

    search_roots = [TOOL_DIR, TOOL_DIR / "tools", TOOL_DIR / "bin", ws_root, TOOL_DIR.parent]

    def find_exe(rel_paths: Iterable[str], cmd_name: str) -> str:
        cands = [r / rp for r in search_roots for rp in rel_paths]
        found = _first_existing(cands)
        if found:
            return str(found)
        which = shutil.which(cmd_name)
        return which or str(cands[0])

    data_ext = _first_existing([r / "data_extracted" for r in search_roots]) or (ws_root / "data_extracted")
    exefs_dir = _first_existing(
        [
            ws_root / "exefs" / "dc4 exefs",
            ws_root / "exefs",
            TOOL_DIR / "exefs",
            ws_root.parent / "exefs",
        ]
    ) or (ws_root / "exefs")

    shin_tl = find_exe(
        [
            "shin-tl.exe",
            "tools/shin-tl.exe",
            "shin-translation-tools/target/release/shin-tl.exe",
        ],
        "shin-tl",
    )
    sdu = find_exe(
        [
            "ShinDataUtil.exe",
            "tools/ShinDataUtil.exe",
            "ShinDataUtil-master/ShinDataUtil-master/bin/Release/net8.0/ShinDataUtil.exe",
            "ShinDataUtil-master/bin/Release/net8.0/ShinDataUtil.exe",
        ],
        "ShinDataUtil",
    )
    nx2elf = find_exe(
        [
            "nx2elf.exe",
            "tools/nx2elf.exe",
            "exefs/dc4 exefs/nx2elf.exe",
            "exefs/nx2elf.exe",
        ],
        "nx2elf",
    )
    elf2nso = find_exe(
        [
            "elf2nso.exe",
            "tools/elf2nso.exe",
            "exefs/dc4 exefs/elf2nso.exe",
            "exefs/elf2nso.exe",
        ],
        "elf2nso",
    )

    return {
        "workspace_root": str(ws_root),
        "data_extracted_dir": str(data_ext),
        "base_snr": str(data_ext / "main.snr"),
        "story_csv": str(data_ext / "main.csv"),
        "shin_tl_exe": shin_tl,
        "shindatautil_exe": sdu,
        "exefs_dir": str(exefs_dir),
        "nx2elf_exe": nx2elf,
        "elf2nso_exe": elf2nso,
        "work_dir": str(TOOL_DIR / "work"),
        "output_mod_dir": str(TOOL_DIR / "output_mod"),
    }


@dataclass
class ProjectConfig:
    workspace_root: str = ""
    shin_tl_exe: str = ""
    shindatautil_exe: str = ""
    nx2elf_exe: str = ""
    elf2nso_exe: str = ""
    base_snr: str = ""
    story_csv: str = ""
    data_extracted_dir: str = ""
    exefs_dir: str = ""
    work_dir: str = str(TOOL_DIR / "work")
    output_mod_dir: str = str(TOOL_DIR / "output_mod")
    language: str = "id"

    def __post_init__(self) -> None:
        if not self.workspace_root:
            detected = auto_detect_paths()
            for k, v in detected.items():
                if not getattr(self, k):
                    setattr(self, k, v)

    @classmethod
    def config_path(cls) -> Path:
        return TOOL_DIR / "project_config.json"

    @classmethod
    def load(cls) -> "ProjectConfig":
        p = cls.config_path()
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                valid_keys = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
                filtered = {k: v for k, v in data.items() if k in valid_keys}
                return cls(**filtered)
            except Exception:
                pass
        return cls()

    def save(self) -> None:
        self.config_path().write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
