from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen

from core.snr_header import parse_sec48


SPRITE_WIDTH = 640
SPRITE_HEIGHT = 2048
ROW_HEIGHT = 64
TITLE0_ROWS = 32  # row 0 = '???', rows 1..31 = track 001..031
TITLE1_ROWS = 11  # rows 0..10 = track 032..042

# Exact colors sampled from official D.C.4 bgmmode.txa sprites
COLOR_FILL = QColor(255, 255, 255)
COLOR_OUTLINE_NORMAL = QColor(0, 107, 141)
COLOR_OUTLINE_PLAYING = QColor(255, 164, 8)


@dataclass
class BgmTitleEntry:
    row_global: int  # 0..42 (0 = ???, 1..42 = BGM 001..042)
    sheet: str       # "title0" or "title1"
    sheet_row: int   # 0..31 or 0..10
    bgm_id: str      # "---" or "001".."042"
    original: str
    translated: str = ""


def export_bgm_titles_csv(snr_path: Path, out_csv: Path) -> List[BgmTitleEntry]:
    sec48, _ = parse_sec48(snr_path.read_bytes())
    entries: List[BgmTitleEntry] = [
        BgmTitleEntry(
            row_global=0,
            sheet="title0",
            sheet_row=0,
            bgm_id="---",
            original="？？？",
            translated="",
        )
    ]
    # Tracks 001..042 (42 named tracks; indices 0..41 in sec48)
    for idx in range(min(42, len(sec48))):
        e = sec48[idx]
        row_global = idx + 1
        if row_global < TITLE0_ROWS:
            sheet = "title0"
            sheet_row = row_global
        else:
            sheet = "title1"
            sheet_row = row_global - TITLE0_ROWS
        entries.append(
            BgmTitleEntry(
                row_global=row_global,
                sheet=sheet,
                sheet_row=sheet_row,
                bgm_id=e.bgm_id,
                original=e.original,
                translated="",
            )
        )

    existing = {}
    if out_csv.exists():
        with out_csv.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    existing[int(row["row_global"])] = row.get("translated", "")
                except Exception:
                    pass

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_global", "sheet", "sheet_row", "bgm_id", "original", "translated"])
        for e in entries:
            e.translated = existing.get(e.row_global, "")
            w.writerow([e.row_global, e.sheet, e.sheet_row, e.bgm_id, e.original, e.translated])
    return entries


def load_bgm_titles_csv(csv_path: Path) -> List[BgmTitleEntry]:
    entries: List[BgmTitleEntry] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            entries.append(
                BgmTitleEntry(
                    row_global=int(row["row_global"]),
                    sheet=row["sheet"],
                    sheet_row=int(row["sheet_row"]),
                    bgm_id=row["bgm_id"],
                    original=row["original"],
                    translated=row.get("translated", ""),
                )
            )
    return entries


def save_bgm_titles_csv(csv_path: Path, entries: List[BgmTitleEntry]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_global", "sheet", "sheet_row", "bgm_id", "original", "translated"])
        for e in entries:
            w.writerow([e.row_global, e.sheet, e.sheet_row, e.bgm_id, e.original, e.translated])


def render_bgm_row_to_painter(
    painter: QPainter,
    text: str,
    y_top: int,
    outline_color: QColor,
    font_family: str = "Yu Gothic UI",
    font_size_px: int = 33,
    stroke_width: float = 5.5,
    max_text_width: int = 580,
) -> None:
    """Renders a single centered outlined title inside a 640x64 slot."""
    if not text:
        return
    font = QFont(font_family)
    font.setPixelSize(font_size_px)
    font.setBold(True)
    metrics = QFontMetricsF(font)
    text_w = metrics.horizontalAdvance(text)

    scale_x = 1.0
    if text_w > max_text_width and text_w > 0:
        scale_x = max_text_width / text_w

    path = QPainterPath()
    path.addText(0, 0, font, text)
    bounds = path.boundingRect()

    painter.save()
    cx = SPRITE_WIDTH / 2.0
    cy = y_top + ROW_HEIGHT / 2.0
    painter.translate(cx, cy)
    if scale_x < 1.0:
        painter.scale(scale_x, 1.0)
    # Center the glyph bounding box around (0, 0)
    painter.translate(-bounds.center().x(), -bounds.center().y())

    pen = QPen(outline_color, stroke_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(COLOR_FILL)
    painter.drawPath(path)
    painter.restore()


def render_bgm_sheet(
    entries: List[BgmTitleEntry],
    sheet_name: str,
    playing: bool = False,
    font_family: str = "Yu Gothic UI",
    font_size_px: int = 33,
    stroke_width: float = 5.5,
) -> QImage:
    img = QImage(SPRITE_WIDTH, SPRITE_HEIGHT, QImage.Format.Format_RGBA8888)
    img.fill(QColor(0, 0, 0, 0))

    outline = COLOR_OUTLINE_PLAYING if playing else COLOR_OUTLINE_NORMAL
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    for e in entries:
        if e.sheet != sheet_name:
            continue
        text = e.translated.strip() or e.original
        y_top = e.sheet_row * ROW_HEIGHT
        render_bgm_row_to_painter(
            painter,
            text=text,
            y_top=y_top,
            outline_color=outline,
            font_family=font_family,
            font_size_px=font_size_px,
            stroke_width=stroke_width,
        )

    painter.end()
    return img


def generate_all_bgm_sprites(
    entries: List[BgmTitleEntry],
    bgmmode_dir: Path,
    font_family: str = "Yu Gothic UI",
    font_size_px: int = 33,
    stroke_width: float = 5.5,
) -> List[Path]:
    bgmmode_dir.mkdir(parents=True, exist_ok=True)
    outputs: List[Path] = []
    specs: List[Tuple[str, bool, str]] = [
        ("title0", False, "title0_normal.png"),
        ("title0", True, "title0_playing.png"),
        ("title1", False, "title1_normal.png"),
        ("title1", True, "title1_playing.png"),
    ]
    for sheet, playing, filename in specs:
        img = render_bgm_sheet(
            entries,
            sheet_name=sheet,
            playing=playing,
            font_family=font_family,
            font_size_px=font_size_px,
            stroke_width=stroke_width,
        )
        out_path = bgmmode_dir / filename
        img.save(str(out_path), "PNG")
        outputs.append(out_path)
    return outputs
