# Log eksperimen parser LLM

Setiap run dicatat apa adanya. Run pada `rekap_batch1` = data PENGEMBANGAN
(contoh di prompt sistem diambil dari batch ini), bukan akurasi sistem.

## Run 1 — 2026-12-09

- Model: `qwen2.5-7b-instruct-1m` (varian konteks 1M; BUKAN Qwen2.5-7B-Instruct biasa seperti di brief), kuantisasi dilaporkan pemilik: Q4_K_M
- Server: LM Studio 0.4.30 desktop, Windows 11, RTX 3060 12GB
- Jalur keluaran: structured output `json_schema` diterima server (pesan fallback tidak muncul)
- Prompt: versi commit 559ba53 (belum diubah setelah melihat hasil ini)
- Kecepatan: 137,2 dtk untuk 15 baris (~9 dtk/baris). Lambat untuk 7B Q4 di GPU 12GB; dugaan: offload GPU/context length belum diperiksa.

| Metrik | Parser aturan | Parser LLM (run 1) |
| --- | --- | --- |
| Akurasi per pesanan | 15/15 | 9/15 |
| warna | 15/15 | 15/15 |
| ukuran | 15/15 | 12/15 |
| lengan | 15/15 | 14/15 |
| harga | 15/15 | 13/15 |
| dibayar | 15/15 | 9/15 |
| sisa | 15/15 | 10/15 |
| status | 15/15 | 12/15 |
| Rekap produksi cocok | ya | tidak |
| Total sisa tagihan (kunci Rp335.000) | Rp335.000 | Rp185.000 |
| Kesalahan catat terdeteksi | 4/4 | 4/4 |
| Alarm palsu (dari 11 baris benar) | 0 | 6 |

Selisih per baris (dari output evaluate.py):

| no | teks | hasil LLM | kunci |
| --- | --- | --- | --- |
| 5 | `s✅` | ukuran M; dibayar ?; status dp | S; 135.000; lunas |
| 7 | `L✅` | ukuran M; lengan panjang; harga 150.000 | L; pendek; 135.000 |
| 9 | `ls (M)70 ✅` | dibayar ?; sisa ? | 70.000; 80.000 |
| 11 | `s lunas ✅` | ukuran ?; status ? | S; lunas |
| 12 | `L-135k` | dibayar 135.000; status lunas | 0; belum |
| 13 | `M -35k` | dibayar 35.000; sisa 100.000 | 100.000; 35.000 |

Dugaan (belum diverifikasi; perlu LLM_DEBUG=1 untuk melihat balasan mentah):
- `dibayar ?` + status dp pada no 5 dan 9 hanya terjadi bila simbol terbaca "ungu" tanpa nominal -> model salah membaca ✅.
- No 12 dan 13: angka bertanda minus masuk ke `bayar_tertulis`, bukan `sisa_tertulis`.
- Ukuran huruf kecil "s" dan "L" salah dibaca (M / tidak ada / dianggap lengan panjang).

Catatan risiko: kesalahan LLM condong ke arah berbahaya (tagihan Rp135.000 no 12 terbaca lunas;
total sisa kurang Rp150.000). 4/4 deteksi tetap tercapai, tetapi dengan 6 alarm palsu,
jadi angka 4/4 di sini tidak sebanding dengan 4/4 parser aturan.

### Diagnosis run 1 (dari LLM_DEBUG=1, balasan mentah model)

Semua balasan berupa JSON valid; normalisasi kode tidak mengubah makna. Kesalahan berasal dari model:

| Jenis kesalahan | Baris | Keterangan |
| --- | --- | --- |
| Simbol ✅ salah baca | 3, 4, 5, 7, 9, 10, 11, 15 | Hanya 4 dari 12 baris ✅ terbaca "hijau" (1, 2, 8, 14). Terbaca "ungu" atau "tidak_ada". |
| kata_lunas halusinasi | 3, 4, 7, 10 | true padahal tidak ada kata "lunas". |
| Ukuran salah | 5 (s->M), 7 (L->M + lengan panjang), 11 (s->null) | |
| Tanda minus hilang | 12 (-135k), 13 (-35k) | Masuk ke bayar_tertulis, bukan sisa_tertulis. Baris 6 (dp + sisa) benar. |
| Nominal terlewat | 9 (`(M)70`) | bayar_tertulis null. |

Banyak salah baca simbol tidak mengubah status akhir karena nominal lebih dipercaya, tetapi
menghasilkan 6 alarm palsu. Alarm palsu itu juga yang membuat sebagian kesalahan LLM terlihat.
`✅` di log hanyalah tampilan stderr Windows (cp1252), bukan masalah input ke model.

## Perubahan prompt v2 (satu putaran tuning pada batch1, lalu DIBEKUKAN)

Diputuskan setelah melihat diagnosis run 1 pada batch1 (data pengembangan). Setelah ini,
prompt dan parser tidak diubah lagi sebelum uji buta.

1. Simbol checklist dan kata "lunas" dideteksi Python (`parser_rules.ambil_penanda`, dipakai kedua parser)
   dan dibuang dari teks yang dikirim ke model. Alasan: pencocokan karakter; model salah pada 8/12 baris ✅.
2. Skema keluaran LLM tinggal 7 field: nama, warna, ukuran, lengan, dp/sisa/bayar.
3. Aturan diperjelas: "s" kecil = S; "L" sendirian = ukuran, bukan lengan panjang; angka bertanda minus
   tidak pernah masuk bayar_tertulis.
4. Lima contoh few-shot SINTETIS (nama dan teks tidak ada di batch1; dijaga oleh test).
   Catatan jujur: pola contoh (mis. "L -50k", "xl(80)") sengaja menyasar kesalahan run 1, jadi hasil v2
   pada batch1 adalah hasil yang DITUNING pada batch1.
5. max_tokens=300.

Run 1 tetap menjadi angka "LLM murni, tanpa tuning".

## Run 2a — 2026-12-09 (prompt v2, DITUNING pada batch1)

- Model: `qwen2.5-7b-instruct-1m` (sama dengan run 1), LM Studio 0.4.30, RTX 3060 12GB
- Kode: commit 50ae441 (prompt v2). Pemilik memastikan 47 test lulus di Windows sebelum run.

| Metrik | Parser aturan | LLM run 1 (murni) | LLM run 2a (v2, dituning) |
| --- | --- | --- | --- |
| Akurasi per pesanan | 15/15 | 9/15 | 15/15 |
| Total sisa tagihan (kunci Rp335.000) | Rp335.000 | Rp185.000 | Rp335.000 |
| Rekap produksi cocok | ya | tidak | ya |
| Kesalahan catat terdeteksi | 4/4 | 4/4 | 4/4 |
| Alarm palsu (dari 11) | 0 | 6 | 0 |

Cara membaca: 15/15 pada run 2a TIDAK menunjukkan LLM setara parser aturan. Perubahan v2
(simbol/lunas dideteksi Python + aturan dan contoh yang menyasar kesalahan run 1) disusun
sambil melihat batch1, persis seperti aturan parser regex. Keduanya kini sama-sama "lulus
ujian yang soalnya sudah dilihat". Perbandingan yang sah hanya pada data uji buta.

Kontribusi terbesar kemungkinan dari deteksi simbol deterministik (8 dari 12 baris ✅ salah
pada run 1), tetapi ini belum dipisahkan secara eksperimen (tidak ada run ablasi).

STATUS: prompt v2 dan parser aturan DIBEKUKAN mulai commit ini. Perubahan apa pun setelah
melihat data uji buta membuat data itu tidak buta lagi.

Waktu run 2a: 104,6 dtk untuk 15 baris (~7 dtk/baris; run 1: 137,2 dtk). Lebih cepat karena
keluaran lebih pendek (7 field), tetapi masih lambat; GPU offload/context length belum diperiksa.

## Keputusan model untuk uji buta (2026-12-09, SEBELUM data uji buta ada)

Pemilik memilih `qwen2.5-7b-instruct-1m` + prompt v2 (commit d7f55be). Run 2b dengan
Qwen2.5-7B-Instruct biasa tidak dijalankan. Keputusan ini tidak boleh diubah setelah melihat
data uji buta.
