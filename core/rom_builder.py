from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional

from core.config import ProjectConfig
from core.snr_header import (
    build_patched_snr_header,
    load_scenario_titles_csv,
)
from core.bgm_sprite import load_bgm_titles_csv, generate_all_bgm_sprites
from core.txa_manager import encode_txa


LogFn = Callable[[str], None]


def run_shin_tl_snr_read(
    shin_tl_exe: Path,
    snr_path: Path,
    out_csv: Path,
    message_style: str = "keep",
    log: Optional[LogFn] = None,
) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(shin_tl_exe),
        "snr",
        "read",
        "--message-style",
        message_style,
        "dc4",
        str(snr_path),
        str(out_csv),
    ]
    if log:
        log(f"> {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.stdout and log:
        log(proc.stdout.strip())
    if proc.stderr and log:
        log(proc.stderr.strip())
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl snr read failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    # Ensure UTF-8 BOM so Microsoft Excel opens Japanese/Indonesian CSV without mojibake
    if out_csv.exists():
        raw = out_csv.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            out_csv.write_bytes(b"\xef\xbb\xbf" + raw)


def build_snr(
    cfg: ProjectConfig,
    out_snr: Path,
    story_csv: Optional[Path] = None,
    scenario_csv: Optional[Path] = None,
    bgm_csv: Optional[Path] = None,
    message_style: str = "keep",
    replacement_mode: str = "translated-only",
    no_lint: bool = True,
    log: Optional[LogFn] = None,
) -> Path:
    shin_tl = Path(cfg.shin_tl_exe)
    base_snr = Path(cfg.base_snr)
    work_dir = Path(cfg.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_snr.parent.mkdir(parents=True, exist_ok=True)

    sc_map: Optional[Dict[int, str]] = None
    if scenario_csv and scenario_csv.exists():
        sc_entries = load_scenario_titles_csv(scenario_csv)
        sc_map = {e.index: e.translated for e in sc_entries if e.translated.strip()}

    bgm_map: Optional[Dict[int, str]] = None
    if bgm_csv and bgm_csv.exists():
        bgm_entries = load_bgm_titles_csv(bgm_csv)
        # row_global 1..42 maps to sec48 index 0..41
        bgm_map = {
            e.row_global - 1: e.translated
            for e in bgm_entries
            if e.row_global >= 1 and e.translated.strip()
        }

    header_path: Optional[Path] = None
    if sc_map is not None or bgm_map is not None:
        hdr_bytes, old_off, new_off = build_patched_snr_header(
            base_snr,
            scenario_translations=sc_map,
            bgm_translations=bgm_map,
        )
        header_path = work_dir / "patched_snr_header.bin"
        header_path.write_bytes(hdr_bytes)
        if log:
            log(f"Built custom SNR header: old commands_offset=0x{old_off:x} -> new=0x{new_off:x}")

    if story_csv is None or not story_csv.exists():
        base_csv = work_dir / "_base_story.csv"
        if not base_csv.exists():
            if log:
                log("Generating base story CSV cache for header-only rewrite...")
            run_shin_tl_snr_read(shin_tl, base_snr, base_csv, message_style=message_style, log=log)
        csv_to_use = base_csv
        replacement_mode = "translated-only"
    else:
        csv_to_use = story_csv

    cmd = [
        str(shin_tl),
        "snr",
        "rewrite",
        "--message-style",
        message_style,
        "--replacement-mode",
        replacement_mode,
    ]
    if no_lint:
        cmd.append("--no-lint")
    if header_path is not None:
        cmd.extend(["--header-file", str(header_path)])
    cmd.extend(["dc4", str(base_snr), str(csv_to_use), str(out_snr)])

    if log:
        log(f"> {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.stdout and log:
        log(proc.stdout.strip())
    if proc.stderr and log:
        log(proc.stderr.strip())
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl snr rewrite failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    return out_snr


def build_patch_rom(
    cfg: ProjectConfig,
    staging_dir: Path,
    out_patch_rom: Path,
    log: Optional[LogFn] = None,
) -> Path:
    shin_tl = Path(cfg.shin_tl_exe)
    out_patch_rom.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(shin_tl),
        "rom",
        "create",
        "--rom-version",
        "dc4",
        str(staging_dir),
        str(out_patch_rom),
    ]
    if log:
        log(f"> {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.stdout and log:
        log(proc.stdout.strip())
    if proc.stderr and log:
        log(proc.stderr.strip())
    if proc.returncode != 0:
        raise RuntimeError(f"shin-tl rom create failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    return out_patch_rom


def stage_and_pack_patch(
    cfg: ProjectConfig,
    include_snr: bool,
    txa_dirs_to_pack: List[str],
    extra_files: Optional[List[Path]] = None,
    snr_build_kwargs: Optional[dict] = None,
    log: Optional[LogFn] = None,
) -> Path:
    work_dir = Path(cfg.work_dir)
    staging = work_dir / "patch_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)

    if include_snr:
        out_snr = staging / "main.snr"
        kwargs = snr_build_kwargs or {}
        build_snr(cfg, out_snr=out_snr, log=log, **kwargs)

    sdu = Path(cfg.shindatautil_exe)
    de_dir = Path(cfg.data_extracted_dir)
    for stem in txa_dirs_to_pack:
        src_dir = de_dir / f"{stem}_txa_out"
        if not src_dir.exists():
            raise FileNotFoundError(f"TXA folder not found: {src_dir}")
        out_txa = staging / f"{stem}.txa"
        if log:
            log(f"Packing {stem}.txa from {src_dir} ...")
        msg = encode_txa(sdu, src_dir, out_txa)
        if msg and log:
            log(msg)

    if extra_files:
        for fp in extra_files:
            if fp.exists():
                shutil.copy2(fp, staging / fp.name)
                if log:
                    log(f"Included extra file: {fp.name}")

    out_rom = Path(cfg.output_mod_dir) / "romfs" / "patch.rom"
    build_patch_rom(cfg, staging, out_rom, log=log)
    if log:
        log(f"DONE! patch.rom created at: {out_rom}")
    return out_rom
