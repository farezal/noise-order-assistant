"""Samarkan nama pembeli di rekap dan kunci jawaban (pembeli_01, pembeli_02, ...).

Nama yang sama (huruf besar/kecil diabaikan) mendapat samaran yang sama, jadi
pengelompokan tagihan per pembeli tetap berlaku. Format baris lain tidak diubah.
Peta nama asli -> samaran disimpan terpisah dan TIDAK boleh di-commit (.gitignore).

Contoh:
    python samarkan.py data/rekap_batch1.txt data/kunci_batch1.csv
    -> data/rekap_batch1_anon.txt, data/kunci_batch1_anon.csv, data/peta_samaran_batch1.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from src.parser_rules import POLA_BARIS, POLA_NAMA_WARNA, bersihkan


def _kunci_nama(nama: str) -> str:
    return nama.strip().lower()


def samarkan(teks_rekap: str, baris_kunci: list[dict] | None = None):
    peta: dict[str, str] = {}

    def samaran(nama: str) -> str:
        k = _kunci_nama(nama)
        if k not in peta:
            peta[k] = f"pembeli_{len(peta) + 1:02d}"
        return peta[k]

    keluar = []
    for baris in teks_rekap.splitlines(keepends=True):
        cocok = POLA_BARIS.match(bersihkan(baris))
        nw = POLA_NAMA_WARNA.match(cocok.group(2)) if cocok else None
        if not nw:
            keluar.append(baris)
            continue
        nama = nw.group("nama").strip()
        # Cari nama setelah nomor urut di baris ASLI (karakter tak terlihat dipertahankan).
        awal = baris.index(".") + 1 if "." in baris else 0
        posisi = baris.find(nama, awal)
        if posisi == -1:
            keluar.append(baris)
            continue
        keluar.append(baris[:posisi] + samaran(nama) + baris[posisi + len(nama):])

    kunci_anon = None
    if baris_kunci is not None:
        kunci_anon = [{**b, "nama": samaran(b["nama"])} for b in baris_kunci]
    return "".join(keluar), kunci_anon, peta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Samarkan nama pembeli")
    ap.add_argument("rekap")
    ap.add_argument("kunci", nargs="?")
    args = ap.parse_args(argv)

    p_rekap = Path(args.rekap)
    baris_kunci, kolom = None, None
    if args.kunci:
        with open(args.kunci, encoding="utf-8-sig", newline="") as f:
            pembaca = csv.DictReader(f)
            kolom = pembaca.fieldnames
            baris_kunci = list(pembaca)

    teks, kunci_anon, peta = samarkan(p_rekap.read_text(encoding="utf-8"), baris_kunci)

    out_rekap = p_rekap.with_name(p_rekap.stem + "_anon" + p_rekap.suffix)
    out_rekap.write_text(teks, encoding="utf-8")
    print(f"Rekap tersamar : {out_rekap}")
    if kunci_anon is not None:
        p_kunci = Path(args.kunci)
        out_kunci = p_kunci.with_name(p_kunci.stem + "_anon" + p_kunci.suffix)
        with open(out_kunci, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=kolom, lineterminator="\n")
            w.writeheader()
            w.writerows(kunci_anon)
        print(f"Kunci tersamar : {out_kunci}")

    batch = p_rekap.stem.replace("rekap_", "")
    out_peta = p_rekap.with_name(f"peta_samaran_{batch}.csv")
    with open(out_peta, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["nama_asli", "samaran"])
        w.writerows(peta.items())
    print(f"Peta samaran   : {out_peta}  (JANGAN di-commit / dibagikan)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
