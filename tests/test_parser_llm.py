"""Test parser LLM dengan server tiruan yang kompatibel OpenAI (tanpa model sungguhan).

Server tiruan menjawab memakai parser aturan sebagai "model", jadi test ini
memeriksa PIPA-nya (HTTP, structured output, fallback, error), BUKAN kualitas
model. Akurasi model sungguhan hanya bisa diukur di LM Studio.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from src import parser_llm
from src.parser_llm import LLMError, ambil_json, normalisasi
from src.parser_rules import parse_baris

DATA = Path(__file__).resolve().parent.parent / "data"
KUNCI_FAKTA = parser_llm.FIELD_LLM


class _Handler(BaseHTTPRequestHandler):
    mode = "skema_ok"
    permintaan: list = []

    def log_message(self, *a):
        pass

    def _kirim(self, kode, data):
        body = json.dumps(data).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._kirim(200, {"object": "list", "data": [{"id": "model-tiruan", "object": "model"}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).permintaan.append(req)
        if req["model"] != "model-tiruan":
            return self._kirim(404, {"error": {"message": f"Model {req['model']} not found"}})
        if self.mode == "tolak_skema" and "response_format" in req:
            return self._kirim(400, {"error": {"message": "response_format json_schema not supported"}})
        baris = req["messages"][-1]["content"]
        fakta = parse_baris(f"1. {baris}")
        isi = json.dumps({k: fakta[k] for k in KUNCI_FAKTA})
        if self.mode == "tolak_skema":
            isi = f"Berikut hasilnya:\n```json\n{isi}\n```"
        elif self.mode == "rusak":
            isi = "maaf saya tidak bisa {"
        self._kirim(200, {
            "id": "x", "object": "chat.completion", "created": 0, "model": req["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": isi}}],
        })


@pytest.fixture
def server(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    _Handler.permintaan = []
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{srv.server_port}/v1")
    monkeypatch.setenv("LLM_MODEL", "model-tiruan")
    yield _Handler
    srv.shutdown()


def _rekap():
    return (DATA / "rekap_batch1.txt").read_text(encoding="utf-8")


def test_structured_output_dipakai(server):
    server.mode = "skema_ok"
    hasil = parser_llm.parse_rekap(_rekap())
    assert len(hasil) == 15
    req = server.permintaan[0]
    assert req["temperature"] == 0
    assert req["response_format"]["type"] == "json_schema"
    g = next(f for f in hasil if f["no"] == 6)
    assert (g["dp_tertulis"], g["sisa_tertulis"], g["simbol"]) == (120_000, 15_000, "ungu")


def test_fallback_jika_server_menolak_skema(server):
    server.mode = "tolak_skema"
    hasil = parser_llm.parse_rekap(_rekap())
    assert len(hasil) == 15
    assert hasil[3]["ukuran"] == "XXXL" and hasil[3]["bayar_tertulis"] == 110_000
    # Setelah ditolak sekali, permintaan berikutnya tidak lagi memakai skema.
    assert "response_format" not in server.permintaan[-1]


def test_skema_sama_dengan_parser_aturan(server):
    from src.parser_rules import parse_rekap as parse_aturan
    server.mode = "skema_ok"
    llm = parser_llm.parse_rekap(_rekap())
    aturan = parse_aturan(_rekap())
    assert [set(f) for f in llm] == [set(f) for f in aturan]


def test_json_rusak_jadi_catatan_bukan_crash(server):
    server.mode = "rusak"
    hasil = parser_llm.parse_rekap("1. budi(putih)m✅")
    assert hasil[0]["ukuran"] is None
    assert any("JSON rusak" in c for c in hasil[0]["catatan_parser"])
    assert len(server.permintaan) == 2  # satu kali ulang


def test_model_tidak_ditemukan(server, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "salah-ketik")
    with pytest.raises(LLMError, match="tidak ditemukan.*model-tiruan"):
        parser_llm.parse_rekap("1. budi(putih)m✅")


def test_llm_model_kosong(server, monkeypatch):
    monkeypatch.delenv("LLM_MODEL")
    with pytest.raises(LLMError, match="LLM_MODEL belum diisi.*model-tiruan"):
        parser_llm.parse_rekap("1. budi(putih)m✅")


def test_server_mati(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LLM_MODEL", "apa-saja")
    with pytest.raises(LLMError, match="Tidak bisa terhubung"):
        parser_llm.parse_rekap("1. budi(putih)m✅")


def test_ambil_json_dari_teks_bebas():
    assert ambil_json('oke ```json\n{"a": 1}\n``` selesai') == {"a": 1}
    assert ambil_json('hasil: {"a": 2}') == {"a": 2}
    with pytest.raises(ValueError):
        ambil_json("tidak ada json")


def test_normalisasi_keluaran_model():
    fakta, catatan = normalisasi({
        "nama": "omel", "warna": "Hitam", "ukuran": "3xl", "lengan": "pendek",
        "dp_tertulis": None, "sisa_tertulis": -35, "bayar_tertulis": "110k",
    })
    assert fakta["warna"] == "hitam" and fakta["ukuran"] == "XXXL"
    assert fakta["sisa_tertulis"] == 35_000 and fakta["bayar_tertulis"] == 110_000
    assert catatan == []
    fakta, catatan = normalisasi({"warna": "merah", "ukuran": "jumbo", "lengan": "setengah"})
    assert fakta["warna"] is None and fakta["ukuran"] is None and fakta["lengan"] == "pendek"
    assert len(catatan) == 3


def test_simbol_dan_lunas_dideteksi_python_bukan_model(server):
    server.mode = "skema_ok"
    hasil = parser_llm.parse_rekap(_rekap())
    terkirim = [r["messages"][-1]["content"] for r in server.permintaan]
    assert not any("\u2705" in t or "\u2611" in t or "lunas" in t.lower() for t in terkirim)
    assert "simbol" not in parser_llm.SKEMA_JSON["properties"]
    assert "kata_lunas" not in parser_llm.SKEMA_JSON["properties"]
    per_no = {f["no"]: f for f in hasil}
    assert per_no[3]["simbol"] == "hijau" and per_no[3]["kata_lunas"] is False
    assert per_no[6]["simbol"] == "ungu"
    assert per_no[12]["simbol"] == "tidak_ada"
    assert per_no[1]["kata_lunas"] is True


def test_contoh_prompt_sintetis_tidak_menyalin_data_asli():
    from src.parser_rules import parse_rekap as parse_aturan
    asli = parse_aturan(_rekap())
    teks_asli = {f["teks_asli"].lower() for f in asli}
    nama_asli = {f["nama"].lower() for f in asli}
    for teks, jawab in parser_llm.CONTOH_SINTETIS:
        assert teks.lower() not in teks_asli
        assert jawab["nama"] not in nama_asli
        assert set(jawab) == set(parser_llm.FIELD_LLM)


def test_contoh_prompt_konsisten_dengan_parser_aturan():
    """Jawaban contoh sintetis harus sesuai aturan admin (dicek dengan parser aturan)."""
    for teks, jawab in parser_llm.CONTOH_SINTETIS:
        f = parse_baris(f"1. {teks}")
        assert {k: f[k] for k in parser_llm.FIELD_LLM} == jawab, teks


def test_pesan_memuat_contoh_sebelum_baris(server):
    pesan = parser_llm.susun_pesan("x(putih)m")
    assert pesan[0]["role"] == "system"
    assert len(pesan) == 2 + 2 * len(parser_llm.CONTOH_SINTETIS)
    assert pesan[-1] == {"role": "user", "content": "x(putih)m"}
