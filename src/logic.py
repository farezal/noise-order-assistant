"""Logika harga, pembayaran, status, dan peringatan.

Satu-satunya tempat penafsiran. Prinsip:
- Nominal tertulis lebih dipercaya daripada simbol.
- Jika simbol tidak cocok dengan nominal, status diambil dari nominal DAN
  baris diberi peringatan. Tidak ada perbaikan diam-diam.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src import config


def rupiah(nilai: int | None) -> str:
    if nilai is None:
        return "?"
    tanda = "-" if nilai < 0 else ""
    return f"{tanda}Rp{abs(nilai):,}".replace(",", ".")


@dataclass
class Pesanan:
    no: int
    nama: str | None
    warna: str | None
    ukuran: str | None
    lengan: str
    harga: int | None
    dibayar: int | None
    sisa: int | None
    status: str | None  # lunas | dp | belum | None (tidak bisa ditentukan)
    simbol: str
    teks_asli: str
    peringatan: list[str] = field(default_factory=list)

    @property
    def perlu_cek(self) -> bool:
        return bool(self.peringatan)


def hitung_harga(ukuran: str | None, lengan: str) -> int | None:
    if ukuran not in config.HARGA_DASAR:
        return None
    harga = config.HARGA_DASAR[ukuran]
    if lengan == "panjang":
        harga += config.TAMBAHAN_LENGAN_PANJANG
    return harga


def _status_dari_dibayar(dibayar: int, harga: int) -> str:
    if dibayar >= harga:
        return "lunas"
    if dibayar > 0:
        return "dp"
    return "belum"


def tafsirkan(fakta: dict) -> Pesanan:
    """Fakta mentah -> Pesanan lengkap dengan harga, status, dan peringatan."""
    peringatan: list[str] = []
    for c in fakta.get("catatan_parser") or []:
        peringatan.append(f"Parser: {c}.")

    warna = fakta.get("warna")
    ukuran = fakta.get("ukuran")
    lengan = fakta.get("lengan") or "pendek"
    simbol = fakta.get("simbol") or config.SIMBOL_KOSONG
    dp = fakta.get("dp_tertulis")
    sisa_t = fakta.get("sisa_tertulis")
    bayar = fakta.get("bayar_tertulis")
    kata_lunas = bool(fakta.get("kata_lunas"))

    if warna is None:
        peringatan.append("Warna tidak terbaca.")
    harga = hitung_harga(ukuran, lengan)
    if harga is None:
        peringatan.append("Ukuran tidak terbaca, harga tidak bisa dihitung.")

    dibayar: int | None
    status: str | None
    dasar = ""  # asal angka dibayar, untuk pesan peringatan

    if sisa_t is not None:
        if harga is None:
            dibayar = None
        else:
            dibayar = harga - sisa_t
            dasar = f"sisa tertulis {rupiah(sisa_t)}"
            if sisa_t > harga:
                peringatan.append(
                    f"Sisa tertulis {rupiah(sisa_t)} lebih besar dari harga {rupiah(harga)}."
                )
            if dp is not None and dp + sisa_t != harga:
                peringatan.append(
                    f"DP {rupiah(dp)} + sisa {rupiah(sisa_t)} = {rupiah(dp + sisa_t)}, "
                    f"tidak sama dengan harga {rupiah(harga)}. Dibayar dihitung dari sisa."
                )
    elif dp is not None:
        dibayar = dp
        dasar = f"DP tertulis {rupiah(dp)}"
    elif bayar is not None:
        dibayar = bayar
        dasar = f"nominal tertulis {rupiah(bayar)}"
    elif simbol == "hijau" or kata_lunas:
        dibayar = harga
        dasar = "simbol/kata lunas"
    elif simbol == "ungu":
        dibayar = None
        peringatan.append("Simbol ☑️ (DP) tanpa nominal: jumlah DP tidak diketahui.")
    else:
        dibayar = 0

    if dibayar is not None and harga is not None:
        if dibayar < 0:
            peringatan.append(f"Dibayar bernilai negatif ({rupiah(dibayar)}).")
        if dibayar > harga:
            peringatan.append(
                f"Dibayar {rupiah(dibayar)} melebihi harga {rupiah(harga)} (lebih bayar?)."
            )
        status = _status_dari_dibayar(dibayar, harga)
        sisa = max(harga - dibayar, 0)
    elif dibayar is None and simbol == "ungu" and sisa_t is None:
        status = "dp"
        sisa = None
    else:
        status = None
        sisa = None
        if dibayar is None and harga is None:
            peringatan.append("Status tidak bisa ditentukan.")

    if status is not None:
        status_simbol = config.STATUS_UNTUK_SIMBOL[simbol]
        if status != status_simbol:
            peringatan.append(
                f"Simbol {config.LABEL_SIMBOL[simbol]} tidak cocok dengan nominal: "
                f"{dasar} -> dibayar {rupiah(dibayar)} dari {rupiah(harga)}, "
                f"status seharusnya '{status}'."
            )
        if kata_lunas and status != "lunas":
            peringatan.append(f"Ada kata 'lunas' tapi status dari nominal '{status}'.")

    return Pesanan(
        no=fakta["no"],
        nama=fakta.get("nama"),
        warna=warna,
        ukuran=ukuran,
        lengan=lengan,
        harga=harga,
        dibayar=dibayar,
        sisa=sisa,
        status=status,
        simbol=simbol,
        teks_asli=fakta.get("teks_asli", ""),
        peringatan=peringatan,
    )


def tafsirkan_semua(daftar_fakta: list[dict]) -> list[Pesanan]:
    hasil = [tafsirkan(f) for f in daftar_fakta]
    nomor = [p.no for p in hasil]
    for p in hasil:
        if nomor.count(p.no) > 1:
            p.peringatan.append(f"Nomor urut {p.no} muncul lebih dari sekali.")
    return hasil
