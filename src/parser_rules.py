"""Parser berbasis aturan (regex) untuk rekap pesanan admin.

Parser ini hanya mengambil FAKTA MENTAH dari teks. Ia tidak menghitung harga
dan tidak menentukan status; itu tugas logic.py. Skema keluaran sama persis
dengan parser_llm.py supaya keduanya bisa dibandingkan secara adil.
"""

from __future__ import annotations

import re

from src import config

POLA_BARIS = re.compile(r"^\s*(\d+)\s*[.)]\s*(.+?)\s*$")
POLA_NAMA_WARNA = re.compile(r"^(?P<nama>[^()]+?)\s*\(\s*(?P<warna>[^()]*?)\s*\)")
POLA_LUNAS = re.compile(r"\blunas\b", re.IGNORECASE)
POLA_LENGAN_PANJANG = re.compile(r"(?<![a-z])(long\s*sleeve|ls)(?![a-z])", re.IGNORECASE)
# Nominal: 120 | 120k | 120rb | 120.000 | 120,000
_NOMINAL = r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(k|rb|ribu)?(?![a-z])"
POLA_DP = re.compile(r"\bdp\s*:?\s*" + _NOMINAL, re.IGNORECASE)
POLA_SISA = re.compile(r"-\s*" + _NOMINAL, re.IGNORECASE)
POLA_BAYAR = re.compile(r"\(?\s*" + _NOMINAL + r"\s*\)?", re.IGNORECASE)
# Ukuran: alias terpanjang dicoba lebih dulu. Boleh menempel pada angka di
# belakangnya ("xxxl110k"), tapi tidak boleh menempel pada huruf.
_ALIAS_URUT = sorted(config.ALIAS_UKURAN, key=len, reverse=True)
POLA_UKURAN = re.compile(
    r"(?<![a-z0-9])(" + "|".join(_ALIAS_URUT) + r")(?![a-z])", re.IGNORECASE
)


def bersihkan(teks: str) -> str:
    """Buang karakter tak terlihat (U+2060, U+FE0F, dst.)."""
    for karakter in config.KARAKTER_TAK_TERLIHAT:
        teks = teks.replace(karakter, "")
    return teks


def ke_rupiah(angka: str, satuan: str | None) -> int:
    """'120' -> 120000, '120k' -> 120000, '120.000' -> 120000."""
    nilai = int(re.sub(r"[.,]", "", angka))
    if satuan or nilai < config.BATAS_RIBUAN:
        nilai *= 1000
    return nilai


def _ambil_simbol(teks: str) -> tuple[str, str]:
    simbol = config.SIMBOL_KOSONG
    for karakter, label in config.SIMBOL.items():
        if karakter in teks:
            # Jika ada dua simbol berbeda di satu baris, yang pertama dipakai
            # dan baris itu dicatat sebagai ambigu oleh pemanggil.
            if simbol == config.SIMBOL_KOSONG:
                simbol = label
            teks = teks.replace(karakter, " ")
    return simbol, teks


def ambil_penanda(teks: str) -> tuple[str, bool, str, list[str]]:
    """Deteksi deterministik simbol checklist dan kata 'lunas'.

    Dipakai KEDUA parser (aturan & LLM): ini pencocokan karakter/kata, bukan
    penafsiran. Mengembalikan (simbol, kata_lunas, teks_tanpa_penanda, catatan).
    """
    catatan: list[str] = []
    if sum(1 for k in config.SIMBOL if k in teks) > 1:
        catatan.append("lebih dari satu jenis simbol checklist")
    simbol, teks = _ambil_simbol(teks)
    kata_lunas = bool(POLA_LUNAS.search(teks))
    teks = POLA_LUNAS.sub(" ", teks)
    return simbol, kata_lunas, teks, catatan


def parse_baris(baris: str) -> dict | None:
    """Ubah satu baris rekap menjadi fakta mentah. None jika bukan baris pesanan."""
    bersih = bersihkan(baris)
    cocok = POLA_BARIS.match(bersih)
    if not cocok:
        return None

    no = int(cocok.group(1))
    sisa_teks = cocok.group(2)
    catatan: list[str] = []

    nama, warna = None, None
    nw = POLA_NAMA_WARNA.match(sisa_teks)
    if nw:
        nama = nw.group("nama").strip()
        kandidat = nw.group("warna").strip().lower()
        if kandidat in config.WARNA:
            warna = kandidat
        else:
            catatan.append(f"warna tidak dikenal: '{nw.group('warna')}'")
        sisa_teks = sisa_teks[nw.end():]
    else:
        catatan.append("format nama(warna) tidak ditemukan")

    simbol, kata_lunas, sisa_teks, catatan_penanda = ambil_penanda(sisa_teks)
    catatan.extend(catatan_penanda)

    lengan = "panjang" if POLA_LENGAN_PANJANG.search(sisa_teks) else "pendek"
    sisa_teks = POLA_LENGAN_PANJANG.sub(" ", sisa_teks)

    dp_tertulis = None
    m = POLA_DP.search(sisa_teks)
    if m:
        dp_tertulis = ke_rupiah(m.group(1), m.group(2))
        sisa_teks = sisa_teks[: m.start()] + " " + sisa_teks[m.end():]

    sisa_tertulis = None
    m = POLA_SISA.search(sisa_teks)
    if m:
        sisa_tertulis = ke_rupiah(m.group(1), m.group(2))
        sisa_teks = sisa_teks[: m.start()] + " " + sisa_teks[m.end():]

    # Ukuran diambil SEBELUM nominal bayar supaya "2xl" tidak terbaca sebagai angka 2.
    ukuran = None
    ditemukan = POLA_UKURAN.findall(sisa_teks)
    if ditemukan:
        baku = {config.ALIAS_UKURAN[u.lower()] for u in ditemukan}
        ukuran = config.ALIAS_UKURAN[ditemukan[0].lower()]
        if len(baku) > 1:
            catatan.append(f"lebih dari satu ukuran: {sorted(baku)}")
        sisa_teks = POLA_UKURAN.sub(" ", sisa_teks)
    else:
        catatan.append("ukuran tidak ditemukan")

    bayar_tertulis = None
    nominal = list(POLA_BAYAR.finditer(sisa_teks))
    if nominal:
        bayar_tertulis = ke_rupiah(nominal[0].group(1), nominal[0].group(2))
        if len(nominal) > 1:
            catatan.append("lebih dari satu nominal bayar; yang pertama dipakai")
        for m in reversed(nominal):
            sisa_teks = sisa_teks[: m.start()] + " " + sisa_teks[m.end():]

    tersisa = re.sub(r"[\s()\-.,:]+", " ", sisa_teks).strip()
    if tersisa:
        catatan.append(f"teks tidak terbaca: '{tersisa}'")

    return {
        "no": no,
        "nama": nama,
        "warna": warna,
        "ukuran": ukuran,
        "lengan": lengan,
        "simbol": simbol,
        "kata_lunas": kata_lunas,
        "dp_tertulis": dp_tertulis,
        "sisa_tertulis": sisa_tertulis,
        "bayar_tertulis": bayar_tertulis,
        "teks_asli": cocok.group(2).strip(),
        "catatan_parser": catatan,
    }


def parse_rekap(teks: str) -> list[dict]:
    """Parse seluruh teks rekap. Baris yang bukan pesanan (judul, kosong) dilewati."""
    hasil = []
    for baris in teks.splitlines():
        fakta = parse_baris(baris)
        if fakta is not None:
            hasil.append(fakta)
    return hasil
