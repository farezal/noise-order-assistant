"""Pesan tagihan WhatsApp per pembeli yang belum lunas.

- Pesanan dikelompokkan per nama panggilan (huruf besar/kecil diabaikan), jadi pembeli
  dengan dua pesanan menerima satu pesan. Asumsi: satu nama panggilan = satu orang.
  Nomor pesanan ditampilkan supaya admin bisa memeriksa asumsi ini.
- Nomor HP tidak disimpan. Link https://wa.me/?text=... membuka WhatsApp dengan pesan
  terisi; admin memilih kontak sendiri.
- Pembeli yang pesanannya punya peringatan ditandai CEK DULU: angka tagihannya berasal
  dari baris yang mungkin salah catat.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import IO
from urllib.parse import quote

from src.logic import Pesanan, rupiah

SALAM_PENUTUP = (
    "Mohon dilunasi ya. Kalau sudah transfer, abaikan pesan ini dan kirim bukti transfernya. "
    "Terima kasih 🙏"
)


@dataclass
class Tagihan:
    nama: str
    pesanan: list[Pesanan]
    total_sisa: int | None  # None jika ada pesanan yang sisanya tidak diketahui
    perlu_cek: bool
    alasan_cek: list[str]
    pesan: str

    @property
    def nomor(self) -> list[int]:
        return [p.no for p in self.pesanan]

    @property
    def link_wa(self) -> str:
        return "https://wa.me/?text=" + quote(self.pesan, safe="")


def _deskripsi_kaos(p: Pesanan) -> str:
    lengan = " lengan panjang" if p.lengan == "panjang" else ""
    return f"Kaos {p.warna or '?'} {p.ukuran or '?'}{lengan}"


def _rincian(p: Pesanan) -> str:
    if p.dibayar is None or p.sisa is None:
        return f"{_deskripsi_kaos(p)}: harga {rupiah(p.harga)}, jumlah yang sudah dibayar belum tercatat"
    bayar = "belum ada pembayaran" if p.dibayar == 0 else f"sudah dibayar {rupiah(p.dibayar)}"
    return f"{_deskripsi_kaos(p)}: harga {rupiah(p.harga)}, {bayar}, sisa {rupiah(p.sisa)}"


def buat_pesan(nama: str, pesanan: list[Pesanan], nama_batch: str, total_sisa: int | None) -> str:
    baris = [f"Halo {nama} 👋", f"Ini pengingat pembayaran {nama_batch}:"]
    baris += [f"• {_rincian(p)}" for p in pesanan]
    if total_sisa is not None:
        baris.append(f"Total sisa: {rupiah(total_sisa)}")
    baris.append(SALAM_PENUTUP)
    return "\n".join(baris)


def buat_tagihan(pesanan: list[Pesanan], nama_batch: str = "pre-order Noise*") -> list[Tagihan]:
    kelompok: dict[str, list[Pesanan]] = {}
    for p in pesanan:
        if p.status == "lunas":
            continue
        kunci = (p.nama or f"tanpa_nama_no{p.no}").strip().lower()
        kelompok.setdefault(kunci, []).append(p)

    hasil = []
    for daftar in kelompok.values():
        nama = daftar[0].nama or "?"
        alasan = [f"no {p.no}: {w}" for p in daftar for w in p.peringatan]
        tidak_diketahui = any(p.sisa is None for p in daftar)
        if tidak_diketahui:
            alasan.append("ada pesanan yang sisa tagihannya tidak diketahui")
        total = None if tidak_diketahui else sum(p.sisa for p in daftar)
        hasil.append(Tagihan(
            nama=nama,
            pesanan=daftar,
            total_sisa=total,
            perlu_cek=bool(alasan),
            alasan_cek=alasan,
            pesan=buat_pesan(nama, daftar, nama_batch, total),
        ))
    return hasil


def format_tagihan(tagihan: list[Tagihan]) -> str:
    if not tagihan:
        return "Semua pesanan lunas. Tidak ada tagihan."
    keluar = [
        f"=== PESAN TAGIHAN WHATSAPP ({len(tagihan)} pembeli) ===",
        "Nomor HP tidak disimpan: buka link, lalu pilih kontak pembeli di WhatsApp.",
    ]
    for t in tagihan:
        status = "CEK DULU sebelum kirim" if t.perlu_cek else "siap kirim"
        nomor = ", ".join(str(n) for n in t.nomor)
        keluar += ["", f"--- {t.nama} (pesanan no {nomor}) - total sisa {rupiah(t.total_sisa)} [{status}]"]
        keluar += [f"    ! {a}" for a in t.alasan_cek]
        keluar += [t.pesan, t.link_wa]
    return "\n".join(keluar)


def format_tagihan_ringkas(tagihan: list[Tagihan]) -> str:
    """Satu baris per pembeli, tanpa isi pesan dan link (untuk layar demo)."""
    if not tagihan:
        return "Semua pesanan lunas. Tidak ada tagihan."
    keluar = [f"=== TAGIHAN WHATSAPP ({len(tagihan)} pembeli) ==="]
    for t in tagihan:
        status = "CEK DULU" if t.perlu_cek else "siap kirim"
        nomor = ", ".join(str(n) for n in t.nomor)
        keluar.append(f"  {t.nama:<12} no {nomor:<8} sisa {rupiah(t.total_sisa):>10}  [{status}]")
    keluar.append("Isi pesan + link wa.me lengkap: tambahkan --csv-tagihan FILE")
    return "\n".join(keluar)


def tulis_csv_tagihan(tagihan: list[Tagihan], berkas: IO[str]) -> None:
    w = csv.writer(berkas)
    w.writerow(["nama", "nomor_pesanan", "total_sisa", "status_kirim", "alasan_cek", "pesan", "link_wa"])
    for t in tagihan:
        w.writerow([
            t.nama, " ".join(str(n) for n in t.nomor),
            "" if t.total_sisa is None else t.total_sisa,
            "cek dulu" if t.perlu_cek else "siap kirim",
            " | ".join(t.alasan_cek), t.pesan, t.link_wa,
        ])
