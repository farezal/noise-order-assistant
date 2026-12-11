"""CLI Noise* Order Assistant.

Contoh:
    python main.py data/rekap_batch1.txt
    python main.py data/rekap_batch1.txt --csv hasil_batch1.csv
    python main.py data/rekap_batch1.txt --parser llm
    python main.py data/rekap_batch1.txt --tagihan-wa --batch "pre-order Noise* first art"
    python main.py data/rekap_batch1.txt --csv-tagihan hasil_tagihan.csv
    python main.py -            # tempel rekap lewat stdin, akhiri dengan Ctrl+D / Ctrl+Z
"""

from __future__ import annotations

import argparse
import sys

from src.logic import tafsirkan_semua
from src.rekap import format_laporan, tulis_csv
from src.tagihan import buat_tagihan, format_tagihan, format_tagihan_ringkas, tulis_csv_tagihan


def baca_teks(path: str) -> str:
    if path == "-":
        # Baca byte mentah lalu decode UTF-8: di Windows, sys.stdin.read() pada pipa
        # memakai code page lokal sehingga emoji bisa rusak. Konsol Windows (PEP 528)
        # juga memberi UTF-8 di sys.stdin.buffer.
        return sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
    with open(path, encoding="utf-8") as f:
        return f.read()


def ambil_parser(nama: str):
    if nama == "rules":
        from src.parser_rules import parse_rekap
        return parse_rekap
    if nama == "llm":
        from src.parser_llm import parse_rekap
        return parse_rekap
    raise ValueError(f"Parser tidak dikenal: {nama}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rekap pesanan pre-order Noise*")
    ap.add_argument("rekap", help="file teks rekap, atau '-' untuk stdin")
    ap.add_argument("--parser", choices=["rules", "llm"], default="rules")
    ap.add_argument("--csv", metavar="FILE", help="simpan hasil per pesanan ke CSV (Google Sheets)")
    ap.add_argument("--tagihan-wa", action="store_true", help="cetak pesan tagihan WhatsApp per pembeli")
    ap.add_argument("--csv-tagihan", metavar="FILE", help="simpan pesan tagihan + link wa.me ke CSV")
    ap.add_argument("--batch", default="pre-order Noise*", help="nama batch di pesan tagihan")
    ap.add_argument("--ringkas", action="store_true",
                    help="tagihan WA satu baris per pembeli (tanpa isi pesan/link)")
    args = ap.parse_args(argv)

    for aliran in (sys.stdout, sys.stderr):  # emoji di konsol/berkas Windows
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(encoding="utf-8")  # emoji di konsol Windows

    teks = baca_teks(args.rekap)
    try:
        fakta = ambil_parser(args.parser)(teks)
    except RuntimeError as e:  # LLMError: pesan sudah siap dibaca
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if not fakta:
        print("Tidak ada baris pesanan yang terbaca (format: '1. nama(warna)ukuran...').")
        return 1
    pesanan = tafsirkan_semua(fakta)
    print(format_laporan(pesanan))

    if args.csv:
        with open(args.csv, "w", encoding="utf-8-sig", newline="") as f:
            tulis_csv(pesanan, f)
        print(f"\nCSV disimpan: {args.csv}")

    if args.tagihan_wa or args.csv_tagihan:
        tagihan = buat_tagihan(pesanan, args.batch)
        if args.tagihan_wa:
            print("\n" + (format_tagihan_ringkas(tagihan) if args.ringkas else format_tagihan(tagihan)))
        if args.csv_tagihan:
            with open(args.csv_tagihan, "w", encoding="utf-8-sig", newline="") as f:
                tulis_csv_tagihan(tagihan, f)
            print(f"\nCSV tagihan disimpan: {args.csv_tagihan}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
