"""Test pemeriksa kunci jawaban (data di sini SINTETIS)."""

from cek_kunci import periksa

HEADER = "no,nama,warna,ukuran,lengan,harga,dibayar,sisa,status,salah_catat\n"


def _tulis(tmp_path, isi, nama="kunci.csv"):
    p = tmp_path / nama
    p.write_text(isi, encoding="utf-8")
    return str(p)


def test_kunci_batch1_bersih():
    masalah, _ = periksa("data/kunci_batch1.csv", "data/rekap_batch1.txt")
    assert masalah == []


def test_sisa_dan_status_tidak_konsisten(tmp_path):
    p = _tulis(tmp_path, HEADER + "1,a,putih,M,pendek,135000,100000,0,lunas,0\n")
    masalah, _ = periksa(p)
    assert any("sisa" in m for m in masalah)
    assert any("status" in m for m in masalah)


def test_nominal_ribuan_dan_nilai_tidak_valid(tmp_path):
    p = _tulis(tmp_path, HEADER + "1,a,merah,4XL,pendek,135,135,0,lunas,2\n")
    masalah, _ = periksa(p)
    teks = " ".join(masalah)
    assert "warna" in teks and "ukuran" in teks and "salah_catat" in teks and "rupiah penuh" in teks


def test_harga_khusus_hanya_catatan(tmp_path):
    p = _tulis(tmp_path, HEADER + "1,a,putih,M,pendek,120000,120000,0,lunas,0\n")
    masalah, catatan = periksa(p)
    assert masalah == []
    assert any("beda dari daftar harga" in c for c in catatan)


def test_nomor_tidak_cocok_dengan_rekap(tmp_path):
    k = _tulis(tmp_path, HEADER + "1,a,putih,M,pendek,135000,135000,0,lunas,0\n")
    r = _tulis(tmp_path, "1. a(putih)m✅\n2. b(hitam)l\n", "rekap.txt")
    masalah, _ = periksa(k, r)
    assert any("tidak di kunci: [2]" in m for m in masalah)


def test_kolom_salah(tmp_path):
    p = _tulis(tmp_path, "no,nama,harga\n1,a,135000\n")
    masalah, _ = periksa(p)
    assert "Kolom harus persis" in masalah[0]
