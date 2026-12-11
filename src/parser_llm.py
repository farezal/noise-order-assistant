"""Parser LLM via API kompatibel OpenAI (LM Studio lokal, atau server lain).

Variabel lingkungan:
    LLM_BASE_URL  default http://localhost:1234/v1
    LLM_API_KEY   default lm-studio
    LLM_MODEL     wajib (identifier model, mis. qwen2.5-7b-instruct)
    LLM_DEBUG     isi 1 untuk mencetak balasan mentah model ke stderr

Pembagian kerja, supaya perbandingan dengan parser aturan adil:
- Python membersihkan karakter tak terlihat, memecah baris, mengambil nomor
  urut, serta mendeteksi simbol checklist dan kata "lunas" (fungsi yang sama
  dengan parser aturan: parser_rules.ambil_penanda). Simbol dan kata "lunas"
  dibuang dari teks sebelum dikirim ke model.
- LLM mengekstrak nama, warna, ukuran, lengan, dp/sisa/bayar. LLM TIDAK
  menentukan harga/status.
- Prompt v2 memuat contoh SINTETIS (bukan baris dari data asli mana pun).
- Keluaran LLM dinormalisasi secara deterministik (ejaan ukuran, angka < 1000
  = ribuan). Nilai yang tidak valid dicatat di `catatan_parser`, tidak ditebak.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time

from src import config
from src.parser_rules import POLA_BARIS, ambil_penanda, bersihkan

PROMPT_VERSI = "v2"

PROMPT_SISTEM = """Kamu mengekstrak data dari SATU baris rekap pre-order kaos yang ditulis admin di chat.
Format umum: nama(warna)ukuran lalu keterangan bayar. Penulisan tidak seragam.
Simbol checklist dan kata "lunas" sudah dibuang dari teks; abaikan soal status bayar.

Aturan penulisan admin:
- Warna hanya "putih" atau "hitam", biasanya di dalam kurung setelah nama.
- Ukuran ditulis bebas, huruf besar atau kecil: "s", "m", "(M)", "L", "xl", "xxxl".
  "2xl" berarti XXL, "3xl" berarti XXXL. Keluarkan salah satu dari: S, M, L, XL, XXL, XXXL.
  Huruf "s" kecil adalah ukuran S. Huruf "L" atau "l" sendirian adalah ukuran L, BUKAN lengan panjang.
- Ukuran bisa menempel dengan angka, misalnya "xxxl110k" = ukuran XXXL dan nominal 110k.
- Lengan panjang HANYA jika tertulis "ls", "LS", atau "longsleeve". Selain itu lengan "pendek".
- "dp120" atau "dp 120" = DP -> isi dp_tertulis.
- Angka yang diawali tanda minus ("-15k", "-135k", "L-50k") = SISA TAGIHAN -> isi sisa_tertulis.
  Angka bertanda minus TIDAK PERNAH masuk bayar_tertulis.
- Angka lain tanpa keterangan ("110k", "135", "(150)", "(M)70") = nominal yang sudah dibayar -> isi bayar_tertulis.
- Angka di bawah 1000 berarti ribuan rupiah: 135 = 135000. Tulis nominal dalam rupiah penuh, tanpa tanda minus.
- Field yang tidak ada di teks diisi null. JANGAN menghitung harga, status, atau sisa sendiri.

Balas HANYA dengan satu objek JSON dengan kunci:
nama, warna, ukuran, lengan, dp_tertulis, sisa_tertulis, bayar_tertulis"""

# Contoh SINTETIS: ditulis untuk prompt, sengaja tidak menyalin baris data asli.
# tests/test_parser_llm.py memastikan tidak ada yang sama dengan baris batch1.
CONTOH_SINTETIS = [
    ("budi(hitam)s", {"nama": "budi", "warna": "hitam", "ukuran": "S", "lengan": "pendek",
                      "dp_tertulis": None, "sisa_tertulis": None, "bayar_tertulis": None}),
    ("sari (putih) L -50k", {"nama": "sari", "warna": "putih", "ukuran": "L", "lengan": "pendek",
                             "dp_tertulis": None, "sisa_tertulis": 50000, "bayar_tertulis": None}),
    ("dimas(hitam)2xl ls 90", {"nama": "dimas", "warna": "hitam", "ukuran": "XXL", "lengan": "panjang",
                               "dp_tertulis": None, "sisa_tertulis": None, "bayar_tertulis": 90000}),
    ("nina(putih)(S)dp 100 -35k", {"nama": "nina", "warna": "putih", "ukuran": "S", "lengan": "pendek",
                                   "dp_tertulis": 100000, "sisa_tertulis": 35000, "bayar_tertulis": None}),
    ("tono (putih)xl(80)", {"nama": "tono", "warna": "putih", "ukuran": "XL", "lengan": "pendek",
                            "dp_tertulis": None, "sisa_tertulis": None, "bayar_tertulis": 80000}),
]

FIELD_LLM = ["nama", "warna", "ukuran", "lengan", "dp_tertulis", "sisa_tertulis", "bayar_tertulis"]

SKEMA_JSON = {
    "type": "object",
    "properties": {
        "nama": {"type": ["string", "null"]},
        "warna": {"type": ["string", "null"], "enum": ["putih", "hitam", None]},
        "ukuran": {"type": ["string", "null"], "enum": config.UKURAN + [None]},
        "lengan": {"type": "string", "enum": config.LENGAN},
        "dp_tertulis": {"type": ["integer", "null"]},
        "sisa_tertulis": {"type": ["integer", "null"]},
        "bayar_tertulis": {"type": ["integer", "null"]},
    },
    "required": FIELD_LLM,
    "additionalProperties": False,
}


def susun_pesan(teks_baris: str) -> list[dict]:
    pesan = [{"role": "system", "content": PROMPT_SISTEM}]
    for teks, jawab in CONTOH_SINTETIS:
        pesan.append({"role": "user", "content": teks})
        pesan.append({"role": "assistant", "content": json.dumps(jawab)})
    pesan.append({"role": "user", "content": teks_baris})
    return pesan


class LLMError(RuntimeError):
    """Error yang pesannya siap ditampilkan ke pengguna."""


def _pengaturan() -> tuple[str, str, str]:
    base_url = os.environ.get("LLM_BASE_URL", "http://localhost:1234/v1")
    api_key = os.environ.get("LLM_API_KEY", "lm-studio")
    model = os.environ.get("LLM_MODEL", "").strip()
    return base_url, api_key, model


def buat_client():
    try:
        from openai import OpenAI
    except ImportError as e:
        raise LLMError("Library 'openai' belum terpasang. Jalankan: pip install -r requirements.txt") from e
    base_url, api_key, _ = _pengaturan()
    return OpenAI(base_url=base_url, api_key=api_key, timeout=120, max_retries=0)


def _daftar_model(client) -> list[str]:
    try:
        return [m.id for m in client.models.list().data]
    except Exception:
        return []


def ambil_json(teks: str) -> dict:
    """Ambil objek JSON pertama dari balasan (bisa dibungkus ```json ... ``` atau teks lain)."""
    teks = teks.strip()
    blok = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", teks, re.DOTALL)
    if blok:
        teks = blok.group(1)
    else:
        awal, akhir = teks.find("{"), teks.rfind("}")
        if awal == -1 or akhir <= awal:
            raise ValueError("tidak ada objek JSON di balasan")
        teks = teks[awal: akhir + 1]
    data = json.loads(teks)
    if not isinstance(data, dict):
        raise ValueError("JSON bukan objek")
    return data


def _nominal(nilai, nama_field: str, catatan: list[str]) -> int | None:
    if nilai is None or nilai == "":
        return None
    try:
        if isinstance(nilai, str):
            nilai = re.sub(r"[^\d]", "", nilai)
        angka = abs(int(float(nilai)))
    except (TypeError, ValueError):
        catatan.append(f"LLM: {nama_field} tidak valid ({nilai!r})")
        return None
    if 0 < angka < config.BATAS_RIBUAN:
        angka *= 1000
    return angka


def normalisasi(data: dict) -> tuple[dict, list[str]]:
    """Rapikan keluaran LLM ke skema fakta mentah. Nilai tak valid -> None + catatan."""
    catatan: list[str] = []

    warna = data.get("warna")
    warna = warna.strip().lower() if isinstance(warna, str) else None
    if warna not in config.WARNA:
        if warna:
            catatan.append(f"LLM: warna tidak dikenal ({data.get('warna')!r})")
        warna = None

    ukuran_mentah = data.get("ukuran")
    ukuran = None
    if isinstance(ukuran_mentah, str) and ukuran_mentah.strip():
        ukuran = config.ALIAS_UKURAN.get(ukuran_mentah.strip().lower())
        if ukuran is None:
            catatan.append(f"LLM: ukuran tidak dikenal ({ukuran_mentah!r})")

    lengan = str(data.get("lengan") or "pendek").strip().lower()
    if lengan not in config.LENGAN:
        catatan.append(f"LLM: lengan tidak dikenal ({data.get('lengan')!r})")
        lengan = "pendek"

    nama = data.get("nama")
    fakta = {
        "nama": nama.strip() if isinstance(nama, str) and nama.strip() else None,
        "warna": warna,
        "ukuran": ukuran,
        "lengan": lengan,
        "dp_tertulis": _nominal(data.get("dp_tertulis"), "dp_tertulis", catatan),
        "sisa_tertulis": _nominal(data.get("sisa_tertulis"), "sisa_tertulis", catatan),
        "bayar_tertulis": _nominal(data.get("bayar_tertulis"), "bayar_tertulis", catatan),
    }
    return fakta, catatan


class _Pemanggil:
    """Memanggil model untuk satu baris; ingat apakah server mendukung json_schema."""

    def __init__(self, client, model: str):
        self.client = client
        self.model = model
        self.pakai_skema = True
        self.debug = os.environ.get("LLM_DEBUG") == "1"

    def _minta(self, teks_baris: str) -> str:
        from openai import BadRequestError

        pesan = susun_pesan(teks_baris)
        if self.pakai_skema:
            try:
                r = self.client.chat.completions.create(
                    model=self.model, messages=pesan, temperature=0, max_tokens=300,
                    response_format={
                        "type": "json_schema",
                        "json_schema": {"name": "fakta_pesanan", "strict": True, "schema": SKEMA_JSON},
                    },
                )
                return r.choices[0].message.content or ""
            except BadRequestError as e:
                if _model_tidak_ada(e):
                    raise
                # Server tidak mendukung structured output: pakai teks biasa.
                print(f"[parser_llm] structured output ditolak server ({e}); "
                      f"beralih ke ekstraksi JSON dari teks.", file=sys.stderr)
                self.pakai_skema = False
        r = self.client.chat.completions.create(
            model=self.model, messages=pesan, temperature=0, max_tokens=300)
        return r.choices[0].message.content or ""

    def ekstrak(self, teks_baris: str) -> tuple[dict, list[str]]:
        galat = None
        for _ in range(2):  # satu kali ulang jika JSON rusak
            balasan = self._minta(teks_baris)
            if self.debug:
                print(f"[LLM] {teks_baris!r} -> {balasan!r}", file=sys.stderr)
            try:
                return normalisasi(ambil_json(balasan))
            except (ValueError, json.JSONDecodeError) as e:
                galat = f"{e}; balasan: {balasan[:120]!r}"
        kosong = {k: None for k in ("nama", "warna", "ukuran", "dp_tertulis", "sisa_tertulis", "bayar_tertulis")}
        kosong.update(lengan="pendek")
        return kosong, [f"LLM: JSON rusak setelah 2 percobaan ({galat})"]


def _model_tidak_ada(e: Exception) -> bool:
    teks = str(e).lower()
    return "model" in teks and any(k in teks for k in ("not found", "not loaded", "does not exist", "no models"))


def parse_rekap(teks: str, client=None) -> list[dict]:
    base_url, _, model = _pengaturan()
    if client is None:
        client = buat_client()

    if not model:
        tersedia = _daftar_model(client)
        saran = f" Model yang tersedia di server: {', '.join(tersedia)}." if tersedia else ""
        raise LLMError(
            "Variabel LLM_MODEL belum diisi."
            + saran
            + " Contoh (PowerShell): $env:LLM_MODEL = \"qwen2.5-7b-instruct\""
        )

    from openai import APIConnectionError, APITimeoutError, BadRequestError, NotFoundError

    pemanggil = _Pemanggil(client, model)
    hasil = []
    daftar = [c for c in (POLA_BARIS.match(bersihkan(b)) for b in teks.splitlines()) if c]
    print(f"[parser_llm] {len(daftar)} baris, model '{model}', prompt {PROMPT_VERSI}, di {base_url}. "
          f"Panggilan pertama bisa lama jika model sedang dimuat.", file=sys.stderr)
    mulai_total = time.perf_counter()
    try:
        for i, cocok in enumerate(daftar, 1):
            teks_baris = cocok.group(2).strip()
            simbol, kata_lunas, teks_model, catatan_penanda = ambil_penanda(teks_baris)
            teks_model = re.sub(r"\s+", " ", teks_model).strip()
            mulai = time.perf_counter()
            fakta, catatan = pemanggil.ekstrak(teks_model)
            fakta.update(simbol=simbol, kata_lunas=kata_lunas)
            catatan = catatan_penanda + catatan
            print(f"[parser_llm] {i}/{len(daftar)} selesai ({time.perf_counter() - mulai:.1f} dtk)",
                  file=sys.stderr, flush=True)
            fakta.update(no=int(cocok.group(1)), teks_asli=teks_baris, catatan_parser=catatan)
            hasil.append(fakta)
        print(f"[parser_llm] total {time.perf_counter() - mulai_total:.1f} dtk", file=sys.stderr)
    except APITimeoutError as e:
        raise LLMError(f"Server LLM di {base_url} tidak menjawab dalam batas waktu. "
                       f"Model mungkin masih dimuat atau terlalu berat.") from e
    except APIConnectionError as e:
        raise LLMError(
            f"Tidak bisa terhubung ke server LLM di {base_url}. Pastikan LM Studio terbuka, "
            f"model sudah di-load, dan server lokal sudah di-Start (tab Developer)."
        ) from e
    except (NotFoundError, BadRequestError) as e:
        if isinstance(e, NotFoundError) or _model_tidak_ada(e):
            tersedia = _daftar_model(client)
            raise LLMError(
                f"Model '{model}' tidak ditemukan / belum di-load di server. "
                f"Model yang tersedia: {', '.join(tersedia) or '(tidak ada; load model dulu di LM Studio)'}."
            ) from e
        raise LLMError(f"Server LLM menolak permintaan: {e}") from e
    return hasil
