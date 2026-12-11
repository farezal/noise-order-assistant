"""Bandingkan hasil parser + logika dengan kunci jawaban.

Contoh:
    python evaluate.py data/rekap_batch1.txt data/kunci_batch1.csv
    python evaluate.py data/rekap_batch1.txt data/kunci_batch1.csv --parser llm
    python evaluate.py data/rekap_batch1.txt data/kunci_batch1.csv --json hasil_eval.json

Catatan: angka pada batch yang dipakai untuk menyusun aturan parser adalah
AKURASI PENGEMBANGAN, bukan akurasi sistem.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter

from main import ambil_parser, baca_teks
from src.logic import Pesanan, rupiah, tafsirkan_semua

FIELD = ["warna", "ukuran", "lengan", "harga", "dibayar", "sisa", "status"]
FIELD_ANGKA = {"harga", "dibayar", "sisa"}


def baca_kunci(path: str) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        baris = list(csv.DictReader(f))
    for b in baris:
        b["no"] = int(b["no"])
        for k in FIELD_ANGKA:
            b[k] = int(b[k]) if b[k] not in ("", None) else None
        b["salah_catat"] = int(b.get("salah_catat") or 0)
        b["warna"] = (b["warna"] or "").strip().lower() or None
        b["ukuran"] = (b["ukuran"] or "").strip().upper() or None
    return baris


def evaluasi(pesanan: list[Pesanan], kunci: list[dict]) -> dict:
    hasil_per_no = {p.no: p for p in pesanan}
    kunci_per_no = {k["no"]: k for k in kunci}

    benar_field = Counter()
    pesanan_benar = 0
    selisih: list[dict] = []
    hilang = sorted(set(kunci_per_no) - set(hasil_per_no))
    tambahan = sorted(set(hasil_per_no) - set(kunci_per_no))

    deteksi_benar, salah_catat_total = 0, 0
    alarm_palsu, baris_benar_total = 0, 0

    for no, k in sorted(kunci_per_no.items()):
        p = hasil_per_no.get(no)
        if k["salah_catat"]:
            salah_catat_total += 1
        else:
            baris_benar_total += 1
        if p is None:
            continue
        semua_benar = True
        for f in FIELD:
            if getattr(p, f) == k[f]:
                benar_field[f] += 1
            else:
                semua_benar = False
                selisih.append({"no": no, "field": f, "hasil": getattr(p, f), "kunci": k[f]})
        pesanan_benar += semua_benar
        if k["salah_catat"] and p.perlu_cek:
            deteksi_benar += 1
        if not k["salah_catat"] and p.perlu_cek:
            alarm_palsu += 1

    n = len(kunci)
    produksi_hasil = Counter((p.warna, p.ukuran, p.lengan) for p in pesanan)
    produksi_kunci = Counter((k["warna"], k["ukuran"], k["lengan"]) for k in kunci)

    sisa_hasil = sum(p.sisa for p in pesanan if p.sisa is not None)
    sisa_kunci = sum(k["sisa"] for k in kunci if k["sisa"] is not None)

    return {
        "jumlah_kunci": n,
        "jumlah_hasil": len(pesanan),
        "hilang": hilang,
        "tambahan": tambahan,
        "pesanan_benar": pesanan_benar,
        "akurasi_field": {f: benar_field[f] for f in FIELD},
        "produksi_cocok": produksi_hasil == produksi_kunci,
        "produksi_selisih": {
            str(key): {"hasil": produksi_hasil[key], "kunci": produksi_kunci[key]}
            for key in set(produksi_hasil) | set(produksi_kunci)
            if produksi_hasil[key] != produksi_kunci[key]
        },
        "sisa_hasil": sisa_hasil,
        "sisa_kunci": sisa_kunci,
        "salah_catat_terdeteksi": deteksi_benar,
        "salah_catat_total": salah_catat_total,
        "alarm_palsu": alarm_palsu,
        "baris_benar_total": baris_benar_total,
        "selisih": selisih,
    }


def _persen(a: int, b: int) -> str:
    return f"{a}/{b} ({a / b:.0%})" if b else f"{a}/{b}"


def format_evaluasi(h: dict, label: str) -> str:
    n = h["jumlah_kunci"]
    out = [f"=== EVALUASI: {label} ==="]
    out.append(f"Baris kunci: {n}, baris hasil parser: {h['jumlah_hasil']}")
    if h["hilang"]:
        out.append(f"Baris tidak terbaca parser: {h['hilang']}")
    if h["tambahan"]:
        out.append(f"Baris tambahan (tidak ada di kunci): {h['tambahan']}")
    out.append(f"Akurasi per pesanan (7 field benar): {_persen(h['pesanan_benar'], n)}")
    out.append("Akurasi per field:")
    for f, b in h["akurasi_field"].items():
        out.append(f"  {f:<8} {_persen(b, n)}")
    out.append(f"Rekap produksi cocok: {'ya' if h['produksi_cocok'] else 'TIDAK'}")
    for key, v in h["produksi_selisih"].items():
        out.append(f"  {key}: hasil {v['hasil']}, kunci {v['kunci']}")
    out.append(
        f"Total sisa tagihan: hasil {rupiah(h['sisa_hasil'])}, kunci {rupiah(h['sisa_kunci'])}"
        f" -> {'sama' if h['sisa_hasil'] == h['sisa_kunci'] else 'BERBEDA'}"
    )
    out.append(
        f"Kesalahan catat terdeteksi (salah_catat=1 diberi peringatan): "
        f"{_persen(h['salah_catat_terdeteksi'], h['salah_catat_total'])}"
    )
    out.append(
        f"Peringatan pada baris yang sebenarnya benar (alarm palsu): "
        f"{h['alarm_palsu']} dari {h['baris_benar_total']}"
    )
    if h["selisih"]:
        out.append("Selisih per field:")
        for s in h["selisih"]:
            out.append(f"  no {s['no']:>3} {s['field']:<8} hasil={s['hasil']!r} kunci={s['kunci']!r}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluasi parser terhadap kunci jawaban")
    ap.add_argument("rekap")
    ap.add_argument("kunci")
    ap.add_argument("--parser", choices=["rules", "llm"], default="rules")
    ap.add_argument("--json", metavar="FILE", help="simpan hasil evaluasi ke JSON")
    args = ap.parse_args(argv)

    for aliran in (sys.stdout, sys.stderr):  # emoji di konsol/berkas Windows
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(encoding="utf-8")

    try:
        fakta = ambil_parser(args.parser)(baca_teks(args.rekap))
    except RuntimeError as e:  # LLMError: pesan sudah siap dibaca
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    pesanan = tafsirkan_semua(fakta)
    hasil = evaluasi(pesanan, baca_kunci(args.kunci))
    print(format_evaluasi(hasil, f"parser={args.parser}, data={args.rekap}"))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(hasil, f, ensure_ascii=False, indent=2, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
