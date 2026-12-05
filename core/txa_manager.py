from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List


def list_txa_files(data_extracted_dir: Path) -> List[Path]:
    if not data_extracted_dir.exists():
        return []
    return sorted(data_extracted_dir.glob("*.txa"))


def get_txa_out_dir(data_extracted_dir: Path, txa_name: str) -> Path:
    stem = Path(txa_name).stem
    return data_extracted_dir / f"{stem}_txa_out"


def extract_txa(shindatautil_exe: Path, txa_path: Path, out_dir: Path) -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(shindatautil_exe), "txa-extract", str(txa_path), str(out_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"txa-extract failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def encode_txa(shindatautil_exe: Path, src_dir: Path, out_txa: Path) -> str:
    out_txa.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(shindatautil_exe), "txa-encode", str(src_dir), str(out_txa)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"txa-encode failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def list_txa_sprites(txa_out_dir: Path) -> List[Path]:
    if not txa_out_dir.exists():
        return []
    return sorted(txa_out_dir.glob("*.png"))
