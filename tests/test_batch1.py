"""Regresi end-to-end pada batch asli (akurasi PENGEMBANGAN, bukan akurasi sistem)."""

from pathlib import Path

from evaluate import baca_kunci, evaluasi
from src.logic import tafsirkan_semua
from src.parser_rules import parse_rekap
from src.rekap import ringkasan_keuangan

DATA = Path(__file__).resolve().parent.parent / "data"


def _pesanan():
    return tafsirkan_semua(parse_rekap((DATA / "rekap_batch1.txt").read_text(encoding="utf-8")))


def test_angka_acuan_batch1():
    k = ringkasan_keuangan(_pesanan())
    assert k["jumlah_kaos"] == 15
    assert k["nilai_pesanan"] == 2_075_000
    assert k["uang_masuk"] == 1_740_000
    assert k["sisa_tagihan"] == 335_000
    assert (k["lunas"], k["dp"], k["belum"]) == (9, 5, 1)


def test_evaluasi_batch1():
    h = evaluasi(_pesanan(), baca_kunci(str(DATA / "kunci_batch1.csv")))
    assert h["pesanan_benar"] == 15
    assert h["produksi_cocok"]
    assert h["salah_catat_terdeteksi"] == h["salah_catat_total"] == 4
    assert h["alarm_palsu"] == 0
