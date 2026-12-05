from __future__ import annotations

import csv
import os
import subprocess
import sys
import traceback
from pathlib import Path
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.bgm_sprite import (
    BgmTitleEntry,
    COLOR_OUTLINE_NORMAL,
    COLOR_OUTLINE_PLAYING,
    export_bgm_titles_csv,
    generate_all_bgm_sprites,
    load_bgm_titles_csv,
    render_bgm_row_to_painter,
    save_bgm_titles_csv,
)
from core.config import ProjectConfig, auto_detect_paths
from core.exefs_patcher import (
    ElfStringEntry,
    convert_elf_to_nso,
    convert_nso_to_elf,
    patch_elf_strings,
    scan_elf_ui_strings,
)
from core.rom_builder import build_snr, run_shin_tl_snr_read, stage_and_pack_patch
from core.rom_patch_manager import (
    clean_junk_files,
    extract_rom_archive,
    find_matching_rel_path,
    get_rom_info,
    inject_file_into_workspace,
    list_workspace_files,
    pack_workspace_to_rom,
)
from core.snr_header import (
    ScenarioTitleEntry,
    export_scenario_titles_csv,
    load_scenario_titles_csv,
    save_scenario_titles_csv,
)
from core.txa_manager import encode_txa, extract_txa, get_txa_out_dir, list_txa_files, list_txa_sprites
from i18n import tr


def make_checkerboard_pixmap(img: QImage, max_w: int = 560, max_h: int = 420) -> QPixmap:
    if img.isNull():
        return QPixmap()
    scaled = img.scaled(
        max_w,
        max_h,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    canvas = QImage(scaled.size(), QImage.Format.Format_RGBA8888)
    p = QPainter(canvas)
    tile = 12
    c1 = QColor(225, 232, 238)
    c2 = QColor(200, 210, 220)
    for y in range(0, canvas.height(), tile):
        for x in range(0, canvas.width(), tile):
            p.fillRect(x, y, tile, tile, c1 if ((x // tile + y // tile) % 2 == 0) else c2)
    p.drawImage(0, 0, scaled)
    p.end()
    return QPixmap.fromImage(canvas)


class WorkerThread(QThread):
    log_signal = pyqtSignal(str)
    done_signal = pyqtSignal(bool, str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        try:
            res = self.fn(self.log_signal.emit)
            self.done_signal.emit(True, str(res or ""))
        except Exception as exc:
            self.log_signal.emit(traceback.format_exc())
            self.done_signal.emit(False, str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.cfg = ProjectConfig.load()
        self.lang = self.cfg.language if self.cfg.language in ("id", "en") else "id"
        self.worker: Optional[WorkerThread] = None

        self.scenario_entries: List[ScenarioTitleEntry] = []
        self.bgm_entries: List[BgmTitleEntry] = []
        self.elf_entries: List[ElfStringEntry] = []

        self._scenario_csv_path = Path(self.cfg.work_dir) / "scenario_titles.csv"
        self._bgm_csv_path = Path(self.cfg.work_dir) / "bgm_titles.csv"

        self.resize(1280, 820)
        self._build_ui()
        self.retranslate_ui()
        self._initial_load()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # Top toolbar
        top_bar = QHBoxLayout()
        self.lbl_app_header = QLabel()
        self.lbl_app_header.setStyleSheet("font-size: 16px; font-weight: bold;")
        top_bar.addWidget(self.lbl_app_header)
        top_bar.addStretch()

        self.lbl_lang = QLabel()
        self.cmb_lang = QComboBox()
        self.cmb_lang.addItem("Bahasa Indonesia", "id")
        self.cmb_lang.addItem("English", "en")
        self.cmb_lang.setCurrentIndex(0 if self.lang == "id" else 1)
        self.cmb_lang.currentIndexChanged.connect(self._on_lang_changed)
        top_bar.addWidget(self.lbl_lang)
        top_bar.addWidget(self.cmb_lang)
        root.addLayout(top_bar)

        # Tabs
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._build_tab_scenario()
        self._build_tab_bgm()
        self._build_tab_story()
        self._build_tab_txa()
        self._build_tab_exefs()
        self._build_tab_rom_mgr()
        self._build_tab_builder()
        self._build_tab_paths()

        self.statusBar().showMessage(tr(self.lang, "lbl_status_ready"))

    # -------------------- TAB 1: Scenario Mode Titles --------------------
    def _build_tab_scenario(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_scenario_info = QLabel()
        self.lbl_scenario_info.setWordWrap(True)
        lay.addWidget(self.lbl_scenario_info)

        ctrl = QHBoxLayout()
        self.btn_sc_load = QPushButton()
        self.btn_sc_load.clicked.connect(self.action_load_scenario_from_snr)
        self.btn_sc_import = QPushButton()
        self.btn_sc_import.clicked.connect(self.action_import_scenario_csv)
        self.btn_sc_export = QPushButton()
        self.btn_sc_export.clicked.connect(self.action_export_scenario_csv)
        self.btn_sc_save = QPushButton()
        self.btn_sc_save.clicked.connect(self.action_save_scenario_csv)
        self.btn_sc_build = QPushButton()
        self.btn_sc_build.clicked.connect(self.action_build_snr_from_scenario_tab)
        for b in (self.btn_sc_load, self.btn_sc_import, self.btn_sc_export, self.btn_sc_save, self.btn_sc_build):
            ctrl.addWidget(b)
        ctrl.addStretch()
        self.lbl_sc_search = QLabel()
        self.txt_sc_search = QLineEdit()
        self.txt_sc_search.setFixedWidth(220)
        self.txt_sc_search.textChanged.connect(self._filter_scenario_table)
        ctrl.addWidget(self.lbl_sc_search)
        ctrl.addWidget(self.txt_sc_search)
        lay.addLayout(ctrl)

        self.tbl_scenario = QTableWidget(0, 6)
        self.tbl_scenario.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.tbl_scenario.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.tbl_scenario.itemChanged.connect(self._on_scenario_item_changed)
        lay.addWidget(self.tbl_scenario, 1)

        self.tabs.addTab(tab, "")
        self.tab_scenario = tab

    # -------------------- TAB 2: Music / BGM Titles --------------------
    def _build_tab_bgm(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_bgm_info = QLabel()
        self.lbl_bgm_info.setWordWrap(True)
        lay.addWidget(self.lbl_bgm_info)

        ctrl = QHBoxLayout()
        self.btn_bgm_load = QPushButton()
        self.btn_bgm_load.clicked.connect(self.action_load_bgm_from_snr)
        self.btn_bgm_import = QPushButton()
        self.btn_bgm_import.clicked.connect(self.action_import_bgm_csv)
        self.btn_bgm_save = QPushButton()
        self.btn_bgm_save.clicked.connect(self.action_save_bgm_csv)
        self.btn_bgm_gen = QPushButton()
        self.btn_bgm_gen.clicked.connect(lambda: self.action_generate_bgm(repack=False))
        self.btn_bgm_pack = QPushButton()
        self.btn_bgm_pack.clicked.connect(lambda: self.action_generate_bgm(repack=True))
        for b in (self.btn_bgm_load, self.btn_bgm_import, self.btn_bgm_save, self.btn_bgm_gen, self.btn_bgm_pack):
            ctrl.addWidget(b)
        ctrl.addStretch()
        lay.addLayout(ctrl)

        style_row = QHBoxLayout()
        self.lbl_bgm_font = QLabel()
        self.txt_bgm_font = QLineEdit("Yu Gothic UI")
        self.txt_bgm_font.setFixedWidth(160)
        self.lbl_bgm_size = QLabel()
        self.spn_bgm_size = QSpinBox()
        self.spn_bgm_size.setRange(16, 48)
        self.spn_bgm_size.setValue(33)
        self.lbl_bgm_stroke = QLabel()
        self.spn_bgm_stroke = QDoubleSpinBox()
        self.spn_bgm_stroke.setRange(1.0, 12.0)
        self.spn_bgm_stroke.setSingleStep(0.5)
        self.spn_bgm_stroke.setValue(5.5)
        self.lbl_bgm_mode = QLabel()
        self.cmb_bgm_mode = QComboBox()
        self.cmb_bgm_mode.addItem("Normal", False)
        self.cmb_bgm_mode.addItem("Playing", True)
        for w in (
            self.lbl_bgm_font, self.txt_bgm_font,
            self.lbl_bgm_size, self.spn_bgm_size,
            self.lbl_bgm_stroke, self.spn_bgm_stroke,
            self.lbl_bgm_mode, self.cmb_bgm_mode,
        ):
            style_row.addWidget(w)
        style_row.addStretch()
        lay.addLayout(style_row)

        self.txt_bgm_font.textChanged.connect(self._update_bgm_preview)
        self.spn_bgm_size.valueChanged.connect(self._update_bgm_preview)
        self.spn_bgm_stroke.valueChanged.connect(self._update_bgm_preview)
        self.cmb_bgm_mode.currentIndexChanged.connect(self._update_bgm_preview)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.tbl_bgm = QTableWidget(0, 6)
        self.tbl_bgm.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.tbl_bgm.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.tbl_bgm.itemChanged.connect(self._on_bgm_item_changed)
        self.tbl_bgm.currentCellChanged.connect(lambda *_: self._update_bgm_preview())
        split.addWidget(self.tbl_bgm)

        prev_box = QWidget()
        prev_lay = QVBoxLayout(prev_box)
        self.lbl_bgm_preview = QLabel()
        self.lbl_bgm_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_bgm_preview.setMinimumSize(460, 160)
        self.lbl_bgm_preview.setStyleSheet("border: 1px solid #888; background: #1c4e6c;")
        prev_lay.addWidget(self.lbl_bgm_preview)
        prev_lay.addStretch()
        split.addWidget(prev_box)
        split.setSizes([780, 480])
        lay.addWidget(split, 1)

        self.tabs.addTab(tab, "")
        self.tab_bgm = tab

    # -------------------- TAB 3: Story Script --------------------
    def _build_tab_story(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_story_info = QLabel()
        self.lbl_story_info.setWordWrap(True)
        lay.addWidget(self.lbl_story_info)

        ctrl = QHBoxLayout()
        self.btn_story_read = QPushButton()
        self.btn_story_read.clicked.connect(self.action_snr_read_csv)
        self.btn_story_open = QPushButton()
        self.btn_story_open.clicked.connect(lambda: self._open_path(Path(self.cfg.story_csv)))
        self.btn_story_preview = QPushButton()
        self.btn_story_preview.clicked.connect(self.action_load_story_preview)
        self.btn_story_build = QPushButton()
        self.btn_story_build.clicked.connect(self.action_build_snr_from_story_tab)
        for b in (self.btn_story_read, self.btn_story_open, self.btn_story_preview, self.btn_story_build):
            ctrl.addWidget(b)
        ctrl.addStretch()
        self.lbl_story_search = QLabel()
        self.txt_story_search = QLineEdit()
        self.txt_story_search.setFixedWidth(220)
        self.txt_story_search.returnPressed.connect(self.action_load_story_preview)
        ctrl.addWidget(self.lbl_story_search)
        ctrl.addWidget(self.txt_story_search)
        lay.addLayout(ctrl)

        self.tbl_story = QTableWidget(0, 5)
        self.tbl_story.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl_story.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl_story, 1)

        self.tabs.addTab(tab, "")
        self.tab_story = tab

    # -------------------- TAB 4: UI Textures (.txa) --------------------
    def _build_tab_txa(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_txa_info = QLabel()
        self.lbl_txa_info.setWordWrap(True)
        lay.addWidget(self.lbl_txa_info)

        ctrl = QHBoxLayout()
        self.btn_txa_refresh = QPushButton()
        self.btn_txa_refresh.clicked.connect(self._refresh_txa_list)
        self.btn_txa_extract = QPushButton()
        self.btn_txa_extract.clicked.connect(self.action_txa_extract)
        self.btn_txa_encode = QPushButton()
        self.btn_txa_encode.clicked.connect(self.action_txa_encode)
        self.btn_txa_open = QPushButton()
        self.btn_txa_open.clicked.connect(self.action_txa_open_folder)
        for b in (self.btn_txa_refresh, self.btn_txa_extract, self.btn_txa_encode, self.btn_txa_open):
            ctrl.addWidget(b)
        ctrl.addStretch()
        lay.addLayout(ctrl)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.lst_txa = QListWidget()
        self.lst_txa.currentItemChanged.connect(self._on_txa_selected)
        self.lst_txa_sprites = QListWidget()
        self.lst_txa_sprites.currentItemChanged.connect(self._on_sprite_selected)
        self.lbl_txa_preview = QLabel()
        self.lbl_txa_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_txa_preview.setMinimumSize(520, 400)
        self.lbl_txa_preview.setStyleSheet("border: 1px solid #888;")
        split.addWidget(self.lst_txa)
        split.addWidget(self.lst_txa_sprites)
        split.addWidget(self.lbl_txa_preview)
        split.setSizes([240, 240, 620])
        lay.addWidget(split, 1)

        self.tabs.addTab(tab, "")
        self.tab_txa = tab

    # -------------------- TAB 5: ExeFS --------------------
    def _build_tab_exefs(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_exefs_info = QLabel()
        self.lbl_exefs_info.setWordWrap(True)
        lay.addWidget(self.lbl_exefs_info)

        ctrl = QHBoxLayout()
        self.btn_exefs_extract = QPushButton()
        self.btn_exefs_extract.clicked.connect(self.action_exefs_extract)
        self.btn_exefs_scan = QPushButton()
        self.btn_exefs_scan.clicked.connect(self.action_exefs_scan)
        self.btn_exefs_build = QPushButton()
        self.btn_exefs_build.clicked.connect(self.action_exefs_build)
        for b in (self.btn_exefs_extract, self.btn_exefs_scan, self.btn_exefs_build):
            ctrl.addWidget(b)
        ctrl.addStretch()
        lay.addLayout(ctrl)

        self.tbl_exefs = QTableWidget(0, 5)
        self.tbl_exefs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl_exefs.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tbl_exefs.itemChanged.connect(self._on_exefs_item_changed)
        lay.addWidget(self.tbl_exefs, 1)

        self.tabs.addTab(tab, "")
        self.tab_exefs = tab

    # -------------------- TAB 6: patch.rom Manager --------------------
    def _build_tab_rom_mgr(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_rom_mgr_info = QLabel()
        self.lbl_rom_mgr_info.setWordWrap(True)
        lay.addWidget(self.lbl_rom_mgr_info)

        # Source & Output row
        io_form = QFormLayout()
        row_src = QHBoxLayout()
        self.txt_rom_src = QLineEdit()
        self.txt_rom_src.setPlaceholderText("Klik '...' untuk memilih file patch.rom atau data.rom / Click '...' to select .rom")
        self.btn_rom_src_browse = QPushButton("...")
        self.btn_rom_src_browse.setFixedWidth(40)
        self.btn_rom_src_browse.clicked.connect(self._browse_rom_source)
        row_src.addWidget(self.txt_rom_src)
        row_src.addWidget(self.btn_rom_src_browse)
        io_form.addRow("Source .rom:", row_src)

        row_ws = QHBoxLayout()
        self.txt_rom_ws = QLineEdit(str(Path(self.cfg.work_dir) / "patch_workspace"))
        self.btn_rom_ws_browse = QPushButton("...")
        self.btn_rom_ws_browse.setFixedWidth(40)
        self.btn_rom_ws_browse.clicked.connect(lambda: self._browse_path(self.txt_rom_ws, True))
        row_ws.addWidget(self.txt_rom_ws)
        row_ws.addWidget(self.btn_rom_ws_browse)
        io_form.addRow("Workspace Dir:", row_ws)

        row_out = QHBoxLayout()
        self.txt_rom_out = QLineEdit(str(Path(self.cfg.output_mod_dir) / "romfs" / "patch.rom"))
        self.btn_rom_out_browse = QPushButton("...")
        self.btn_rom_out_browse.setFixedWidth(40)
        self.btn_rom_out_browse.clicked.connect(self._browse_rom_save)
        row_out.addWidget(self.txt_rom_out)
        row_out.addWidget(self.btn_rom_out_browse)
        io_form.addRow("Output patch.rom:", row_out)
        lay.addLayout(io_form)

        ctrl1 = QHBoxLayout()
        self.btn_rom_extract = QPushButton()
        self.btn_rom_extract.clicked.connect(self.action_rom_extract)
        self.btn_rom_info = QPushButton()
        self.btn_rom_info.clicked.connect(self.action_rom_info)
        self.btn_rom_inject = QPushButton()
        self.btn_rom_inject.clicked.connect(self.action_rom_inject_file)
        self.btn_rom_inject_work = QPushButton()
        self.btn_rom_inject_work.clicked.connect(self.action_rom_inject_work)
        for b in (self.btn_rom_extract, self.btn_rom_info, self.btn_rom_inject, self.btn_rom_inject_work):
            ctrl1.addWidget(b)
        ctrl1.addStretch()
        lay.addLayout(ctrl1)

        ctrl2 = QHBoxLayout()
        self.btn_rom_refresh = QPushButton()
        self.btn_rom_refresh.clicked.connect(self._refresh_rom_workspace)
        self.btn_rom_open_ws = QPushButton()
        self.btn_rom_open_ws.clicked.connect(lambda: self._open_path(Path(self.txt_rom_ws.text().strip())))
        self.btn_rom_clean = QPushButton()
        self.btn_rom_clean.clicked.connect(self.action_rom_clean_junk)
        self.btn_rom_delete = QPushButton()
        self.btn_rom_delete.clicked.connect(self.action_rom_delete_selected)
        self.btn_rom_repack = QPushButton()
        self.btn_rom_repack.setStyleSheet("font-weight: bold;")
        self.btn_rom_repack.clicked.connect(self.action_rom_repack)
        for b in (self.btn_rom_refresh, self.btn_rom_open_ws, self.btn_rom_clean, self.btn_rom_delete, self.btn_rom_repack):
            ctrl2.addWidget(b)
        ctrl2.addStretch()
        lay.addLayout(ctrl2)

        self.tbl_rom_ws = QTableWidget(0, 3)
        self.tbl_rom_ws.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_rom_ws.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl_rom_ws, 1)

        self.txt_rom_log = QTextEdit()
        self.txt_rom_log.setReadOnly(True)
        self.txt_rom_log.setMaximumHeight(160)
        lay.addWidget(self.txt_rom_log)

        self.tabs.addTab(tab, "")
        self.tab_rom_mgr = tab

    # -------------------- TAB 7: Patch Builder --------------------
    def _build_tab_builder(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)

        self.lbl_builder_info = QLabel()
        self.lbl_builder_info.setWordWrap(True)
        lay.addWidget(self.lbl_builder_info)

        opts = QHBoxLayout()
        left_opts = QVBoxLayout()
        self.chk_include_snr = QCheckBox()
        self.chk_include_snr.setChecked(True)
        self.chk_story_csv = QCheckBox()
        self.chk_story_csv.setChecked(True)
        self.chk_sec72 = QCheckBox()
        self.chk_sec72.setChecked(True)
        self.chk_sec48 = QCheckBox()
        self.chk_sec48.setChecked(True)
        self.chk_no_lint = QCheckBox()
        self.chk_no_lint.setChecked(True)
        self.chk_build_exefs = QCheckBox()
        self.chk_build_exefs.setChecked(True)
        for c in (
            self.chk_include_snr,
            self.chk_story_csv,
            self.chk_sec72,
            self.chk_sec48,
            self.chk_no_lint,
            self.chk_build_exefs,
        ):
            left_opts.addWidget(c)
        left_opts.addStretch()

        self.grp_txa_select = QGroupBox()
        grp_lay = QVBoxLayout(self.grp_txa_select)
        self.lst_builder_txa = QListWidget()
        grp_lay.addWidget(self.lst_builder_txa)

        opts.addLayout(left_opts, 1)
        opts.addWidget(self.grp_txa_select, 1)
        lay.addLayout(opts)

        btn_row = QHBoxLayout()
        self.btn_build_all = QPushButton()
        self.btn_build_all.setStyleSheet("font-weight: bold; padding: 8px 16px;")
        self.btn_build_all.clicked.connect(self.action_build_all)
        self.btn_open_mod = QPushButton()
        self.btn_open_mod.clicked.connect(lambda: self._open_path(Path(self.cfg.output_mod_dir)))
        btn_row.addWidget(self.btn_build_all)
        btn_row.addWidget(self.btn_open_mod)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        self.lbl_log = QLabel()
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        lay.addWidget(self.lbl_log)
        lay.addWidget(self.txt_log, 1)

        self.tabs.addTab(tab, "")
        self.tab_builder = tab

    # -------------------- TAB 7: Paths Setup --------------------
    def _build_tab_paths(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        form = QFormLayout()

        self._path_edits: Dict[str, QLineEdit] = {}
        fields = [
            ("workspace_root", "Workspace Root", True),
            ("data_extracted_dir", "data_extracted/", True),
            ("base_snr", "Base main.snr", False),
            ("story_csv", "Story main.csv", False),
            ("shin_tl_exe", "shin-tl.exe", False),
            ("shindatautil_exe", "ShinDataUtil.exe", False),
            ("exefs_dir", "ExeFS Folder", True),
            ("nx2elf_exe", "nx2elf.exe", False),
            ("elf2nso_exe", "elf2nso.exe", False),
            ("work_dir", "Work Dir", True),
            ("output_mod_dir", "Output Mod Dir", True),
        ]
        for key, label, is_dir in fields:
            row = QHBoxLayout()
            edit = QLineEdit(getattr(self.cfg, key))
            btn = QPushButton("...")
            btn.setFixedWidth(40)
            btn.clicked.connect(lambda _, e=edit, d=is_dir: self._browse_path(e, d))
            row.addWidget(edit)
            row.addWidget(btn)
            form.addRow(label, row)
            self._path_edits[key] = edit

        lay.addLayout(form)
        path_btns = QHBoxLayout()
        self.btn_auto_detect = QPushButton()
        self.btn_auto_detect.clicked.connect(self.action_auto_detect_paths)
        self.btn_extract_datarom = QPushButton()
        self.btn_extract_datarom.clicked.connect(self.action_extract_datarom)
        self.btn_save_cfg = QPushButton()
        self.btn_save_cfg.clicked.connect(self.action_save_config)
        path_btns.addWidget(self.btn_auto_detect)
        path_btns.addWidget(self.btn_extract_datarom)
        path_btns.addWidget(self.btn_save_cfg)
        path_btns.addStretch()
        lay.addLayout(path_btns)
        lay.addStretch()

        self.tabs.addTab(tab, "")
        self.tab_paths = tab

    # -------------------- i18n --------------------
    def retranslate_ui(self) -> None:
        L = self.lang
        self.setWindowTitle(tr(L, "app_title"))
        self.lbl_app_header.setText(tr(L, "app_title"))
        self.lbl_lang.setText(tr(L, "lang_label"))

        self.tabs.setTabText(self.tabs.indexOf(self.tab_scenario), tr(L, "tab_scenario"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_bgm), tr(L, "tab_bgm"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_story), tr(L, "tab_story"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_txa), tr(L, "tab_txa"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_exefs), tr(L, "tab_exefs"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_rom_mgr), tr(L, "tab_rom_mgr"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_builder), tr(L, "tab_builder"))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_paths), tr(L, "tab_paths"))

        self.lbl_scenario_info.setText(tr(L, "lbl_scenario_info"))
        self.btn_sc_load.setText(tr(L, "btn_load_snr"))
        self.btn_sc_import.setText(tr(L, "btn_import_csv"))
        self.btn_sc_export.setText(tr(L, "btn_export_csv"))
        self.btn_sc_save.setText(tr(L, "btn_save_csv"))
        self.btn_sc_build.setText(tr(L, "btn_build_snr"))
        self.lbl_sc_search.setText(tr(L, "lbl_search"))
        self.tbl_scenario.setHorizontalHeaderLabels([
            tr(L, "col_idx"), "ID A", "ID B", tr(L, "col_cat"), tr(L, "col_orig"), tr(L, "col_trans")
        ])

        self.lbl_bgm_info.setText(tr(L, "lbl_bgm_info"))
        self.btn_bgm_load.setText(tr(L, "btn_load_snr"))
        self.btn_bgm_import.setText(tr(L, "btn_import_csv"))
        self.btn_bgm_save.setText(tr(L, "btn_save_csv"))
        self.btn_bgm_gen.setText(tr(L, "btn_gen_bgm_png"))
        self.btn_bgm_pack.setText(tr(L, "btn_pack_bgmmode"))
        self.lbl_bgm_font.setText(tr(L, "lbl_font"))
        self.lbl_bgm_size.setText(tr(L, "lbl_size"))
        self.lbl_bgm_stroke.setText(tr(L, "lbl_stroke"))
        self.lbl_bgm_mode.setText(tr(L, "lbl_preview_mode"))
        self.cmb_bgm_mode.setItemText(0, tr(L, "lbl_normal"))
        self.cmb_bgm_mode.setItemText(1, tr(L, "lbl_playing"))
        self.tbl_bgm.setHorizontalHeaderLabels([
            tr(L, "col_row"), tr(L, "col_sheet"), "Sheet Row", tr(L, "col_id"), tr(L, "col_orig"), tr(L, "col_trans")
        ])

        self.lbl_story_info.setText(tr(L, "lbl_story_info"))
        self.btn_story_read.setText(tr(L, "btn_snr_read"))
        self.btn_story_open.setText("Buka main.csv" if L == "id" else "Open main.csv")
        self.btn_story_preview.setText(tr(L, "btn_refresh"))
        self.btn_story_build.setText(tr(L, "btn_build_snr"))
        self.lbl_story_search.setText(tr(L, "lbl_search"))
        self.tbl_story.setHorizontalHeaderLabels([
            tr(L, "col_idx"), tr(L, "col_offset"), "Source", tr(L, "col_orig"), tr(L, "col_trans")
        ])

        self.lbl_txa_info.setText(tr(L, "lbl_txa_info"))
        self.btn_txa_refresh.setText(tr(L, "btn_refresh"))
        self.btn_txa_extract.setText(tr(L, "btn_txa_extract"))
        self.btn_txa_encode.setText(tr(L, "btn_txa_encode"))
        self.btn_txa_open.setText(tr(L, "btn_open_folder"))

        self.lbl_exefs_info.setText(tr(L, "lbl_exefs_info"))
        self.btn_exefs_extract.setText(tr(L, "btn_exefs_extract"))
        self.btn_exefs_scan.setText(tr(L, "btn_exefs_scan"))
        self.btn_exefs_build.setText(tr(L, "btn_exefs_build"))
        self.tbl_exefs.setHorizontalHeaderLabels([
            tr(L, "col_offset"), tr(L, "col_orig"), tr(L, "col_trans"), tr(L, "col_bytes"), tr(L, "col_note")
        ])

        self.lbl_rom_mgr_info.setText(tr(L, "lbl_rom_mgr_info"))
        self.btn_rom_extract.setText(tr(L, "btn_rom_extract"))
        self.btn_rom_info.setText(tr(L, "btn_rom_info"))
        self.btn_rom_inject.setText(tr(L, "btn_rom_inject"))
        self.btn_rom_inject_work.setText(tr(L, "btn_rom_inject_work"))
        self.btn_rom_refresh.setText(tr(L, "btn_refresh"))
        self.btn_rom_open_ws.setText(tr(L, "btn_open_folder"))
        self.btn_rom_clean.setText(tr(L, "btn_rom_clean"))
        self.btn_rom_delete.setText(tr(L, "btn_rom_delete"))
        self.btn_rom_repack.setText(tr(L, "btn_rom_repack"))
        self.tbl_rom_ws.setHorizontalHeaderLabels([
            tr(L, "col_relpath"), tr(L, "col_size"), tr(L, "col_status")
        ])

        self.lbl_builder_info.setText(tr(L, "lbl_builder_info"))
        self.chk_include_snr.setText(tr(L, "chk_include_snr"))
        self.chk_story_csv.setText(tr(L, "chk_story_csv"))
        self.chk_sec72.setText(tr(L, "chk_sec72"))
        self.chk_sec48.setText(tr(L, "chk_sec48"))
        self.chk_no_lint.setText(tr(L, "chk_no_lint"))
        self.chk_build_exefs.setText(tr(L, "chk_build_exefs"))
        self.grp_txa_select.setTitle(tr(L, "grp_txa_select"))
        self.btn_build_all.setText(tr(L, "btn_build_all"))
        self.btn_open_mod.setText(tr(L, "btn_open_folder"))
        self.lbl_log.setText(tr(L, "lbl_log"))

        self.btn_auto_detect.setText(tr(L, "btn_auto_detect"))
        self.btn_extract_datarom.setText(tr(L, "btn_extract_datarom"))
        self.btn_save_cfg.setText(tr(L, "btn_save_cfg"))

    def _on_lang_changed(self) -> None:
        self.lang = self.cmb_lang.currentData()
        self.cfg.language = self.lang
        self.cfg.save()
        self.retranslate_ui()

    # -------------------- Initial & Helpers --------------------
    def _initial_load(self) -> None:
        base_snr = Path(self.cfg.base_snr)
        if self._scenario_csv_path.exists():
            self.scenario_entries = load_scenario_titles_csv(self._scenario_csv_path)
            self._populate_scenario_table()
        elif base_snr.exists():
            self.action_load_scenario_from_snr()

        if self._bgm_csv_path.exists():
            self.bgm_entries = load_bgm_titles_csv(self._bgm_csv_path)
            self._populate_bgm_table()
        elif base_snr.exists():
            self.action_load_bgm_from_snr()

        self._refresh_txa_list()

        elf_path = Path(self.cfg.exefs_dir) / "main.elf"
        if elf_path.exists():
            self.action_exefs_scan()
        self._refresh_rom_workspace()

    def _browse_path(self, edit: QLineEdit, is_dir: bool) -> None:
        if is_dir:
            res = QFileDialog.getExistingDirectory(self, "Select Directory", edit.text())
        else:
            res, _ = QFileDialog.getOpenFileName(self, "Select File", edit.text())
        if res:
            edit.setText(res)

    def _open_path(self, p: Path) -> None:
        p.mkdir(parents=True, exist_ok=True) if p.suffix == "" else None
        if p.exists():
            os.startfile(str(p))

    def _run_bg(self, fn, on_ok=None) -> None:
        if self.worker and self.worker.isRunning():
            return
        self.statusBar().showMessage("Working...")
        self.worker = WorkerThread(fn)
        self.worker.log_signal.connect(self._append_log)

        def _finished(ok: bool, msg: str) -> None:
            self.statusBar().showMessage(tr(self.lang, "msg_done") if ok else tr(self.lang, "msg_error"))
            if not ok:
                QMessageBox.critical(self, tr(self.lang, "msg_error"), msg)
            else:
                if on_ok:
                    on_ok(msg)

        self.worker.done_signal.connect(_finished)
        self.worker.start()

    def _append_log(self, text: str) -> None:
        self.txt_log.append(text)
        if hasattr(self, "txt_rom_log"):
            self.txt_rom_log.append(text)

    # -------------------- Scenario Mode Actions --------------------
    def action_load_scenario_from_snr(self) -> None:
        snr_p = Path(self.cfg.base_snr)
        if not snr_p.exists():
            return
        self.scenario_entries = export_scenario_titles_csv(snr_p, self._scenario_csv_path)
        self._populate_scenario_table()

    def _populate_scenario_table(self) -> None:
        self.tbl_scenario.blockSignals(True)
        self.tbl_scenario.setRowCount(len(self.scenario_entries))
        for r, e in enumerate(self.scenario_entries):
            vals = [str(e.index), str(e.id_a), str(e.id_b), str(e.category), e.original, e.translated]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c < 5:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tbl_scenario.setItem(r, c, it)
        self.tbl_scenario.blockSignals(False)
        self._filter_scenario_table()

    def _on_scenario_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 5:
            row = item.row()
            if 0 <= row < len(self.scenario_entries):
                self.scenario_entries[row].translated = item.text()

    def _filter_scenario_table(self) -> None:
        q = self.txt_sc_search.text().strip().lower()
        for r, e in enumerate(self.scenario_entries):
            match = (not q) or (q in e.original.lower()) or (q in e.translated.lower()) or (q == str(e.index))
            self.tbl_scenario.setRowHidden(r, not match)

    def action_save_scenario_csv(self) -> None:
        save_scenario_titles_csv(self._scenario_csv_path, self.scenario_entries)
        self.statusBar().showMessage(f"{tr(self.lang, 'msg_saved')} ({self._scenario_csv_path.name})")

    def action_import_scenario_csv(self) -> None:
        fp, _ = QFileDialog.getOpenFileName(self, "Import Scenario CSV", str(self._scenario_csv_path), "CSV (*.csv)")
        if not fp:
            return
        self.scenario_entries = load_scenario_titles_csv(Path(fp))
        save_scenario_titles_csv(self._scenario_csv_path, self.scenario_entries)
        self._populate_scenario_table()

    def action_export_scenario_csv(self) -> None:
        fp, _ = QFileDialog.getSaveFileName(self, "Export Scenario CSV", str(self._scenario_csv_path), "CSV (*.csv)")
        if not fp:
            return
        save_scenario_titles_csv(Path(fp), self.scenario_entries)

    def action_build_snr_from_scenario_tab(self) -> None:
        self.action_save_scenario_csv()
        self._build_snr_async()

    # -------------------- Music / BGM Actions --------------------
    def action_load_bgm_from_snr(self) -> None:
        snr_p = Path(self.cfg.base_snr)
        if not snr_p.exists():
            return
        self.bgm_entries = export_bgm_titles_csv(snr_p, self._bgm_csv_path)
        self._populate_bgm_table()

    def _populate_bgm_table(self) -> None:
        self.tbl_bgm.blockSignals(True)
        self.tbl_bgm.setRowCount(len(self.bgm_entries))
        for r, e in enumerate(self.bgm_entries):
            vals = [str(e.row_global), e.sheet, str(e.sheet_row), e.bgm_id, e.original, e.translated]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c < 5:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tbl_bgm.setItem(r, c, it)
        self.tbl_bgm.blockSignals(False)
        if self.bgm_entries:
            self.tbl_bgm.selectRow(1 if len(self.bgm_entries) > 1 else 0)
            self._update_bgm_preview()

    def _on_bgm_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 5:
            row = item.row()
            if 0 <= row < len(self.bgm_entries):
                self.bgm_entries[row].translated = item.text()
                self._update_bgm_preview()

    def action_import_bgm_csv(self) -> None:
        fp, _ = QFileDialog.getOpenFileName(self, "Import BGM CSV", str(self._bgm_csv_path), "CSV (*.csv)")
        if not fp:
            return
        self.bgm_entries = load_bgm_titles_csv(Path(fp))
        save_bgm_titles_csv(self._bgm_csv_path, self.bgm_entries)
        self._populate_bgm_table()

    def action_save_bgm_csv(self) -> None:
        save_bgm_titles_csv(self._bgm_csv_path, self.bgm_entries)
        self.statusBar().showMessage(f"{tr(self.lang, 'msg_saved')} ({self._bgm_csv_path.name})")

    def _update_bgm_preview(self) -> None:
        row = self.tbl_bgm.currentRow()
        if row < 0 or row >= len(self.bgm_entries):
            return
        e = self.bgm_entries[row]
        txt = e.translated.strip() or e.original
        playing = bool(self.cmb_bgm_mode.currentData())
        outline = COLOR_OUTLINE_PLAYING if playing else COLOR_OUTLINE_NORMAL

        img = QImage(640, 64, QImage.Format.Format_RGBA8888)
        img.fill(QColor(0, 0, 0, 0))
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        render_bgm_row_to_painter(
            painter,
            text=txt,
            y_top=0,
            outline_color=outline,
            font_family=self.txt_bgm_font.text().strip() or "Yu Gothic UI",
            font_size_px=self.spn_bgm_size.value(),
            stroke_width=self.spn_bgm_stroke.value(),
        )
        painter.end()

        # Composite onto a cyan capsule mockup
        bg = QImage(640, 88, QImage.Format.Format_RGBA8888)
        bg.fill(QColor(220, 240, 250))
        p2 = QPainter(bg)
        p2.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p2.setBrush(QColor(40, 190, 235))
        p2.setPen(QColor(20, 150, 200))
        p2.drawRoundedRect(12, 12, 616, 64, 32, 32)
        p2.drawImage(0, 12, img)
        p2.end()
        self.lbl_bgm_preview.setPixmap(QPixmap.fromImage(bg).scaled(540, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def action_generate_bgm(self, repack: bool) -> None:
        self.action_save_bgm_csv()
        font_family = self.txt_bgm_font.text().strip() or "Yu Gothic UI"
        font_size = self.spn_bgm_size.value()
        stroke = self.spn_bgm_stroke.value()
        entries = list(self.bgm_entries)

        def job(log):
            bgmmode_dir = Path(self.cfg.data_extracted_dir) / "bgmmode_txa_out"
            if not (bgmmode_dir / "index.txt").exists():
                extract_txa(Path(self.cfg.shindatautil_exe), Path(self.cfg.data_extracted_dir) / "bgmmode.txa", bgmmode_dir)
            outs = generate_all_bgm_sprites(entries, bgmmode_dir, font_family=font_family, font_size_px=font_size, stroke_width=stroke)
            for p in outs:
                log(f"Generated: {p}")
            if repack:
                out_txa = Path(self.cfg.work_dir) / "bgmmode.txa"
                res = encode_txa(Path(self.cfg.shindatautil_exe), bgmmode_dir, out_txa)
                if res:
                    log(res)
                log(f"Repacked bgmmode.txa -> {out_txa}")
            return "OK"

        self._run_bg(job, on_ok=lambda _: QMessageBox.information(self, tr(self.lang, "msg_done"), "BGM sprites updated!"))

    # -------------------- Story Script Actions --------------------
    def action_snr_read_csv(self) -> None:
        def job(log):
            run_shin_tl_snr_read(Path(self.cfg.shin_tl_exe), Path(self.cfg.base_snr), Path(self.cfg.story_csv), log=log)
            return "OK"

        self._run_bg(job, on_ok=lambda _: self.action_load_story_preview())

    def action_load_story_preview(self) -> None:
        csv_p = Path(self.cfg.story_csv)
        if not csv_p.exists():
            return
        q = self.txt_story_search.text().strip().lower()
        rows = []
        with csv_p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                s = row.get("s", "")
                t = row.get("translated", "")
                if (not q) or (q in s.lower()) or (q in t.lower()):
                    rows.append(row)
                    if len(rows) >= 300:
                        break
        self.tbl_story.setRowCount(len(rows))
        for r, row in enumerate(rows):
            vals = [row.get("index", ""), row.get("offset", ""), row.get("source", ""), row.get("s", ""), row.get("translated", "")]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tbl_story.setItem(r, c, it)

    def action_build_snr_from_story_tab(self) -> None:
        self.action_save_scenario_csv()
        self._build_snr_async()

    def _build_snr_async(self) -> None:
        def job(log):
            out_snr = Path(self.cfg.work_dir) / "main.snr"
            build_snr(
                self.cfg,
                out_snr=out_snr,
                story_csv=Path(self.cfg.story_csv) if self.chk_story_csv.isChecked() else None,
                scenario_csv=self._scenario_csv_path if self.chk_sec72.isChecked() else None,
                bgm_csv=self._bgm_csv_path if self.chk_sec48.isChecked() else None,
                no_lint=self.chk_no_lint.isChecked(),
                log=log,
            )
            log(f"Built SNR: {out_snr}")
            return str(out_snr)

        self._run_bg(job, on_ok=lambda p: QMessageBox.information(self, tr(self.lang, "msg_done"), f"main.snr built:\n{p}"))

    # -------------------- UI Textures (.txa) Actions --------------------
    def _refresh_txa_list(self) -> None:
        de = Path(self.cfg.data_extracted_dir)
        txas = list_txa_files(de)
        self.lst_txa.clear()
        self.lst_builder_txa.clear()
        default_checked = {"eventmode", "bgmmode", "title"}
        for p in txas:
            self.lst_txa.addItem(p.name)
            it = QListWidgetItem(p.stem)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if p.stem in default_checked else Qt.CheckState.Unchecked)
            self.lst_builder_txa.addItem(it)

    def _on_txa_selected(self, cur: Optional[QListWidgetItem], _prev=None) -> None:
        self.lst_txa_sprites.clear()
        if not cur:
            return
        out_dir = get_txa_out_dir(Path(self.cfg.data_extracted_dir), cur.text())
        for sp in list_txa_sprites(out_dir):
            self.lst_txa_sprites.addItem(sp.name)

    def _on_sprite_selected(self, cur: Optional[QListWidgetItem], _prev=None) -> None:
        if not cur or not self.lst_txa.currentItem():
            return
        out_dir = get_txa_out_dir(Path(self.cfg.data_extracted_dir), self.lst_txa.currentItem().text())
        img_path = out_dir / cur.text()
        if img_path.exists():
            img = QImage(str(img_path))
            self.lbl_txa_preview.setPixmap(make_checkerboard_pixmap(img))

    def action_txa_extract(self) -> None:
        it = self.lst_txa.currentItem()
        if not it:
            return
        de = Path(self.cfg.data_extracted_dir)
        txa_p = de / it.text()
        out_dir = get_txa_out_dir(de, it.text())

        def job(log):
            msg = extract_txa(Path(self.cfg.shindatautil_exe), txa_p, out_dir)
            if msg:
                log(msg)
            return str(out_dir)

        self._run_bg(job, on_ok=lambda _: self._on_txa_selected(it))

    def action_txa_encode(self) -> None:
        it = self.lst_txa.currentItem()
        if not it:
            return
        de = Path(self.cfg.data_extracted_dir)
        out_dir = get_txa_out_dir(de, it.text())
        out_txa = Path(self.cfg.work_dir) / it.text()

        def job(log):
            msg = encode_txa(Path(self.cfg.shindatautil_exe), out_dir, out_txa)
            if msg:
                log(msg)
            return str(out_txa)

        self._run_bg(job, on_ok=lambda p: QMessageBox.information(self, tr(self.lang, "msg_done"), f"Repacked:\n{p}"))

    def action_txa_open_folder(self) -> None:
        it = self.lst_txa.currentItem()
        if not it:
            return
        out_dir = get_txa_out_dir(Path(self.cfg.data_extracted_dir), it.text())
        self._open_path(out_dir)

    # -------------------- ExeFS Actions --------------------
    def action_exefs_extract(self) -> None:
        exefs_dir = Path(self.cfg.exefs_dir)
        nso = exefs_dir / "main"
        elf = exefs_dir / "main.elf"
        if not nso.exists():
            QMessageBox.warning(self, tr(self.lang, "msg_error"), f"Not found: {nso}")
            return
        msg = convert_nso_to_elf(Path(self.cfg.nx2elf_exe), nso, elf)
        self._append_log(msg)
        self.action_exefs_scan()

    def action_exefs_scan(self) -> None:
        elf = Path(self.cfg.exefs_dir) / "main.elf"
        if not elf.exists():
            return
        self.elf_entries = scan_elf_ui_strings(elf, include_all_jp=True)
        self.tbl_exefs.blockSignals(True)
        self.tbl_exefs.setRowCount(len(self.elf_entries))
        for r, e in enumerate(self.elf_entries):
            it_off = QTableWidgetItem(f"0x{e.offset:x}")
            it_orig = QTableWidgetItem(e.original_or_current)
            it_new = QTableWidgetItem(e.new_text)
            used = len(e.new_text.encode("utf-8"))
            it_bytes = QTableWidgetItem(f"{used} / {e.max_bytes}")
            it_note = QTableWidgetItem(e.note)
            for it in (it_off, it_orig, it_bytes, it_note):
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tbl_exefs.setItem(r, 0, it_off)
            self.tbl_exefs.setItem(r, 1, it_orig)
            self.tbl_exefs.setItem(r, 2, it_new)
            self.tbl_exefs.setItem(r, 3, it_bytes)
            self.tbl_exefs.setItem(r, 4, it_note)
        self.tbl_exefs.blockSignals(False)

    def _on_exefs_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != 2:
            return
        r = item.row()
        if 0 <= r < len(self.elf_entries):
            e = self.elf_entries[r]
            e.new_text = item.text()
            used = len(e.new_text.encode("utf-8"))
            it_b = self.tbl_exefs.item(r, 3)
            if it_b:
                self.tbl_exefs.blockSignals(True)
                it_b.setText(f"{used} / {e.max_bytes}")
                it_b.setForeground(QBrush(QColor(220, 40, 40) if used > e.max_bytes else QColor(20, 140, 40)))
                self.tbl_exefs.blockSignals(False)

    def action_exefs_build(self) -> None:
        elf = Path(self.cfg.exefs_dir) / "main.elf"
        if not elf.exists():
            QMessageBox.warning(self, tr(self.lang, "msg_error"), f"Not found: {elf}")
            return
        patched_elf = Path(self.cfg.work_dir) / "main_patched.elf"
        out_nso = Path(self.cfg.output_mod_dir) / "exefs" / "main"
        logs = patch_elf_strings(elf, patched_elf, self.elf_entries)
        for l in logs:
            self._append_log(f"[ExeFS] {l}")
        res = convert_elf_to_nso(Path(self.cfg.elf2nso_exe), patched_elf, out_nso)
        if res:
            self._append_log(res)
        QMessageBox.information(self, tr(self.lang, "msg_done"), f"Built ExeFS:\n{out_nso}")

    # -------------------- patch.rom Manager Actions --------------------
    def _browse_rom_source(self) -> None:
        start_dir = self.txt_rom_src.text().strip() or self.cfg.workspace_root
        fp, _ = QFileDialog.getOpenFileName(self, "Select .rom file", start_dir, "Shin ROM (*.rom);;All Files (*.*)")
        if fp:
            self.txt_rom_src.setText(fp)

    def _browse_rom_save(self) -> None:
        fp, _ = QFileDialog.getSaveFileName(self, "Save patch.rom", self.txt_rom_out.text(), "Shin ROM (*.rom)")
        if fp:
            self.txt_rom_out.setText(fp)

    def _refresh_rom_workspace(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        items = list_workspace_files(ws)
        self.tbl_rom_ws.setRowCount(len(items))
        for r, it in enumerate(items):
            it_p = QTableWidgetItem(it.rel_path)
            it_s = QTableWidgetItem(f"{it.size_bytes:,} B")
            it_w = QTableWidgetItem(it.warning or "OK")
            for cell in (it_p, it_s, it_w):
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if it.warning:
                it_w.setForeground(QBrush(QColor(210, 120, 20)))
            else:
                it_w.setForeground(QBrush(QColor(20, 150, 60)))
            self.tbl_rom_ws.setItem(r, 0, it_p)
            self.tbl_rom_ws.setItem(r, 1, it_s)
            self.tbl_rom_ws.setItem(r, 2, it_w)

    def action_rom_extract(self) -> None:
        raw_src = self.txt_rom_src.text().strip()
        if not raw_src:
            QMessageBox.warning(
                self,
                tr(self.lang, "msg_error"),
                "Pilih file .rom terlebih dahulu pada kolom 'Source .rom' (klik tombol '...')."
                if self.lang == "id"
                else "Please select a .rom file first in 'Source .rom' (click '...').",
            )
            return
        src = Path(raw_src)
        ws = Path(self.txt_rom_ws.text().strip())
        if not src.exists() or not src.is_file():
            QMessageBox.warning(self, tr(self.lang, "msg_error"), f"File .rom tidak ditemukan / not found:\n{src}")
            return

        def job(log):
            extract_rom_archive(Path(self.cfg.shin_tl_exe), src, ws, clean_first=True, log=log)
            return str(ws)

        self._run_bg(job, on_ok=lambda p: (self._refresh_rom_workspace(), QMessageBox.information(self, tr(self.lang, "msg_done"), f"Extracted to:\n{p}")))

    def action_rom_info(self) -> None:
        raw_src = self.txt_rom_src.text().strip()
        if not raw_src:
            QMessageBox.warning(
                self,
                tr(self.lang, "msg_error"),
                "Pilih file .rom terlebih dahulu pada kolom 'Source .rom'."
                if self.lang == "id"
                else "Please select a .rom file first in 'Source .rom'.",
            )
            return
        src = Path(raw_src)
        if not src.exists() or not src.is_file():
            QMessageBox.warning(self, tr(self.lang, "msg_error"), f"File .rom tidak ditemukan / not found:\n{src}")
            return
        info = get_rom_info(Path(self.cfg.shin_tl_exe), src)
        self.txt_rom_log.append(info)

    def action_rom_inject_file(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        files, _ = QFileDialog.getOpenFileNames(self, "Select File(s) to Insert/Overwrite", self.cfg.work_dir)
        if not files:
            return
        for fp_str in files:
            src = Path(fp_str)
            suggested = find_matching_rel_path(ws, src.name)
            rel, ok = QInputDialog.getText(
                self,
                "Target Relative Path",
                f"Path inside patch.rom for '{src.name}' (e.g. main.snr, bgmmode.txa, movie/op.mp4):",
                text=suggested,
            )
            if not ok or not rel.strip():
                continue
            dst = inject_file_into_workspace(ws, src, rel.strip())
            self.txt_rom_log.append(f"Injected: {src.name} -> {dst.relative_to(ws).as_posix()}")
        self._refresh_rom_workspace()

    def action_rom_inject_work(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        work_dir = Path(self.cfg.work_dir)
        candidates = []
        if (work_dir / "main.snr").exists():
            candidates.append(work_dir / "main.snr")
        candidates.extend(sorted(work_dir.glob("*.txa")))
        if not candidates:
            QMessageBox.information(self, tr(self.lang, "msg_done"), "No built main.snr or *.txa found in work/ yet.")
            return
        for src in candidates:
            dst = inject_file_into_workspace(ws, src)
            self.txt_rom_log.append(f"Merged built file -> {dst.relative_to(ws).as_posix()}")
        self._refresh_rom_workspace()

    def action_rom_clean_junk(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        removed = clean_junk_files(ws)
        self.txt_rom_log.append(f"Cleaned {len(removed)} junk file(s): {removed}")
        self._refresh_rom_workspace()

    def action_rom_delete_selected(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        rows = sorted({idx.row() for idx in self.tbl_rom_ws.selectedIndexes()}, reverse=True)
        for r in rows:
            rel = self.tbl_rom_ws.item(r, 0).text()
            target = ws / rel
            if target.exists():
                target.unlink()
                self.txt_rom_log.append(f"Removed: {rel}")
        self._refresh_rom_workspace()

    def action_rom_repack(self) -> None:
        ws = Path(self.txt_rom_ws.text().strip())
        out_rom = Path(self.txt_rom_out.text().strip())

        def job(log):
            pack_workspace_to_rom(
                Path(self.cfg.shin_tl_exe),
                ws,
                out_rom,
                rom_version="dc4",
                log=log,
            )
            return str(out_rom)

        self._run_bg(job, on_ok=lambda p: QMessageBox.information(self, tr(self.lang, "msg_done"), f"Repacked patch.rom:\n{p}"))

    # -------------------- Full Patch Builder --------------------
    def action_build_all(self) -> None:
        self.action_save_scenario_csv()
        self.action_save_bgm_csv()
        include_snr = self.chk_include_snr.isChecked()
        use_story = self.chk_story_csv.isChecked()
        use_sec72 = self.chk_sec72.isChecked()
        use_sec48 = self.chk_sec48.isChecked()
        no_lint = self.chk_no_lint.isChecked()
        build_exefs = self.chk_build_exefs.isChecked()

        selected_txas: List[str] = []
        for i in range(self.lst_builder_txa.count()):
            it = self.lst_builder_txa.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                selected_txas.append(it.text())

        font_family = self.txt_bgm_font.text().strip() or "Yu Gothic UI"
        font_size = self.spn_bgm_size.value()
        stroke = self.spn_bgm_stroke.value()
        bgm_entries = list(self.bgm_entries)
        elf_entries = list(self.elf_entries)

        def job(log):
            if "bgmmode" in selected_txas and bgm_entries:
                bgmmode_dir = Path(self.cfg.data_extracted_dir) / "bgmmode_txa_out"
                if (bgmmode_dir / "index.txt").exists():
                    generate_all_bgm_sprites(
                        bgm_entries,
                        bgmmode_dir,
                        font_family=font_family,
                        font_size_px=font_size,
                        stroke_width=stroke,
                    )
                    log("Regenerated BGM title sprites in bgmmode_txa_out")

            snr_kwargs = {
                "story_csv": Path(self.cfg.story_csv) if use_story else None,
                "scenario_csv": self._scenario_csv_path if use_sec72 else None,
                "bgm_csv": self._bgm_csv_path if use_sec48 else None,
                "no_lint": no_lint,
            }
            out_rom = stage_and_pack_patch(
                self.cfg,
                include_snr=include_snr,
                txa_dirs_to_pack=selected_txas,
                snr_build_kwargs=snr_kwargs,
                log=log,
            )

            if build_exefs:
                elf = Path(self.cfg.exefs_dir) / "main.elf"
                if elf.exists() and elf_entries:
                    patched_elf = Path(self.cfg.work_dir) / "main_patched.elf"
                    out_nso = Path(self.cfg.output_mod_dir) / "exefs" / "main"
                    logs = patch_elf_strings(elf, patched_elf, elf_entries)
                    for l in logs:
                        log(f"[ExeFS] {l}")
                    convert_elf_to_nso(Path(self.cfg.elf2nso_exe), patched_elf, out_nso)
                    log(f"Built ExeFS: {out_nso}")
            return str(out_rom)

        self.tabs.setCurrentWidget(self.tab_builder)
        self._run_bg(job, on_ok=lambda p: QMessageBox.information(self, tr(self.lang, "msg_done"), f"Mod built successfully!\n{p}"))

    # -------------------- Paths Setup --------------------
    def action_auto_detect_paths(self) -> None:
        ws_text = self._path_edits["workspace_root"].text().strip()
        base = Path(ws_text) if ws_text and Path(ws_text).exists() else None
        detected = auto_detect_paths(base_root=base)
        for k, val in detected.items():
            if k in self._path_edits:
                self._path_edits[k].setText(val)
        self.action_save_config()

    def action_extract_datarom(self) -> None:
        default_rom = Path(self._path_edits["workspace_root"].text().strip()) / "data.rom"
        rom_fp, _ = QFileDialog.getOpenFileName(self, "Select data.rom", str(default_rom), "Shin ROM (*.rom)")
        if not rom_fp:
            return
        out_dir = Path(self._path_edits["data_extracted_dir"].text().strip())
        shin_tl = Path(self._path_edits["shin_tl_exe"].text().strip())
        if not shin_tl.exists():
            QMessageBox.warning(self, tr(self.lang, "msg_error"), f"shin-tl.exe not found: {shin_tl}")
            return

        def job(log):
            out_dir.mkdir(parents=True, exist_ok=True)
            cmd = [str(shin_tl), "rom", "extract", rom_fp, str(out_dir)]
            log(f"> {' '.join(cmd)}")
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.stdout:
                log(proc.stdout.strip())
            if proc.stderr:
                log(proc.stderr.strip())
            if proc.returncode != 0:
                raise RuntimeError(f"rom extract failed ({proc.returncode})")
            return str(out_dir)

        self._run_bg(job, on_ok=lambda p: (self._initial_load(), QMessageBox.information(self, tr(self.lang, "msg_done"), f"Extracted to:\n{p}")))

    def action_save_config(self) -> None:
        for k, edit in self._path_edits.items():
            setattr(self.cfg, k, edit.text().strip())
        self.cfg.save()
        self._scenario_csv_path = Path(self.cfg.work_dir) / "scenario_titles.csv"
        self._bgm_csv_path = Path(self.cfg.work_dir) / "bgm_titles.csv"
        self._initial_load()
        self.statusBar().showMessage(tr(self.lang, "msg_saved"))


def launch_gui() -> int:
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()
