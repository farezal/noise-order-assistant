"""Periksa kunci jawaban SEBELUM evaluasi: format, nilai, dan konsistensi internal.

Pemeriksaan ini tidak memakai parser, jadi menjalankannya tidak membuka data uji buta
ke parser. Ketidakcocokan hanya dilaporkan; kunci tidak pernah diperbaiki otomatis.

Contoh:
    python cek_kunci.py data/kunci_uji_buta.csv data/uji_buta.txt
"""

from __future__ import annotations

import argparse
import csv
import sys

from src import config
from src.logic import hitung_harga, rupiah
from src.parser_rules import POLA_BARIS, bersihkan

KOLOM = ["no", "nama", "warna", "ukuran", "lengan", "harga", "dibayar", "sisa", "status", "salah_catat"]
STATUS = {"lunas", "dp", "belum"}


def periksa(path_kunci: str, path_rekap: str | None = None) -> tuple[list[str], list[str]]:
    """Kembalikan (masalah, catatan). Masalah = kunci tidak bisa dipakai apa adanya."""
    masalah: list[str] = []
    catatan: list[str] = []

    with open(path_kunci, encoding="utf-8-sig", newline="") as f:
        pembaca = csv.DictReader(f)
        kolom = pembaca.fieldnames or []
        baris = list(pembaca)

    if kolom != KOLOM:
        masalah.append(f"Kolom harus persis: {','.join(KOLOM)}. Yang ada: {','.join(kolom)}")
        return masalah, catatan

    nomor: list[int] = []
    for i, b in enumerate(baris, start=2):
        lokasi = f"baris CSV {i} (no {b['no']})"
        try:
            no = int(b["no"])
            harga, dibayar, sisa = int(b["harga"]), int(b["dibayar"]), int(b["sisa"])
            salah = int(b["salah_catat"])
        except ValueError:
            masalah.append(f"{lokasi}: no/harga/dibayar/sisa/salah_catat harus angka bulat (rupiah penuh).")
            continue
        nomor.append(no)
        if b["warna"].strip().lower() not in config.WARNA:
            masalah.append(f"{lokasi}: warna '{b['warna']}' bukan putih/hitam.")
        if b["ukuran"].strip().upper() not in config.UKURAN:
            masalah.append(f"{lokasi}: ukuran '{b['ukuran']}' bukan {'/'.join(config.UKURAN)}.")
        if b["lengan"].strip().lower() not in config.LENGAN:
            masalah.append(f"{lokasi}: lengan '{b['lengan']}' bukan pendek/panjang.")
        if b["status"].strip().lower() not in STATUS:
            masalah.append(f"{lokasi}: status '{b['status']}' bukan lunas/dp/belum.")
        if salah not in (0, 1):
            masalah.append(f"{lokasi}: salah_catat harus 0 atau 1.")
        if harga < 1000 or dibayar < 0 or sisa < 0:
            masalah.append(f"{lokasi}: nominal harus rupiah penuh (135000, bukan 135) dan tidak negatif.")
            continue

        harga_daftar = hitung_harga(b["ukuran"].strip().upper(), b["lengan"].strip().lower())
        if harga_daftar is not None and harga != harga_daftar:
            catatan.append(f"{lokasi}: harga {rupiah(harga)} beda dari daftar harga {rupiah(harga_daftar)}. "
                           f"Harga khusus, atau salah ketik?")
        if sisa != max(harga - dibayar, 0):
            masalah.append(f"{lokasi}: sisa {rupiah(sisa)} != harga - dibayar ({rupiah(harga - dibayar)}).")
        status_hitung = "lunas" if dibayar >= harga else ("dp" if dibayar > 0 else "belum")
        if b["status"].strip().lower() in STATUS and b["status"].strip().lower() != status_hitung:
            masalah.append(f"{lokasi}: status '{b['status']}' tidak sesuai dibayar/harga (seharusnya '{status_hitung}').")

    ganda = sorted({n for n in nomor if nomor.count(n) > 1})
    if ganda:
        masalah.append(f"Nomor ganda di kunci: {ganda}")

    if path_rekap:
        with open(path_rekap, encoding="utf-8") as f:
            nomor_rekap = [int(m.group(1)) for m in (POLA_BARIS.match(bersihkan(x)) for x in f) if m]
        hanya_kunci = sorted(set(nomor) - set(nomor_rekap))
        hanya_rekap = sorted(set(nomor_rekap) - set(nomor))
        if hanya_kunci:
            masalah.append(f"Nomor ada di kunci tapi tidak di rekap: {hanya_kunci}")
        if hanya_rekap:
            masalah.append(f"Nomor ada di rekap tapi tidak di kunci: {hanya_rekap}")

    catatan.append(f"Jumlah baris kunci: {len(baris)}"
                   + ("" if len(baris) >= 50 else " (disarankan minimal 50 untuk perbandingan yang bermakna)"))
    return masalah, catatan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Periksa format dan konsistensi kunci jawaban")
    ap.add_argument("kunci")
    ap.add_argument("rekap", nargs="?", help="opsional: cocokkan nomor urut dengan file rekap")
    args = ap.parse_args(argv)
    for aliran in (sys.stdout, sys.stderr):
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(encoding="utf-8")

    masalah, catatan = periksa(args.kunci, args.rekap)
    for c in catatan:
        print(f"CATATAN: {c}")
    for m in masalah:
        print(f"MASALAH: {m}")
    print("Kunci SIAP dipakai." if not masalah else f"Kunci BELUM siap: {len(masalah)} masalah.")
    return 0 if not masalah else 1


if __name__ == "__main__":
    sys.exit(main())
