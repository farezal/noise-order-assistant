"""Rekap produksi, ringkasan keuangan, daftar tagihan, dan baris yang perlu dicek."""

from __future__ import annotations

import csv
from collections import Counter
from typing import IO

from src import config
from src.logic import Pesanan, rupiah


def rekap_produksi(pesanan: list[Pesanan]) -> Counter:
    """Hitung jumlah kaos per (warna, lengan, ukuran)."""
    return Counter((p.warna, p.lengan, p.ukuran) for p in pesanan)


def ringkasan_keuangan(pesanan: list[Pesanan]) -> dict:
    status = Counter(p.status for p in pesanan)
    return {
        "jumlah_kaos": len(pesanan),
        "nilai_pesanan": sum(p.harga for p in pesanan if p.harga is not None),
        "uang_masuk": sum(p.dibayar for p in pesanan if p.dibayar is not None),
        "sisa_tagihan": sum(p.sisa for p in pesanan if p.sisa is not None),
        "lunas": status["lunas"],
        "dp": status["dp"],
        "belum": status["belum"],
        "status_tidak_diketahui": status[None],
        "harga_tidak_diketahui": sum(1 for p in pesanan if p.harga is None),
        "dibayar_tidak_diketahui": sum(1 for p in pesanan if p.dibayar is None),
    }


def daftar_tagihan(pesanan: list[Pesanan]) -> list[Pesanan]:
    return [p for p in pesanan if p.status != "lunas"]


def perlu_dicek(pesanan: list[Pesanan]) -> list[Pesanan]:
    return [p for p in pesanan if p.perlu_cek]


def _urut_ukuran(u: str | None) -> int:
    return config.UKURAN.index(u) if u in config.UKURAN else len(config.UKURAN)


def format_laporan(pesanan: list[Pesanan]) -> str:
    baris: list[str] = []
    tulis = baris.append

    tulis("=== REKAP PRODUKSI ===")
    produksi = rekap_produksi(pesanan)
    kelompok = sorted({(w, l) for (w, l, _) in produksi}, key=lambda x: (str(x[0]), x[1]))
    for warna, lengan in kelompok:
        isi = sorted(
            ((u, n) for (w, l, u), n in produksi.items() if (w, l) == (warna, lengan)),
            key=lambda x: _urut_ukuran(x[0]),
        )
        total = sum(n for _, n in isi)
        rincian = ", ".join(f"{u or '?'}: {n}" for u, n in isi)
        tulis(f"{warna or '?'} / lengan {lengan}: {rincian}  (total {total})")
    per_ukuran = Counter(p.ukuran for p in pesanan)
    tulis(
        "Total per ukuran: "
        + ", ".join(f"{u or '?'}: {n}" for u, n in sorted(per_ukuran.items(), key=lambda x: _urut_ukuran(x[0])))
    )

    k = ringkasan_keuangan(pesanan)
    tulis("")
    tulis("=== KEUANGAN ===")
    tulis(f"Jumlah kaos      : {k['jumlah_kaos']}")
    tulis(f"Nilai pesanan    : {rupiah(k['nilai_pesanan'])}")
    tulis(f"Uang masuk       : {rupiah(k['uang_masuk'])}")
    tulis(f"Sisa tagihan     : {rupiah(k['sisa_tagihan'])}")
    tulis(f"Status           : {k['lunas']} lunas / {k['dp']} DP / {k['belum']} belum")
    if k["status_tidak_diketahui"] or k["harga_tidak_diketahui"] or k["dibayar_tidak_diketahui"]:
        tulis(
            f"PERHATIAN: total di atas belum lengkap. Harga tidak diketahui: "
            f"{k['harga_tidak_diketahui']}, dibayar tidak diketahui: "
            f"{k['dibayar_tidak_diketahui']}, status tidak diketahui: {k['status_tidak_diketahui']}."
        )

    tulis("")
    tulis("=== DAFTAR TAGIHAN (belum lunas) ===")
    tagihan = daftar_tagihan(pesanan)
    if not tagihan:
        tulis("(tidak ada)")
    for p in tagihan:
        tulis(
            f"{p.no:>3}. {p.nama or '?':<10} {p.warna or '?':<6} {p.ukuran or '?':<4} "
            f"{'LS ' if p.lengan == 'panjang' else '   '}"
            f"harga {rupiah(p.harga):>10}  dibayar {rupiah(p.dibayar):>10}  "
            f"sisa {rupiah(p.sisa):>10}  [{p.status or '?'}]"
        )

    tulis("")
    tulis("=== PERLU DICEK ADMIN ===")
    cek = perlu_dicek(pesanan)
    if not cek:
        tulis("(tidak ada)")
    for p in cek:
        tulis(f"{p.no:>3}. {p.teks_asli}")
        for w in p.peringatan:
            tulis(f"     - {w}")

    return "\n".join(baris)


KOLOM_CSV = [
    "no", "nama", "warna", "ukuran", "lengan", "harga", "dibayar", "sisa",
    "status", "simbol", "perlu_cek", "peringatan", "teks_asli",
]


def tulis_csv(pesanan: list[Pesanan], berkas: IO[str]) -> None:
    w = csv.writer(berkas)
    w.writerow(KOLOM_CSV)
    for p in pesanan:
        w.writerow([
            p.no, p.nama or "", p.warna or "", p.ukuran or "", p.lengan,
            "" if p.harga is None else p.harga,
            "" if p.dibayar is None else p.dibayar,
            "" if p.sisa is None else p.sisa,
            p.status or "", p.simbol, "ya" if p.perlu_cek else "tidak",
            " | ".join(p.peringatan), p.teks_asli,
        ])
