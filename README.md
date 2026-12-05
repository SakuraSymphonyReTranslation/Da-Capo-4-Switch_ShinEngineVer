<div align="center">

# D.C.4 \~Da Capo 4\~ Shin Engine Tool (Switch)

[🇮🇩 Bahasa Indonesia](README.md) · [🇬🇧 English](README_en.md)

![Release](https://img.shields.io/github/v/release/SakuraSymphonyReTranslation/Da-Capo-4-Switch_ShinEngineVer?label=release&color=e05d44)
![Engine](https://img.shields.io/badge/engine-Shin%20Engine%20(Switch)-7c5cdb)
![Game](https://img.shields.io/badge/game-Da%20Capo%204%20(D.C.4)-f08ab8)
![TID](https://img.shields.io/badge/TID-0100D8500EE14000-708090)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Switch%20%7C%20Emulator-555555)
![Docs](https://img.shields.io/badge/docs-ID%20%7C%20EN-4c1)
![License](https://img.shields.io/badge/license-non--komersial-fe7d37)

**Alat terjemahan & patch builder (GUI + CLI) khusus untuk *Da Capo 4 (D.C.4)* versi Nintendo Switch yang berjalan di Shin Engine.**

</div>

---

## Kenapa Tool Ini Dibuat?

Berbeda dengan *Da Capo 4 Fortunate Departures (D.C.4 FD)* atau *Da Capo III Plus Story* yang memakai **NeXAS Engine**, ***D.C.4* versi Nintendo Switch memakai Shin Engine** (Entergram/Circus). Struktur datanya sangat berbeda:

| Bagian Game | Lokasi Asli | Bentuk Data |
| :--- | :--- | :--- |
| **Dialog, Pilihan, SaveInfo** | `main.snr` (bytecode) | Diekspor/injeksi lewat `main.csv` |
| **Judul Scenario Mode** | `main.snr` (**Header Section 72**) | 468 entri Shift-JIS *(tidak diekstrak `shin-tl` standar!)* |
| **Judul Music / BGM Mode** | `bgmmode.txa` (`title0/1_normal & playing.png`) | **Sprite gambar PNG** `640×2048` (64px per baris) |
| **UI Tombol & Menu** | `eventmode.txa`, `bgmmode.txa`, `title.txa`, dll. | Arsip tekstur `.txa` |
| **Teks `達成率:` / `Progres:` & Dialog Sistem** | `exefs/main` (`NSO0` ↔ `ELF`) | String UTF-8 hardcoded dengan batas byte tetap |

Tool ini menyatukan semuanya ke dalam satu antarmuka GUI (mendukung **Bahasa Indonesia** & **English**) hingga menjadi folder mod siap pasang (`romfs/patch.rom` + `exefs/main`).

---

## Fitur Utama

- **Editor Judul Scenario Mode (`main.snr` Section 72):** Edit 468 judul skenario langsung di tabel atau ekspor/impor CSV. Saat di-build, tool ini memakai patch `--header-file` pada `shin-tl` agar semua *jump offset* bytecode dihitung ulang otomatis tanpa merusak game.
- **Editor & Auto-Generator Sprite BGM (`bgmmode.txa`):** Cukup ketik terjemahan judul lagu (`???` + track `001`–`042`), lihat *live preview* kapsul **Normal (biru)** & **Playing (oranye)**, lalu klik 1 tombol untuk me-render ulang `title0_normal.png`, `title0_playing.png`, `title1_normal.png`, `title1_playing.png` dan repack `bgmmode.txa`.
- **Pengelola Script Cerita (`main.csv` ↔ `main.snr`):** Ekspor `main.snr` ke `main.csv` (otomatis dilengkapi **UTF-8 BOM** agar tidak berantakan saat dibuka langsung di Microsoft Excel) dan gabungkan kembali bersama Section 72.
- **UI Texture Manager (`.txa`):** Ekstrak, lihat preview gambar PNG dengan latar transparan, dan repack kembali arsip `.txa` (`eventmode.txa`, `title.txa`, `config.txa`, dll.).
- **ExeFS Patcher (`main` NSO ↔ ELF):** Scan & edit teks UI hardcoded (seperti `達成率:` → `Progres:`) dengan indikator batas byte UTF-8 real-time + konversi otomatis ke format `NSO0` Nintendo Switch.
- **1-Click Build Patch:** Menghasilkan `output_mod/romfs/patch.rom` (`ROM2` / `dc4`) dan `output_mod/exefs/main` siap salin ke Switch atau Emulator.
- **Kelola `patch.rom` (Extract / Sisip / Repack):** Ekstrak `patch.rom` yang sudah ada (mis. berisi `movie/` atau `.txa`), sisipkan/timpa file baru tanpa merusak struktur foldernya, validasi file sampah, lalu repack kembali ke `ROM2` (`dc4`). *(Lihat panduan lengkap di bagian [Kelola `patch.rom`](#kelola-patchrom-ekstrak-sisipkan--timpa-file--repack-rapi)).*
- **Path Portabel (Aman di PC Lain):** Saat dibuka di PC/laptop berbeda, konfigurasi path otomatis mendeteksi folder kerja saat ini, folder `tools/`, `%APPDATA%\eden\dump\0100D8500EE14000\romfs`, atau bisa diatur lewat tombol **Deteksi Otomatis Path** & **Pilih...** di tab **Pengaturan Path**.

---

## Persiapan & Instalasi

1. **Install Python 3.10+** dan library `PyQt6`:
   ```bash
   pip install -r requirements.txt
   ```
2. **Siapkan Tool Pendukung Eksternal** (letakkan di folder `tools/` di dalam repo ini, atau arahkan path-nya di tab **Pengaturan Path**):
   - **`shin-tl.exe`** dari [DCNick3/shin-translation-tools](https://github.com/DCNick3/shin-translation-tools) yang sudah diberi patch [patches/shin-tl-header-file.patch](patches/shin-tl-header-file.patch) *(wajib agar `--header-file` aktif untuk Judul Scenario Mode)*.
     ```bash
     git clone https://github.com/DCNick3/shin-translation-tools.git
     cd shin-translation-tools
     git apply ../patches/shin-tl-header-file.patch
     cargo build --release -p shin-tl
     ```
   - **`ShinDataUtil.exe`** (.NET 8) dari [DCNick3/ShinDataUtil](https://github.com/DCNick3/ShinDataUtil) untuk ekstrak/repack arsip `.txa`.
   - **`nx2elf.exe`** (opsional, hanya dibutuhkan saat mengekstrak `exefs/main` NSO menjadi `main.elf` pertama kali).
3. **Siapkan Dump Game D.C.4 Switch (`TID: 0100D8500EE14000`):**
   - `romfs/data.rom` (atau folder `data_extracted/` jika sudah diekstrak).
   - `exefs/main` (jika ingin menerjemahkan `達成率:` / `Progres:` dan dialog sistem).

---

## Alur Pemakaian Lengkap (Dari Awal Sampai Jadi Patch Switch)

### Langkah 1 — Jalankan Aplikasi & Atur Path
- Jalankan `run_gui.bat` atau `python main.py`.
- Buka tab **Pengaturan Path** → klik **Deteksi Otomatis Path** (atau pilih manual folder `data_extracted/`, `shin-tl.exe`, `ShinDataUtil.exe`, `exefs/`), lalu klik **Simpan Konfigurasi**.
- Jika Anda baru punya `data.rom` mentah, klik tombol **Ekstrak data.rom...** untuk membongkar isi `data.rom` ke folder `data_extracted/`.

### Langkah 2 — Terjemahkan Script Cerita (Opsional / Utama)
- Buka tab **Script Cerita (SNR/CSV)** → klik **Ekspor main.snr -> CSV (shin-tl)** untuk menghasilkan `main.csv`.
- Terjemahkan kolom `translated` pada `main.csv` (pakai Excel / LibreOffice / editor CSV; jangan ubah kolom `index` dan `s`).

### Langkah 3 — Terjemahkan Judul Scenario Mode
- Buka tab **Judul Scenario Mode** → klik **Muat dari main.snr** (jika tabel belum terisi).
- Isi kolom **Terjemahan** untuk ke-468 judul skenario, lalu klik **Simpan Perubahan CSV** (tersimpan di `work/scenario_titles.csv`).

### Langkah 4 — Terjemahkan Judul Music / BGM
- Buka tab **Judul Music / BGM** → klik **Muat dari main.snr**.
- Isi kolom **Terjemahan** untuk baris `???` dan track `001`–`042`.
- Atur jenis font, ukuran, dan tebal outline jika perlu sambil melihat preview kapsul **Normal** / **Playing**.
- Klik **Generate PNG & Repack bgmmode.txa**.

### Langkah 5 — Terjemahkan Tekstur UI Lainnya (`.txa`)
- Buka tab **Tekstur UI (.txa)** → pilih arsip seperti `eventmode.txa` (`help_eventmode.png`), `bgmmode.txa` (`help_bgmmode.png`), `title.txa` (`menu_normal.png`), `config.txa`, `saveload.txa`, dll.
- Klik **Ekstrak .txa ke Folder** → **Buka Folder** → edit gambar PNG di Photoshop/GIMP/Paint.NET tanpa mengubah dimensi PNG aslinya.
- Klik **Repack Folder -> .txa** (atau biarkan Build Patch me-repack otomatis saat langkah final).

### Langkah 6 — Terjemahkan Teks ExeFS (`Progres:` & Dialog Sistem)
- Buka tab **ExeFS (main ELF/NSO)** → klik **Ekstrak main NSO -> ELF** (jika belum ada `main.elf`) → klik **Scan String UI ELF**.
- Edit teks seperti `達成率:` → `Progres:` pada kolom **Terjemahan** sambil memperhatikan kolom **Byte (Baru / Maks)** agar berwarna hijau (tidak melebihi batas byte asli).

### Langkah 7 — Build Jadi `patch.rom` & `exefs/main`
- Buka tab **Build Patch (ROM & Mod)**:
  - Centang **Sertakan main.snr**, **Terapkan main.csv**, **Terapkan Judul Scenario (Section 72)**, dan **Terapkan Metadata BGM (Section 48)**.
  - Centang arsip `.txa` mana saja yang sudah Anda ubah (mis. `eventmode`, `bgmmode`, `title`).
  - Centang **Sekalian build exefs/main** jika Anda mengedit string ExeFS.
- Klik **Build patch.rom + Mod Output**.
- Hasil akhir akan tersimpan di folder `output_mod/`:
  ```text
  output_mod/
  ├── exefs/
  │   └── main
  └── romfs/
      └── patch.rom
  ```

---

## Kelola `patch.rom`: Ekstrak, Sisipkan / Timpa File, & Repack Rapi

Jika Anda sudah punya file `patch.rom` jadi (misalnya berisi video `movie/` Opening Indonesia + `.txa` UI) dan hanya ingin **mengekstrak**, **menyisipkan / menimpa** file tertentu (seperti `main.snr` atau `bgmmode.txa` baru), lalu **mengepack ulang** tanpa merusak isinya:

1. Buka tab **Kelola patch.rom (Extract/Sisip)**.
2. Klik tombol **`...`** di sebelah kanan **`Source .rom:`**, lalu pilih file `patch.rom` (atau `data.rom`) yang ingin dibongkar *(kolom ini sengaja dikosongkan di awal agar tidak salah mengekstrak file; Anda juga bisa klik **Cek Info ROM** untuk melihat jumlah file & versi ROM-nya)*.
3. Klik **Ekstrak patch.rom -> Workspace**. Seluruh isi dan subfoldernya akan dibongkar rapi ke `work/patch_workspace/` dan langsung tampil di tabel.
4. Untuk menyisipkan / menimpa file:
   - Klik **Sisipkan Hasil Build (work/)** untuk otomatis menimpa `main.snr` & `*.txa` hasil terjemahan terbaru Anda ke posisi path yang sesuai di `patch_workspace/`.
   - Atau klik **Sisipkan / Timpa File...** untuk memilih file eksternal apa saja (mis. `movie/...`, `picture/...`, `eventmode.txa`). Tool otomatis mendeteksi path relatif yang sama di dalam `patch_workspace/` (atau Anda bisa mengetik path tujuannya).
5. Jika ada file yang ingin dibuang, pilih barisnya lalu klik **Hapus Terpilih**, atau klik **Bersihkan File Sampah** jika ada file sementara (`.bak`, `.csv`, `Thumbs.db`), lalu klik **Repack Workspace -> patch.rom**.

### Aturan Penting Agar Struktur `patch.rom` Tidak Rusak / Rapi
- **Jangan membungkus folder root:** Di dalam folder yang di-repack (`patch_workspace/`), file seperti `main.snr`, `eventmode.txa`, `bgmmode.txa`, dan folder `movie/` harus berada **langsung di root** (`patch_workspace/main.snr`), bukan `patch_workspace/patch_extracted/main.snr`.
- **Wajib pakai versi ROM `dc4` (`ROM2`):** D.C.4 Switch memakai container `ROM2` (`--rom-version dc4`, menghasilkan `Rom2V1_1`; atau `rom2-v1-0` untuk varian `Rom2V1_0`). Jangan memakai `rom1-v2-1` milik PS Vita. Tab Kelola `patch.rom` dan Build Patch sudah menguncinya ke `dc4`.
- **Samakan persis nama file & subfolder dengan `data.rom`:** Karena `patch.rom` bertindak sebagai *overlay* di atas `data.rom`, nama file dan huruf besar/kecilnya (`main.snr`, `movie/...`, `bgmmode.txa`) harus persis sama agar game menimpa aset aslinya.
- **Jangan sertakan file non-game / folder ekstrak mentah:** Pastikan tidak ada folder `*_txa_out/`, `*.csv`, atau `.bak` tertinggal di `patch_workspace/` sebelum klik Repack.
- **Isi `patch.rom` cukup file yang diubah saja:** Anda tidak perlu memasukkan seluruh file `data.rom` (3,6 GB) ke dalam `patch.rom`.

---

## Cara Memasang Patch ke Nintendo Switch & Emulator

### A. Nintendo Switch (Atmosphère / CFW)
1. Salin isi folder `output_mod/` ke kartu SD Switch Anda dengan struktur **Title ID `0100D8500EE14000`**:
   ```text
   sdmc:/atmosphere/contents/0100D8500EE14000/
   ├── exefs/
   │   └── main
   └── romfs/
       └── patch.rom
   ```
2. Pastikan Anda **tidak** mengaktifkan mod lama yang bentrok, lalu jalankan *D.C.4* dari Home Menu Switch.

### B. Emulator Switch (Eden / Ryujinx / Yuzu / Suyu)
- **Eden / Yuzu / Suyu:**
  1. Klik kanan game **D.C.4** di daftar game → **Open Mod Data Location** (atau buka folder `load/0100D8500EE14000/`).
  2. Buat folder baru misalnya `DC4_Patch_ID`, lalu salin folder `exefs/` dan `romfs/` dari `output_mod/` ke dalamnya:
     ```text
     .../load/0100D8500EE14000/DC4_Patch_ID/
     ├── exefs/
     │   └── main
     └── romfs/
         └── patch.rom
     ```
  3. Buka **Properties** game → pastikan mod `DC4_Patch_ID` dalam keadaan tercentang.
- **Ryujinx:**
  1. Klik kanan game **D.C.4** → **Open Mods Directory**.
  2. Buat folder `DC4_Patch_ID` dan salin `exefs/` serta `romfs/` ke dalamnya.

---

## Penggunaan CLI (Opsional)

Selain GUI, Anda bisa menjalankan perintah CLI lewat `main.py`:

```bash
# Ekspor daftar judul Scenario Mode & BGM ke CSV
python main.py export-scenario
python main.py export-bgm

# Generate 4 sprite PNG BGM Mode
python main.py gen-bgm-png --csv work/bgm_titles.csv --out-dir ../data_extracted/bgmmode_txa_out

# Build main.snr (gabung story CSV + Judul Scenario + Metadata BGM)
python main.py build-snr --story-csv ../data_extracted/main.csv --scenario-csv work/scenario_titles.csv --bgm-csv work/bgm_titles.csv --out work/main.snr

# Pack patch.rom mod
python main.py pack-patch --txa eventmode bgmmode title

# Ekstrak, sisipkan file, cek info, dan repack patch.rom yang sudah ada
python main.py extract-rom --rom path/to/patch.rom --out-dir work/patch_workspace
python main.py inject-rom --workspace work/patch_workspace --file work/main.snr
python main.py pack-dir --workspace work/patch_workspace --out output_mod/romfs/patch.rom
python main.py rom-info --rom output_mod/romfs/patch.rom
```

---

## Kredit & Lisensi
- Menggunakan [shin-translation-tools](https://github.com/DCNick3/shin-translation-tools) & [ShinDataUtil](https://github.com/DCNick3/ShinDataUtil) oleh **DCNick3** untuk dukungan format Shin Engine.
- Ditujukan khusus untuk proyek terjemahan penggemar (*fan translation*) **non-komersial**.
