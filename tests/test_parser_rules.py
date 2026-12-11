"""Unit test kasus sulit parser aturan.

Contoh baris di sini SINTETIS (ditulis untuk menguji aturan), bukan data asli.
"""

import pytest

from src.parser_rules import bersihkan, parse_baris, parse_rekap


def test_karakter_tak_terlihat_dibuang():
    f = parse_baris("6.⁠ gilang (putih)M☑️dp120 -15k")
    assert f["no"] == 6
    assert f["nama"] == "gilang"
    assert "⁠" not in f["teks_asli"] and "️" not in f["teks_asli"]
    assert bersihkan("a⁠b️c​") == "abc"


def test_angka_menempel_pada_ukuran():
    f = parse_baris("4. omel(hitam)xxxl110k✅")
    assert f["ukuran"] == "XXXL"
    assert f["bayar_tertulis"] == 110_000
    assert f["simbol"] == "hijau"
    assert f["catatan_parser"] == []


@pytest.mark.parametrize(
    "teks, ukuran",
    [("2xl", "XXL"), ("3xl", "XXXL"), ("2XL", "XXL"), ("xxl", "XXL"), ("(M)", "M"), ("s", "S")],
)
def test_variasi_ukuran(teks, ukuran):
    f = parse_baris(f"1. budi(hitam){teks}✅")
    assert f["ukuran"] == ukuran
    assert f["bayar_tertulis"] is None  # angka 2/3 pada "2xl" bukan nominal


def test_2xl_dengan_nominal_menempel():
    f = parse_baris("1. budi(hitam)2xl100k☑️")
    assert f["ukuran"] == "XXL"
    assert f["bayar_tertulis"] == 100_000
    assert f["simbol"] == "ungu"


def test_dp_dan_sisa():
    f = parse_baris("6. gilang (putih)M☑️dp120 -15k")
    assert f["dp_tertulis"] == 120_000
    assert f["sisa_tertulis"] == 15_000
    assert f["bayar_tertulis"] is None


def test_dp_dengan_spasi():
    f = parse_baris("3. budi(putih)L dp 50 ☑️")
    assert f["dp_tertulis"] == 50_000


def test_lengan_panjang_dan_ukuran_dalam_kurung():
    f = parse_baris("9. erda(putih) ls (M)70 ✅")
    assert f["lengan"] == "panjang"
    assert f["ukuran"] == "M"
    assert f["bayar_tertulis"] == 70_000


@pytest.mark.parametrize("tulisan", ["LS", "ls", "longsleeve", "Long Sleeve"])
def test_variasi_lengan_panjang(tulisan):
    assert parse_baris(f"1. budi(putih)xl {tulisan}✅")["lengan"] == "panjang"


def test_nominal_dalam_kurung_dan_kata_lunas():
    f = parse_baris("14. yordi(putih)xl LS lunas (150)✅")
    assert f["kata_lunas"] is True
    assert f["bayar_tertulis"] == 150_000
    assert f["ukuran"] == "XL"


def test_simbol_ungu_tanpa_nominal():
    f = parse_baris("2. budi(hitam)L☑️")
    assert f["simbol"] == "ungu"
    assert f["dp_tertulis"] is None and f["sisa_tertulis"] is None and f["bayar_tertulis"] is None


def test_format_ribuan_lengkap():
    assert parse_baris("1. budi(putih)M 135.000✅")["bayar_tertulis"] == 135_000
    assert parse_baris("1. budi(putih)M 50rb☑️")["bayar_tertulis"] == 50_000


def test_judul_dan_baris_kosong_dilewati():
    teks = "*pre order noise first art 200026🥂*\n\n1. a(putih)m✅\n2. b(hitam)l\n"
    hasil = parse_rekap(teks)
    assert [f["no"] for f in hasil] == [1, 2]


def test_baris_aneh_dicatat_bukan_ditebak():
    f = parse_baris("5. budi(merah)jumbo ✅")
    assert f["warna"] is None
    assert f["ukuran"] is None
    assert any("warna tidak dikenal" in c for c in f["catatan_parser"])
    assert any("ukuran tidak ditemukan" in c for c in f["catatan_parser"])
