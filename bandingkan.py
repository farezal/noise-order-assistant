"""Jalankan parser aturan dan parser LLM pada data yang sama, lalu buat tabel Markdown.

Dipakai untuk uji buta (Tahap 4). Hasil mencantumkan sidik jari kode (hash file parser,
versi prompt, model) supaya terbukti versi mana yang diuji.

Contoh:
    python bandingkan.py data/uji_buta.txt data/kunci_uji_buta.csv
    python bandingkan.py data/uji_buta.txt data/kunci_uji_buta.csv --simpan hasil_uji_buta.md
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from evaluate import FIELD, baca_kunci, evaluasi
from main import ambil_parser, baca_teks
from src.logic import rupiah, tafsirkan_semua

AKAR = Path(__file__).resolve().parent
FILE_SIDIK = ["src/parser_rules.py", "src/parser_llm.py", "src/logic.py", "src/config.py"]


def sidik_jari() -> dict:
    hasil = {f: hashlib.sha256((AKAR / f).read_bytes()).hexdigest()[:12] for f in FILE_SIDIK}
    try:
        hasil["git"] = subprocess.run(
            ["git", "-C", str(AKAR), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip() or "tidak diketahui"
    except (OSError, subprocess.SubprocessError):
        hasil["git"] = "git tidak tersedia"
    from src.parser_llm import PROMPT_VERSI
    hasil["prompt"] = PROMPT_VERSI
    hasil["model_llm"] = os.environ.get("LLM_MODEL", "(LLM_MODEL kosong)")
    return hasil


def jalankan(nama_parser: str, teks: str, kunci: list[dict]) -> dict:
    mulai = time.perf_counter()
    try:
        fakta = ambil_parser(nama_parser)(teks)
    except RuntimeError as e:
        return {"error": str(e)}
    h = evaluasi(tafsirkan_semua(fakta), kunci)
    h["detik"] = time.perf_counter() - mulai
    return h


def _sel(h: dict, isi) -> str:
    return "error" if "error" in h else isi(h)


def tabel(hasil: dict[str, dict], n: int) -> str:
    def pecahan(a, b):
        return f"{a}/{b} ({a / b:.0%})" if b else f"{a}/{b}"

    nama = list(hasil)
    baris = ["| Metrik | " + " | ".join(nama) + " |", "| --- |" + " --- |" * len(nama)]

    def tambah(label, isi):
        baris.append(f"| {label} | " + " | ".join(_sel(hasil[p], isi) for p in nama) + " |")

    tambah("Akurasi per pesanan", lambda h: pecahan(h["pesanan_benar"], n))
    for f in FIELD:
        tambah(f, lambda h, f=f: pecahan(h["akurasi_field"][f], n))
    tambah("Rekap produksi cocok", lambda h: "ya" if h["produksi_cocok"] else "tidak")
    tambah("Total sisa tagihan", lambda h: f"{rupiah(h['sisa_hasil'])} (kunci {rupiah(h['sisa_kunci'])})")
    tambah("Kesalahan catat terdeteksi",
           lambda h: pecahan(h["salah_catat_terdeteksi"], h["salah_catat_total"]))
    tambah("Alarm palsu", lambda h: f"{h['alarm_palsu']} dari {h['baris_benar_total']}")
    tambah("Waktu", lambda h: f"{h['detik']:.1f} dtk")
    return "\n".join(baris)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bandingkan parser aturan vs LLM")
    ap.add_argument("rekap")
    ap.add_argument("kunci")
    ap.add_argument("--hanya-rules", action="store_true", help="lewati parser LLM")
    ap.add_argument("--simpan", metavar="FILE", help="simpan laporan Markdown")
    args = ap.parse_args(argv)
    for aliran in (sys.stdout, sys.stderr):
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(encoding="utf-8")

    teks = baca_teks(args.rekap)
    kunci = baca_kunci(args.kunci)
    parser = ["rules"] if args.hanya_rules else ["rules", "llm"]
    hasil = {p: jalankan(p, teks, kunci) for p in parser}

    sidik = sidik_jari()
    keluaran = [
        f"## Perbandingan parser: {args.rekap} ({len(kunci)} pesanan) - {date.today().isoformat()}",
        "",
        tabel(hasil, len(kunci)),
        "",
        "Sidik jari kode: " + ", ".join(f"{k}={v}" for k, v in sidik.items()),
    ]
    for p, h in hasil.items():
        if "error" in h:
            keluaran.append(f"\nParser {p} gagal: {h['error']}")
        elif h["selisih"]:
            keluaran.append(f"\nSelisih parser {p}:")
            keluaran += [f"- no {s['no']} {s['field']}: hasil={s['hasil']!r}, kunci={s['kunci']!r}"
                         for s in h["selisih"]]
    laporan = "\n".join(keluaran)
    print(laporan)
    if args.simpan:
        Path(args.simpan).write_text(laporan + "\n", encoding="utf-8")
        print(f"\nLaporan disimpan: {args.simpan}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
