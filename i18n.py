from __future__ import annotations

from typing import Dict

STRINGS: Dict[str, Dict[str, str]] = {
    "id": {
        "app_title": "D.C.4 Shin Engine - Alat Terjemahan & Patch Builder",
        "lang_label": "Bahasa UI:",
        "tab_paths": "Pengaturan Path",
        "tab_scenario": "Judul Scenario Mode",
        "tab_bgm": "Judul Music / BGM",
        "tab_story": "Script Cerita (SNR/CSV)",
        "tab_txa": "Tekstur UI (.txa)",
        "tab_exefs": "ExeFS (main ELF/NSO)",
        "tab_rom_mgr": "Kelola patch.rom (Extract/Sisip)",
        "tab_builder": "Build Patch (ROM & Mod)",

        "btn_browse": "Pilih...",
        "btn_auto_detect": "Deteksi Otomatis Path",
        "btn_extract_datarom": "Ekstrak data.rom...",
        "btn_save_cfg": "Simpan Konfigurasi",
        "btn_load_snr": "Muat dari main.snr",
        "btn_export_csv": "Ekspor CSV",
        "btn_import_csv": "Impor CSV",
        "btn_save_csv": "Simpan Perubahan CSV",
        "btn_build_snr": "Build main.snr Sekarang",
        "btn_gen_bgm_png": "Generate Sprite PNG BGM",
        "btn_pack_bgmmode": "Generate PNG & Repack bgmmode.txa",
        "btn_snr_read": "Ekspor main.snr -> CSV (shin-tl)",
        "btn_txa_extract": "Ekstrak .txa ke Folder",
        "btn_txa_encode": "Repack Folder -> .txa",
        "btn_open_folder": "Buka Folder",
        "btn_exefs_extract": "Ekstrak main NSO -> ELF",
        "btn_exefs_scan": "Scan String UI ELF",
        "btn_exefs_build": "Patch ELF & Build exefs/main",
        "btn_build_all": "Build patch.rom + Mod Output",
        "btn_refresh": "Refresh",
        "btn_rom_extract": "Ekstrak patch.rom -> Workspace",
        "btn_rom_info": "Cek Info ROM",
        "btn_rom_inject": "Sisipkan / Timpa File...",
        "btn_rom_inject_work": "Sisipkan Hasil Build (work/)",
        "btn_rom_clean": "Bersihkan File Sampah",
        "btn_rom_delete": "Hapus Terpilih",
        "btn_rom_repack": "Repack Workspace -> patch.rom",

        "lbl_search": "Cari:",
        "lbl_font": "Font:",
        "lbl_size": "Ukuran (px):",
        "lbl_stroke": "Tebal Outline:",
        "lbl_preview_mode": "Mode Preview:",
        "lbl_normal": "Normal (Biru)",
        "lbl_playing": "Playing (Oranye)",
        "lbl_status_ready": "Siap.",
        "lbl_scenario_info": (
            "Judul Scenario Mode tersimpan di Header main.snr Section 72 (468 entri, encoding Shift-JIS). "
            "Tool ini akan memperbarui Section 72 sekaligus menghitung ulang seluruh jump offset via shin-tl."
        ),
        "lbl_bgm_info": (
            "Judul lagu di MUSIC MODE dirender dari sprite gambar title0_normal/playing & title1_normal/playing "
            "di dalam bgmmode.txa (640x2048, 64px per baris). Edit kolom Terjemahan lalu klik Generate & Repack."
        ),
        "lbl_story_info": (
            "Terjemahan dialog, pilihan, dan saveinfo cerita utama menggunakan main.csv melalui shin-tl.exe. "
            "Saat mem-build main.snr, Judul Scenario Mode (Section 72) akan ikut digabungkan otomatis."
        ),
        "lbl_txa_info": (
            "Kelola arsip grafik UI (.txa) seperti eventmode.txa (help_eventmode.png), bgmmode.txa, title.txa, dll. "
            "Menggunakan ShinDataUtil untuk ekstrak dan repack kembali."
        ),
        "lbl_exefs_info": (
            "Edit teks UI hardcoded di dalam exefs/main (seperti '達成率:' / 'Progres:' dan dialog sistem). "
            "Panjang byte UTF-8 teks baru TIDAK BOLEH melebihi batas asli (Max Bytes)."
        ),
        "lbl_builder_info": (
            "Gabungkan semua hasil terjemahan (main.snr + file .txa terpilih) menjadi romfs/patch.rom "
            "menggunakan format ROM2 (dc4) agar siap dipasang di emulator Eden / Nintendo Switch."
        ),
        "lbl_rom_mgr_info": (
            "Ekstrak file patch.rom yang sudah ada (mis. berisi movie/Opening atau UI lama), sisipkan/timpa "
            "file baru (main.snr, .txa, movie/, dll.) tanpa merusak struktur foldernya, lalu repack kembali sebagai ROM2 (dc4)."
        ),
        "col_relpath": "Path Relatif di Dalam patch.rom",
        "col_size": "Ukuran",
        "col_status": "Status",

        "col_idx": "#",
        "col_id": "ID",
        "col_cat": "Kategori",
        "col_orig": "Teks Asli (JP)",
        "col_trans": "Terjemahan",
        "col_sheet": "Sheet",
        "col_row": "Baris",
        "col_offset": "Offset",
        "col_bytes": "Byte (Baru / Maks)",
        "col_note": "Keterangan",

        "chk_include_snr": "Sertakan main.snr (Cerita + Judul Scenario)",
        "chk_story_csv": "Terapkan main.csv (Cerita)",
        "chk_sec72": "Terapkan Judul Scenario (Section 72)",
        "chk_sec48": "Terapkan Metadata BGM (Section 48)",
        "chk_no_lint": "Lewati lint CSV (--no-lint)",
        "chk_build_exefs": "Sekalian build exefs/main (jika main.elf ada)",
        "grp_txa_select": "Pilih arsip .txa untuk dimasukkan ke patch.rom:",
        "lbl_log": "Log Proses:",
        "msg_saved": "Berhasil disimpan.",
        "msg_error": "Terjadi Kesalahan",
        "msg_done": "Selesai",
    },
    "en": {
        "app_title": "D.C.4 Shin Engine - Translation & Patch Builder",
        "lang_label": "UI Language:",
        "tab_paths": "Paths Setup",
        "tab_scenario": "Scenario Mode Titles",
        "tab_bgm": "Music / BGM Titles",
        "tab_story": "Story Script (SNR/CSV)",
        "tab_txa": "UI Textures (.txa)",
        "tab_exefs": "ExeFS (main ELF/NSO)",
        "tab_rom_mgr": "patch.rom Manager (Extract/Merge)",
        "tab_builder": "Patch Builder (ROM & Mod)",

        "btn_browse": "Browse...",
        "btn_auto_detect": "Auto-Detect Paths",
        "btn_extract_datarom": "Extract data.rom...",
        "btn_save_cfg": "Save Configuration",
        "btn_load_snr": "Load from main.snr",
        "btn_export_csv": "Export CSV",
        "btn_import_csv": "Import CSV",
        "btn_save_csv": "Save CSV Changes",
        "btn_build_snr": "Build main.snr Now",
        "btn_gen_bgm_png": "Generate BGM PNG Sprites",
        "btn_pack_bgmmode": "Generate PNGs & Repack bgmmode.txa",
        "btn_snr_read": "Export main.snr -> CSV (shin-tl)",
        "btn_txa_extract": "Extract .txa to Folder",
        "btn_txa_encode": "Repack Folder -> .txa",
        "btn_open_folder": "Open Folder",
        "btn_exefs_extract": "Extract main NSO -> ELF",
        "btn_exefs_scan": "Scan ELF UI Strings",
        "btn_exefs_build": "Patch ELF & Build exefs/main",
        "btn_build_all": "Build patch.rom + Mod Output",
        "btn_refresh": "Refresh",
        "btn_rom_extract": "Extract patch.rom -> Workspace",
        "btn_rom_info": "Check ROM Info",
        "btn_rom_inject": "Insert / Overwrite File...",
        "btn_rom_inject_work": "Merge Built Files (work/)",
        "btn_rom_clean": "Clean Junk Files",
        "btn_rom_delete": "Remove Selected",
        "btn_rom_repack": "Repack Workspace -> patch.rom",

        "lbl_search": "Search:",
        "lbl_font": "Font:",
        "lbl_size": "Size (px):",
        "lbl_stroke": "Outline Width:",
        "lbl_preview_mode": "Preview Mode:",
        "lbl_normal": "Normal (Blue)",
        "lbl_playing": "Playing (Orange)",
        "lbl_status_ready": "Ready.",
        "lbl_scenario_info": (
            "Scenario Mode titles live in main.snr Header Section 72 (468 Shift-JIS entries). "
            "This tool updates Section 72 and safely recalculates all bytecode jump offsets via shin-tl."
        ),
        "lbl_bgm_info": (
            "MUSIC MODE track titles are pre-rendered PNG sprites (title0_normal/playing & title1_normal/playing) "
            "inside bgmmode.txa (640x2048, 64px per row). Edit translations and click Generate & Repack."
        ),
        "lbl_story_info": (
            "Main story dialogue, choices, and saveinfo use main.csv via shin-tl.exe. "
            "When building main.snr, Scenario Mode titles (Section 72) are merged automatically."
        ),
        "lbl_txa_info": (
            "Manage UI graphic archives (.txa) such as eventmode.txa (help_eventmode.png), bgmmode.txa, title.txa, etc. "
            "Uses ShinDataUtil to extract and repack PNGs."
        ),
        "lbl_exefs_info": (
            "Edit hardcoded UTF-8 UI strings inside exefs/main (such as '達成率:' / 'Progres:' and system prompts). "
            "New UTF-8 byte length MUST NOT exceed the original Max Bytes."
        ),
        "lbl_builder_info": (
            "Bundle all translated assets (main.snr + selected .txa archives) into romfs/patch.rom "
            "using ROM2 (dc4) format ready for Eden emulator / Nintendo Switch LayeredFS."
        ),
        "lbl_rom_mgr_info": (
            "Extract an existing patch.rom (e.g. containing custom movies/UI), insert or overwrite specific files "
            "(main.snr, .txa, movie/, etc.) while keeping folder structure intact, and repack cleanly as ROM2 (dc4)."
        ),
        "col_relpath": "Relative Path Inside patch.rom",
        "col_size": "Size",
        "col_status": "Status",

        "col_idx": "#",
        "col_id": "ID",
        "col_cat": "Category",
        "col_orig": "Original (JP)",
        "col_trans": "Translation",
        "col_sheet": "Sheet",
        "col_row": "Row",
        "col_offset": "Offset",
        "col_bytes": "Bytes (Used / Max)",
        "col_note": "Note",

        "chk_include_snr": "Include main.snr (Story + Scenario Titles)",
        "chk_story_csv": "Apply main.csv (Story)",
        "chk_sec72": "Apply Scenario Titles (Section 72)",
        "chk_sec48": "Apply BGM Metadata (Section 48)",
        "chk_no_lint": "Skip CSV lint (--no-lint)",
        "chk_build_exefs": "Also build exefs/main (if main.elf exists)",
        "grp_txa_select": "Select .txa archives to package into patch.rom:",
        "lbl_log": "Build Log:",
        "msg_saved": "Saved successfully.",
        "msg_error": "Error",
        "msg_done": "Done",
    },
}


def tr(lang: str, key: str) -> str:
    return STRINGS.get(lang, STRINGS["id"]).get(key, key)
