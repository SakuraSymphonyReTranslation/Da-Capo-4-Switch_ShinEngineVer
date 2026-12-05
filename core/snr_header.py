from __future__ import annotations

import csv
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# Offset table inside SNR header (DC4 / Shin Engine)
# 0x00: magic b"SNR "
# 0x04: total file size (u32)
# 0x20: commands_offset (u32, 16-byte aligned)
# 0x24..0x4C: section offsets 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76

SEC48_HDR_FIELD = 0x30
SEC52_HDR_FIELD = 0x34
SEC56_HDR_FIELD = 0x38
SEC60_HDR_FIELD = 0x3C
SEC64_HDR_FIELD = 0x40
SEC68_HDR_FIELD = 0x44
SEC72_HDR_FIELD = 0x48
SEC76_HDR_FIELD = 0x4C


@dataclass
class ScenarioTitleEntry:
    index: int
    id_a: int
    id_b: int
    category: int
    original: str
    translated: str = ""


@dataclass
class BgmHeaderEntry:
    index: int
    bgm_id: str
    flag: int
    original: str
    translated: str = ""


def _read_u32(buf: bytes, offset: int) -> int:
    return struct.unpack_from("<I", buf, offset)[0]


def _pad_to(pos: int, align: int) -> int:
    rem = pos % align
    return 0 if rem == 0 else align - rem


def parse_sec72(snr_bytes: bytes) -> Tuple[List[ScenarioTitleEntry], int]:
    off72 = _read_u32(snr_bytes, SEC72_HDR_FIELD)
    if off72 == 0:
        raise ValueError("Section 72 offset is 0 in SNR header")
    count = _read_u32(snr_bytes, off72)
    p = off72 + 4
    entries: List[ScenarioTitleEntry] = []
    for idx in range(count):
        a, b, c, length = struct.unpack_from("<HHHH", snr_bytes, p)
        p += 8
        raw = snr_bytes[p : p + length]
        p += length
        text = raw[:-1].decode("shift_jis", errors="replace")
        entries.append(
            ScenarioTitleEntry(
                index=idx,
                id_a=a,
                id_b=b,
                category=c,
                original=text,
                translated="",
            )
        )
    return entries, p


def parse_sec48(snr_bytes: bytes) -> Tuple[List[BgmHeaderEntry], int]:
    off48 = _read_u32(snr_bytes, SEC48_HDR_FIELD)
    if off48 == 0:
        raise ValueError("Section 48 offset is 0 in SNR header")
    _byte_size, count = struct.unpack_from("<II", snr_bytes, off48)
    p = off48 + 8
    entries: List[BgmHeaderEntry] = []
    for idx in range(count):
        l1 = struct.unpack_from("<H", snr_bytes, p)[0]
        p += 2
        s1 = snr_bytes[p : p + l1 - 1].decode("shift_jis", errors="replace")
        p += l1
        l2 = struct.unpack_from("<H", snr_bytes, p)[0]
        p += 2
        s2 = snr_bytes[p : p + l2 - 1].decode("shift_jis", errors="replace")
        p += l2
        flag = struct.unpack_from("<H", snr_bytes, p)[0]
        p += 2
        entries.append(
            BgmHeaderEntry(
                index=idx,
                bgm_id=s1,
                flag=flag,
                original=s2,
                translated="",
            )
        )
    return entries, p


def export_scenario_titles_csv(snr_path: Path, out_csv: Path) -> List[ScenarioTitleEntry]:
    data = snr_path.read_bytes()
    entries, _ = parse_sec72(data)
    existing: Dict[int, str] = {}
    if out_csv.exists():
        with out_csv.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    existing[int(row["index"])] = row.get("translated", "")
                except Exception:
                    pass
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["index", "id_a", "id_b", "category", "original", "translated"])
        for e in entries:
            tr = existing.get(e.index, e.translated)
            e.translated = tr
            w.writerow([e.index, e.id_a, e.id_b, e.category, e.original, tr])
    return entries


def load_scenario_titles_csv(csv_path: Path) -> List[ScenarioTitleEntry]:
    entries: List[ScenarioTitleEntry] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            entries.append(
                ScenarioTitleEntry(
                    index=int(row["index"]),
                    id_a=int(row["id_a"]),
                    id_b=int(row["id_b"]),
                    category=int(row["category"]),
                    original=row["original"],
                    translated=row.get("translated", ""),
                )
            )
    return entries


def save_scenario_titles_csv(csv_path: Path, entries: List[ScenarioTitleEntry]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["index", "id_a", "id_b", "category", "original", "translated"])
        for e in entries:
            w.writerow([e.index, e.id_a, e.id_b, e.category, e.original, e.translated])


def _encode_sjis_safe(text: str) -> bytes:
    """Encode to Shift-JIS (replacing unsupported chars with '?' if any) + NUL."""
    # Replace common smart quotes/dashes that Shift-JIS lacks
    normalized = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2014", "―")
        .replace("\u2013", "-")
    )
    return normalized.encode("shift_jis", errors="replace") + b"\x00"


def build_patched_snr_header(
    orig_snr_path: Path,
    scenario_translations: Optional[Dict[int, str]] = None,
    bgm_translations: Optional[Dict[int, str]] = None,
) -> Tuple[bytes, int, int]:
    """
    Rebuilds the SNR header up to commands_offset (16-byte aligned), updating Section 48 and/or Section 72.
    Returns (header_bytes, old_commands_offset, new_commands_offset).
    """
    snr = bytearray(orig_snr_path.read_bytes())
    if snr[:4] != b"SNR ":
        raise ValueError("Invalid SNR magic")

    old_cmds_off = _read_u32(snr, 0x20)
    off48 = _read_u32(snr, SEC48_HDR_FIELD)
    off52 = _read_u32(snr, SEC52_HDR_FIELD)
    off72 = _read_u32(snr, SEC72_HDR_FIELD)
    off76 = _read_u32(snr, SEC76_HDR_FIELD)

    if off76 != 0:
        raise ValueError("Unexpected non-zero Section 76 offset in DC4 SNR")

    # Prefix before Section 48 (0x00 .. off48)
    out = bytearray(snr[:off48])

    # 1. Section 48 (BGM table)
    if bgm_translations:
        bgm_entries, _ = parse_sec48(snr)
        sec48_body = bytearray()
        for e in bgm_entries:
            title = bgm_translations.get(e.index, "").strip() or e.original
            b1 = _encode_sjis_safe(e.bgm_id)
            b2 = _encode_sjis_safe(title)
            sec48_body += struct.pack("<H", len(b1)) + b1
            sec48_body += struct.pack("<H", len(b2)) + b2
            sec48_body += struct.pack("<H", e.flag)
        sec48_header = struct.pack("<II", len(sec48_body) + 4, len(bgm_entries))
        new_off48 = len(out)
        out += sec48_header + sec48_body
        out += b"\x00" * _pad_to(len(out), 4)
    else:
        new_off48 = off48
        out += snr[off48:off52]

    # 2. Middle sections 52..68 (raw copy, shifting offsets by delta)
    new_off52 = len(out)
    delta_mid = new_off52 - off52
    out += snr[off52:off72]
    # Ensure 4-byte alignment before sec72
    if len(out) % 4 != 0:
        out += b"\x00" * _pad_to(len(out), 4)

    # Update header fields 0x30..0x44
    struct.pack_into("<I", out, SEC48_HDR_FIELD, new_off48)
    for field in (SEC52_HDR_FIELD, SEC56_HDR_FIELD, SEC60_HDR_FIELD, SEC64_HDR_FIELD, SEC68_HDR_FIELD):
        old_val = _read_u32(snr, field)
        if old_val != 0:
            struct.pack_into("<I", out, field, old_val + delta_mid)

    # 3. Section 72 (Scenario Mode titles)
    new_off72 = len(out)
    struct.pack_into("<I", out, SEC72_HDR_FIELD, new_off72)
    if scenario_translations is not None:
        sc_entries, _ = parse_sec72(snr)
        out += struct.pack("<I", len(sc_entries))
        for e in sc_entries:
            title = scenario_translations.get(e.index, "").strip() or e.original
            raw_str = _encode_sjis_safe(title)
            out += struct.pack("<HHHH", e.id_a, e.id_b, e.category, len(raw_str))
            out += raw_str
    else:
        _, end72 = parse_sec72(snr)
        out += snr[off72:end72]

    # Pad header to 16-byte alignment for commands_offset
    out += b"\x00" * _pad_to(len(out), 16)
    new_cmds_off = len(out)
    struct.pack_into("<I", out, 0x20, new_cmds_off)
    return bytes(out), old_cmds_off, new_cmds_off
