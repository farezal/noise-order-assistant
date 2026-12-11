"""Test pesan tagihan WhatsApp."""

import csv
import io
from pathlib import Path
from urllib.parse import unquote

from src.logic import tafsirkan, tafsirkan_semua
from src.parser_rules import parse_rekap
from src.tagihan import buat_tagihan, tulis_csv_tagihan

DATA = Path(__file__).resolve().parent.parent / "data"


def _batch1():
    return tafsirkan_semua(parse_rekap((DATA / "rekap_batch1.txt").read_text(encoding="utf-8")))


def _per_nama(tagihan):
    return {t.nama: t for t in tagihan}


def test_hanya_yang_belum_lunas_dan_total_sama_dengan_sisa():
    t = buat_tagihan(_batch1())
    assert sorted(x.nama for x in t) == ["erda", "gilang", "iruz", "mmt", "omel"]
    assert sum(x.total_sisa for x in t) == 335_000


def test_dua_pesanan_satu_pembeli_jadi_satu_pesan():
    omel = _per_nama(buat_tagihan(_batch1()))["omel"]
    assert omel.nomor == [4, 10]
    assert omel.total_sisa == 70_000
    assert omel.pesan.count("•") == 2 and "Total sisa: Rp70.000" in omel.pesan


def test_baris_berperingatan_ditandai_cek_dulu():
    t = _per_nama(buat_tagihan(_batch1()))
    assert t["omel"].perlu_cek and t["erda"].perlu_cek and t["iruz"].perlu_cek
    assert not t["gilang"].perlu_cek and not t["mmt"].perlu_cek


def test_link_wa_tanpa_nomor_dan_bisa_didekode():
    g = _per_nama(buat_tagihan(_batch1()))["gilang"]
    assert g.link_wa.startswith("https://wa.me/?text=")
    assert unquote(g.link_wa.split("text=", 1)[1]) == g.pesan


def test_dp_tanpa_nominal_tidak_diberi_angka_karangan():
    fakta = {"no": 1, "nama": "budi", "warna": "hitam", "ukuran": "L", "lengan": "pendek",
             "simbol": "ungu", "kata_lunas": False, "dp_tertulis": None, "sisa_tertulis": None,
             "bayar_tertulis": None, "teks_asli": "", "catatan_parser": []}
    (t,) = buat_tagihan([tafsirkan(fakta)])
    assert t.total_sisa is None and t.perlu_cek
    assert "belum tercatat" in t.pesan and "Total sisa" not in t.pesan


def test_nama_beda_huruf_digabung():
    p1 = tafsirkan({"no": 1, "nama": "Budi", "warna": "putih", "ukuran": "M", "lengan": "pendek",
                    "simbol": "tidak_ada", "kata_lunas": False, "dp_tertulis": None,
                    "sisa_tertulis": None, "bayar_tertulis": None, "teks_asli": "", "catatan_parser": []})
    p2 = tafsirkan({"no": 2, "nama": "budi ", "warna": "hitam",
                    "ukuran": "L", "lengan": "pendek", "simbol": "tidak_ada", "kata_lunas": False,
                    "dp_tertulis": None, "sisa_tertulis": None, "bayar_tertulis": None,
                    "teks_asli": "", "catatan_parser": []})
    (t,) = buat_tagihan([p1, p2])
    assert t.nomor == [1, 2] and t.total_sisa == 270_000


def test_csv_tagihan():
    buf = io.StringIO()
    tulis_csv_tagihan(buat_tagihan(_batch1()), buf)
    baris = list(csv.DictReader(io.StringIO(buf.getvalue())))
    assert len(baris) == 5
    assert {b["status_kirim"] for b in baris} == {"cek dulu", "siap kirim"}
    assert all(b["link_wa"].startswith("https://wa.me/?text=") for b in baris)
