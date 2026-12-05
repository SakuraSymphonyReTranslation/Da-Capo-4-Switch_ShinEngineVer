from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core.bgm_sprite import export_bgm_titles_csv, generate_all_bgm_sprites, load_bgm_titles_csv
from core.config import ProjectConfig
from core.rom_builder import build_snr, stage_and_pack_patch
from core.rom_patch_manager import (
    extract_rom_archive,
    get_rom_info,
    inject_file_into_workspace,
    pack_workspace_to_rom,
)
from core.snr_header import export_scenario_titles_csv


def main() -> int:
    if len(sys.argv) == 1:
        from gui.app import launch_gui
        return launch_gui()

    parser = argparse.ArgumentParser(description="D.C.4 Shin Engine Translation & Patch Builder (CLI & GUI)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp_sc = sub.add_parser("export-scenario", help="Export Section 72 Scenario Mode titles to CSV")
    p_exp_sc.add_argument("--snr", default=None)
    p_exp_sc.add_argument("--out", default=None)

    p_exp_bgm = sub.add_parser("export-bgm", help="Export Music Mode BGM titles to CSV")
    p_exp_bgm.add_argument("--snr", default=None)
    p_exp_bgm.add_argument("--out", default=None)

    p_gen_bgm = sub.add_parser("gen-bgm-png", help="Generate title0/title1_normal/playing PNGs from BGM CSV")
    p_gen_bgm.add_argument("--csv", required=True)
    p_gen_bgm.add_argument("--out-dir", required=True)
    p_gen_bgm.add_argument("--font", default="Yu Gothic UI")
    p_gen_bgm.add_argument("--size", type=int, default=33)
    p_gen_bgm.add_argument("--stroke", type=float, default=5.5)

    p_snr = sub.add_parser("build-snr", help="Rebuild main.snr with Story CSV + Scenario Titles + BGM Metadata")
    p_snr.add_argument("--story-csv", default=None)
    p_snr.add_argument("--scenario-csv", default=None)
    p_snr.add_argument("--bgm-csv", default=None)
    p_snr.add_argument("--out", required=True)

    p_pack = sub.add_parser("pack-patch", help="Build full romfs/patch.rom mod")
    p_pack.add_argument("--txa", nargs="*", default=["eventmode", "bgmmode", "title"])
    p_pack.add_argument("--no-snr", action="store_true")

    p_ext_rom = sub.add_parser("extract-rom", help="Extract an existing patch.rom or data.rom preserving folder structure")
    p_ext_rom.add_argument("--rom", required=True)
    p_ext_rom.add_argument("--out-dir", required=True)

    p_inj_rom = sub.add_parser("inject-rom", help="Insert/overwrite file(s) into an extracted patch.rom workspace")
    p_inj_rom.add_argument("--workspace", required=True)
    p_inj_rom.add_argument("--file", required=True)
    p_inj_rom.add_argument("--rel-target", default=None)

    p_pack_dir = sub.add_parser("pack-dir", help="Validate and repack a patch workspace directory into patch.rom (Rom2V1_0 / dc4)")
    p_pack_dir.add_argument("--workspace", required=True)
    p_pack_dir.add_argument("--out", required=True)

    p_info = sub.add_parser("rom-info", help="Print ROM header and file count info")
    p_info.add_argument("--rom", required=True)

    args = parser.parse_args()
    cfg = ProjectConfig.load()

    if args.cmd == "export-scenario":
        snr_p = Path(args.snr or cfg.base_snr)
        out_p = Path(args.out or (Path(cfg.work_dir) / "scenario_titles.csv"))
        entries = export_scenario_titles_csv(snr_p, out_p)
        print(f"Exported {len(entries)} Scenario Mode titles -> {out_p}")
        return 0

    if args.cmd == "export-bgm":
        snr_p = Path(args.snr or cfg.base_snr)
        out_p = Path(args.out or (Path(cfg.work_dir) / "bgm_titles.csv"))
        entries = export_bgm_titles_csv(snr_p, out_p)
        print(f"Exported {len(entries)} BGM rows -> {out_p}")
        return 0

    if args.cmd == "gen-bgm-png":
        from PyQt6.QtGui import QGuiApplication
        _app = QGuiApplication(sys.argv)
        entries = load_bgm_titles_csv(Path(args.csv))
        outs = generate_all_bgm_sprites(
            entries,
            Path(args.out_dir),
            font_family=args.font,
            font_size_px=args.size,
            stroke_width=args.stroke,
        )
        for p in outs:
            print(f"Generated: {p}")
        return 0

    if args.cmd == "build-snr":
        out_p = build_snr(
            cfg,
            out_snr=Path(args.out),
            story_csv=Path(args.story_csv) if args.story_csv else None,
            scenario_csv=Path(args.scenario_csv) if args.scenario_csv else None,
            bgm_csv=Path(args.bgm_csv) if args.bgm_csv else None,
            log=print,
        )
        print(f"Built SNR: {out_p}")
        return 0

    if args.cmd == "pack-patch":
        out_rom = stage_and_pack_patch(
            cfg,
            include_snr=not args.no_snr,
            txa_dirs_to_pack=args.txa,
            snr_build_kwargs={
                "story_csv": Path(cfg.story_csv),
                "scenario_csv": Path(cfg.work_dir) / "scenario_titles.csv",
                "bgm_csv": Path(cfg.work_dir) / "bgm_titles.csv",
            },
            log=print,
        )
        print(f"Built patch.rom: {out_rom}")
        return 0

    if args.cmd == "extract-rom":
        extract_rom_archive(Path(cfg.shin_tl_exe), Path(args.rom), Path(args.out_dir), log=print)
        return 0

    if args.cmd == "inject-rom":
        dst = inject_file_into_workspace(Path(args.workspace), Path(args.file), args.rel_target)
        print(f"Injected -> {dst}")
        return 0

    if args.cmd == "pack-dir":
        out = pack_workspace_to_rom(Path(cfg.shin_tl_exe), Path(args.workspace), Path(args.out), rom_version="dc4", log=print)
        print(f"Repacked -> {out}")
        return 0

    if args.cmd == "rom-info":
        print(get_rom_info(Path(cfg.shin_tl_exe), Path(args.rom)))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
