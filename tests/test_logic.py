"""Unit test logika harga, dibayar, status, peringatan."""

from src.logic import hitung_harga, tafsirkan


def fakta(**kw):
    dasar = {
        "no": 1, "nama": "budi", "warna": "putih", "ukuran": "M", "lengan": "pendek",
        "simbol": "tidak_ada", "kata_lunas": False,
        "dp_tertulis": None, "sisa_tertulis": None, "bayar_tertulis": None,
        "teks_asli": "", "catatan_parser": [],
    }
    dasar.update(kw)
    return dasar


def test_harga():
    assert hitung_harga("M", "pendek") == 135_000
    assert hitung_harga("XXXL", "pendek") == 145_000
    assert hitung_harga("XXXL", "panjang") == 160_000
    assert hitung_harga(None, "pendek") is None


def test_dp_plus_sisa_konsisten():
    p = tafsirkan(fakta(simbol="ungu", dp_tertulis=120_000, sisa_tertulis=15_000))
    assert (p.dibayar, p.sisa, p.status) == (120_000, 15_000, "dp")
    assert p.peringatan == []


def test_dp_plus_sisa_tidak_konsisten_diberi_peringatan():
    p = tafsirkan(fakta(simbol="ungu", dp_tertulis=100_000, sisa_tertulis=15_000))
    assert p.dibayar == 120_000  # sisa diprioritaskan
    assert any("tidak sama dengan harga" in w for w in p.peringatan)


def test_simbol_ungu_tanpa_nominal():
    p = tafsirkan(fakta(simbol="ungu"))
    assert p.status == "dp"
    assert p.dibayar is None and p.sisa is None
    assert any("tanpa nominal" in w for w in p.peringatan)


def test_simbol_hijau_tapi_nominal_kurang():
    p = tafsirkan(fakta(ukuran="XXXL", simbol="hijau", bayar_tertulis=110_000))
    assert (p.dibayar, p.sisa, p.status) == (110_000, 35_000, "dp")
    assert any("tidak cocok" in w for w in p.peringatan)


def test_tanpa_simbol_tapi_ada_sisa():
    p = tafsirkan(fakta(sisa_tertulis=35_000))
    assert (p.dibayar, p.status) == (100_000, "dp")
    assert any("tidak cocok" in w for w in p.peringatan)


def test_belum_bayar():
    p = tafsirkan(fakta(sisa_tertulis=135_000))
    assert (p.dibayar, p.sisa, p.status) == (0, 135_000, "belum")
    assert p.peringatan == []


def test_hijau_tanpa_nominal_lunas():
    p = tafsirkan(fakta(simbol="hijau", kata_lunas=True))
    assert (p.dibayar, p.sisa, p.status) == (135_000, 0, "lunas")
    assert p.peringatan == []


def test_kata_lunas_bertentangan_dengan_nominal():
    p = tafsirkan(fakta(simbol="hijau", kata_lunas=True, sisa_tertulis=15_000))
    assert p.status == "dp"
    assert any("kata 'lunas'" in w for w in p.peringatan)


def test_lebih_bayar():
    p = tafsirkan(fakta(simbol="hijau", bayar_tertulis=200_000))
    assert p.status == "lunas"
    assert any("melebihi harga" in w for w in p.peringatan)


def test_ukuran_tidak_diketahui():
    p = tafsirkan(fakta(ukuran=None, simbol="hijau"))
    assert p.harga is None and p.status is None
    assert p.perlu_cek
