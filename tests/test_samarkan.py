"""Test penyamaran nama dan tampilan ringkas tagihan."""

from pathlib import Path

from evaluate import baca_kunci, evaluasi
from samarkan import samarkan
from src.logic import tafsirkan_semua
from src.parser_rules import parse_rekap
from src.tagihan import buat_tagihan, format_tagihan_ringkas

DATA = Path(__file__).resolve().parent.parent / "data"
NAMA_ASLI = ["iqbal", "zaki", "katak", "omel", "ray", "gilang", "indra", "hanan",
             "erda", "faiz", "mmt", "iruz", "yordi", "tretan"]


def test_samaran_konsisten_dan_tanpa_nama_asli():
    teks, _, peta = samarkan("1. Budi(putih)m✅\n2. ani(hitam)l\n3. budi (hitam)xl-35k\n")
    assert peta == {"budi": "pembeli_01", "ani": "pembeli_02"}
    assert "Budi" not in teks and "ani(" not in teks
    assert teks.splitlines()[2].startswith("3. pembeli_01 (hitam)xl-35k")


def test_file_anon_di_repo_tidak_memuat_nama_asli():
    for f in ["rekap_batch1_anon.txt", "kunci_batch1_anon.csv"]:
        isi = (DATA / f).read_text(encoding="utf-8").lower()
        assert not any(n in isi for n in NAMA_ASLI), f


def test_hasil_evaluasi_anon_sama_dengan_asli():
    pesanan = tafsirkan_semua(parse_rekap((DATA / "rekap_batch1_anon.txt").read_text(encoding="utf-8")))
    h = evaluasi(pesanan, baca_kunci(str(DATA / "kunci_batch1_anon.csv")))
    assert h["pesanan_benar"] == 15 and h["salah_catat_terdeteksi"] == 4 and h["alarm_palsu"] == 0
    t = {x.nama: x for x in buat_tagihan(pesanan)}
    assert t["pembeli_04"].nomor == [4, 10]


def test_tagihan_ringkas_tanpa_link():
    pesanan = tafsirkan_semua(parse_rekap((DATA / "rekap_batch1_anon.txt").read_text(encoding="utf-8")))
    teks = format_tagihan_ringkas(buat_tagihan(pesanan))
    assert "https://wa.me" not in teks and "CEK DULU" in teks and teks.count("\n") == 6
