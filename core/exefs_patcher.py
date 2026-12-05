from __future__ import annotations

import hashlib
import re
import shutil
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass
class ElfStringEntry:
    offset: int
    max_bytes: int
    original_or_current: str
    new_text: str
    note: str = ""


# Curated important UI/system strings in D.C.4 Switch main.elf
KNOWN_UI_STRINGS: List[Tuple[int, str, str]] = [
    (0x123D15, "達成率:", "Scenario Mode & Music Mode progress label"),
    (0x122CDB, "このセーブデータを使用するためには、アプリケーションをアップデートする必要があります。@rこのままゲームをはじめることもできますが、その場合は現在のセーブデータは削除されます。", "Save version mismatch prompt"),
    (0x12439A, "セーブデータを更新中です。@r電源を切ったり、アプリケーションを終了したりしないでください。", "Saving data notice"),
    (0x1258B3, "セーブデータが壊れているため、ロードできません。@rはじめからゲームを開始します。", "Corrupt save prompt"),
    (0x125DD7, "セーブを行います。よろしいですか？", "Save confirmation"),
    (0x1264BF, "ロードします。よろしいですか？", "Load confirmation"),
    (0x1264ED, "このセーブデータを削除します。よろしいですか？", "Delete save confirmation"),
    (0x126870, "内容は上書きされますが、よろしいですか？", "Overwrite save confirmation"),
    (0x126AE7, "体験版のセーブデータが見つかりました。@r引き継ぎますか？", "Trial save import prompt"),
]

_JP_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9faf]")


def convert_nso_to_elf(nx2elf_exe: Path, nso_path: Path, out_elf: Path) -> str:
    out_elf.parent.mkdir(parents=True, exist_ok=True)
    tmp_nso = out_elf.with_suffix("")
    shutil.copyfile(nso_path, tmp_nso)
    proc = subprocess.run(
        [str(nx2elf_exe), str(tmp_nso)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"nx2elf failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    produced = Path(str(tmp_nso) + ".elf")
    if produced != out_elf and produced.exists():
        shutil.move(str(produced), str(out_elf))
    return proc.stdout.strip()


def _lz4_block_uncompressed(data: bytes) -> bytes:
    """Encodes raw bytes as a valid LZ4 block containing only literals (zero dependencies)."""
    n = len(data)
    if n < 15:
        return bytes([n << 4]) + data
    out = bytearray([0xF0])
    rem = n - 15
    while rem >= 255:
        out.append(255)
        rem -= 255
    out.append(rem)
    out.extend(data)
    return bytes(out)


def _python_elf_to_nso(elf_path: Path, out_nso: Path) -> str:
    elf = elf_path.read_bytes()
    if elf[:4] != b"\x7fELF":
        raise ValueError("Invalid ELF magic")
    e_phoff = struct.unpack_from("<Q", elf, 0x20)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", elf, 0x36)
    loads = []
    for i in range(e_phnum):
        p = e_phoff + i * e_phentsize
        pt, _pf, poff, pv, _pp, pfsz, pmsz, _pal = struct.unpack_from("<IIQQQQQQ", elf, p)
        if pt == 1:
            loads.append((poff, pv, pfsz, pmsz))
    if len(loads) != 3:
        raise ValueError(f"Expected 3 PT_LOAD segments in ELF, found {len(loads)}")

    t_seg = elf[loads[0][0] : loads[0][0] + loads[0][2]]
    r_seg = elf[loads[1][0] : loads[1][0] + loads[1][2]]
    w_seg = elf[loads[2][0] : loads[2][0] + loads[2][2]]

    t_cmp = _lz4_block_uncompressed(t_seg)
    r_cmp = _lz4_block_uncompressed(r_seg)
    w_cmp = _lz4_block_uncompressed(w_seg)

    bss_size = loads[2][3] - loads[2][2]
    t_off = 0x100
    r_off = t_off + len(t_cmp)
    w_off = r_off + len(r_cmp)

    hdr = bytearray(0x100)
    hdr[0:4] = b"NSO0"
    struct.pack_into("<I", hdr, 0x0C, 0x3F)  # LZ4 + SHA256 hashes for .text, .rodata, .data
    struct.pack_into("<IIII", hdr, 0x10, t_off, loads[0][1], len(t_seg), 1)
    struct.pack_into("<IIII", hdr, 0x20, r_off, loads[1][1], len(r_seg), 1)
    struct.pack_into("<IIII", hdr, 0x30, w_off, loads[2][1], len(w_seg), bss_size)
    struct.pack_into("<III", hdr, 0x60, len(t_cmp), len(r_cmp), len(w_cmp))
    hdr[0xA0:0xC0] = hashlib.sha256(t_seg).digest()
    hdr[0xC0:0xE0] = hashlib.sha256(r_seg).digest()
    hdr[0xE0:0x100] = hashlib.sha256(w_seg).digest()

    out_nso.write_bytes(bytes(hdr) + t_cmp + r_cmp + w_cmp)
    return f"Built NSO0 via built-in Python packer ({out_nso.stat().st_size} bytes)"


def convert_elf_to_nso(elf2nso_exe: Path, elf_path: Path, out_nso: Path) -> str:
    out_nso.parent.mkdir(parents=True, exist_ok=True)
    if elf2nso_exe.exists():
        try:
            proc = subprocess.run(
                [str(elf2nso_exe), str(elf_path), str(out_nso)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode == 0 and out_nso.exists():
                return proc.stdout.strip()
        except OSError:
            pass
    return _python_elf_to_nso(elf_path, out_nso)


def read_cstring_at(elf_data: bytes, offset: int) -> Tuple[str, int]:
    end = elf_data.find(b"\x00", offset)
    if end == -1:
        end = len(elf_data)
    # Count trailing NUL padding up to next non-zero byte (in case already patched shorter)
    slot_end = end
    while slot_end < len(elf_data) and elf_data[slot_end] == 0:
        slot_end += 1
    # Reserve at least 1 NUL terminator (the last NUL before next string)
    max_bytes = max(end - offset, slot_end - offset - 1)
    text = elf_data[offset:end].decode("utf-8", errors="replace")
    return text, max_bytes


def scan_elf_ui_strings(elf_path: Path, include_all_jp: bool = True) -> List[ElfStringEntry]:
    data = elf_path.read_bytes()
    entries: Dict[int, ElfStringEntry] = {}

    for off, orig_jp, note in KNOWN_UI_STRINGS:
        cur_txt, detected_max = read_cstring_at(data, off)
        orig_len = len(orig_jp.encode("utf-8"))
        max_b = max(orig_len, detected_max)
        entries[off] = ElfStringEntry(
            offset=off,
            max_bytes=max_b,
            original_or_current=cur_txt,
            new_text=cur_txt,
            note=note,
        )

    if include_all_jp:
        # Scan .rodata region around UI/system strings (0x11f000 .. 0x129000)
        start = 0x11F000
        end = min(len(data), 0x129000)
        pos = start
        while pos < end:
            nul = data.find(b"\x00", pos, end)
            if nul == -1:
                break
            chunk = data[pos:nul]
            if len(chunk) >= 3:
                try:
                    txt = chunk.decode("utf-8")
                    if _JP_RE.search(txt) and pos not in entries:
                        entries[pos] = ElfStringEntry(
                            offset=pos,
                            max_bytes=len(chunk),
                            original_or_current=txt,
                            new_text=txt,
                            note="Detected .rodata string",
                        )
                except UnicodeDecodeError:
                    pass
            pos = nul + 1

    return [entries[k] for k in sorted(entries.keys())]


def patch_elf_strings(src_elf: Path, dst_elf: Path, patches: List[ElfStringEntry]) -> List[str]:
    data = bytearray(src_elf.read_bytes())
    logs: List[str] = []
    for p in patches:
        new_bytes = p.new_text.encode("utf-8")
        if len(new_bytes) > p.max_bytes:
            raise ValueError(
                f"String at 0x{p.offset:x} exceeds max byte limit ({len(new_bytes)} > {p.max_bytes}): {p.new_text!r}"
            )
        cur_txt, _ = read_cstring_at(data, p.offset)
        if p.new_text != cur_txt:
            padded = new_bytes + b"\x00" * (p.max_bytes + 1 - len(new_bytes))
            data[p.offset : p.offset + p.max_bytes + 1] = padded
            logs.append(f"0x{p.offset:x}: {cur_txt!r} -> {p.new_text!r} ({len(new_bytes)}/{p.max_bytes}B)")
    dst_elf.parent.mkdir(parents=True, exist_ok=True)
    dst_elf.write_bytes(data)
    return logs
