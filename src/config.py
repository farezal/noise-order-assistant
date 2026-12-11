"""Konfigurasi bisnis Noise*: harga, ukuran, warna, simbol.

Semua aturan yang dikonfirmasi admin dikumpulkan di sini supaya parser dan
logika tidak menyimpan angka sendiri-sendiri.
"""

# Urutan ukuran dipakai untuk menampilkan rekap produksi.
UKURAN = ["S", "M", "L", "XL", "XXL", "XXXL"]

HARGA_DASAR = {
    "S": 135_000,
    "M": 135_000,
    "L": 135_000,
    "XL": 135_000,
    "XXL": 135_000,
    "XXXL": 145_000,
}
TAMBAHAN_LENGAN_PANJANG = 15_000

# Variasi penulisan ukuran -> ukuran baku.
ALIAS_UKURAN = {
    "s": "S",
    "m": "M",
    "l": "L",
    "xl": "XL",
    "xxl": "XXL",
    "2xl": "XXL",
    "xxxl": "XXXL",
    "3xl": "XXXL",
}

WARNA = ["putih", "hitam"]

LENGAN = ["pendek", "panjang"]

# Simbol checklist -> label simbol di fakta mentah.
# U+2705 = ✅ (hijau), U+2611 = ☑ (ungu; biasanya diikuti U+FE0F).
SIMBOL = {
    "✅": "hijau",
    "☑": "ungu",
}
SIMBOL_KOSONG = "tidak_ada"

# Status pembayaran yang "seharusnya" ditunjukkan tiap simbol.
STATUS_UNTUK_SIMBOL = {
    "hijau": "lunas",
    "ungu": "dp",
    SIMBOL_KOSONG: "belum",
}

LABEL_SIMBOL = {
    "hijau": "✅ (lunas)",
    "ungu": "☑️ (DP)",
    SIMBOL_KOSONG: "tanpa checklist (belum bayar)",
}

# Karakter tak terlihat yang sering ikut tersalin dari WhatsApp.
KARAKTER_TAK_TERLIHAT = [
    "⁠",  # word joiner
    "️",  # variation selector-16 (emoji)
    "︎",  # variation selector-15
    "​",  # zero width space
    "‌",  # zero width non-joiner
    "‍",  # zero width joiner
    "﻿",  # BOM
]

# Angka di bawah batas ini dianggap ribuan rupiah (135 -> 135.000).
BATAS_RIBUAN = 1000
