# Noise* Order Assistant

Mengubah rekap pre-order kaos yang ditulis bebas di chat menjadi rekap produksi, ringkasan
keuangan, daftar tagihan, peringatan salah catat, dan pesan tagihan WhatsApp siap kirim.

Proyek pribadi untuk brand streetwear Noise* (sistem pre-order, pesanan direkap admin di chat).

## Masalah

Admin menulis rekap dengan format yang tidak seragam:

```
4. omel(hitam)xxxl110k✅
6. gilang (putih)M☑️dp120 -15k
9. erda(putih) ls (M)70 ✅
13. iruz(putih)M -35k
```

Akibatnya rekap ukuran dan sisa tagihan dihitung manual, dan simbol status pembayaran sering
salah. Pada batch asli "first art", 4 dari 15 baris salah simbol, termasuk Rp150.000 sisa
tagihan yang tercatat seolah lunas (baris 4, 9, 10).

## Cara kerja

```
teks rekap -> parser -> fakta mentah -> logika harga & status -> validasi -> rekap, tagihan, pesan WA
```

- **Dua parser, satu kontrak.** Parser aturan (regex, `src/parser_rules.py`) dan parser LLM
  (`src/parser_llm.py`, API kompatibel OpenAI, mis. LM Studio lokal) menghasilkan *fakta mentah*
  dengan skema yang sama, tanpa menafsirkan status. Dengan begitu keduanya bisa dibandingkan adil.
- **Penafsiran hanya di satu tempat** (`src/logic.py`): harga dari daftar harga, uang masuk dari
  nominal tertulis (sisa > DP > nominal > simbol), status dari uang masuk.
- **Nominal lebih dipercaya daripada simbol.** Jika simbol tidak cocok dengan nominal, status
  diambil dari nominal dan baris diberi peringatan untuk admin. Tidak ada perbaikan diam-diam.
- **Hal yang cukup dicocokkan per karakter tidak diserahkan ke LLM.** Simbol ✅/☑️ dan kata
  "lunas" dideteksi Python untuk kedua parser; LLM hanya mengekstrak nama, warna, ukuran,
  lengan, dan nominal. (Keputusan ini diambil setelah LLM salah membaca ✅ pada 8 dari 12 baris; lihat Hasil.)

## Cara menjalankan

Python 3.10+ (diuji di Linux Python 3.13 dan Windows 11 Python 3.14).

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q
```

Rekap, tagihan, dan ekspor:

```
python main.py data/rekap_batch1_anon.txt
python main.py data/rekap_batch1_anon.txt --tagihan-wa --ringkas
python main.py data/rekap_batch1_anon.txt --csv hasil_pesanan.csv --csv-tagihan hasil_tagihan.csv
python main.py -        # tempel rekap, lalu Ctrl+Z Enter (Windows) / Ctrl+D (Linux)
```

- `--csv`: satu baris per pesanan (bisa diimpor ke Google Sheets: File > Import).
- `--tagihan-wa`: pesan per pembeli yang belum lunas, digabung per nama, dengan link
  `https://wa.me/?text=...` (nomor HP tidak disimpan; admin memilih kontak di WhatsApp).
  Pembeli yang pesanannya berperingatan ditandai **CEK DULU**.

Parser LLM (LM Studio: load model, Model Server > Start; disarankan Context Length 4096, GPU offload maksimal):

```
$env:LLM_MODEL = "qwen2.5-7b-instruct-1m"      # identifier dari GET http://localhost:1234/v1/models
python main.py data/rekap_batch1_anon.txt --parser llm
```

Variabel: `LLM_BASE_URL` (default `http://localhost:1234/v1`), `LLM_API_KEY` (default `lm-studio`),
`LLM_MODEL` (wajib), `LLM_DEBUG=1` (cetak balasan mentah model).

Evaluasi:

```
python evaluate.py data/rekap_batch1.txt data/kunci_batch1.csv [--parser llm]
python cek_kunci.py data/kunci_uji_buta.csv data/uji_buta.txt
python bandingkan.py data/uji_buta.txt data/kunci_uji_buta.csv --simpan hasil_uji_buta.md
```

## Hasil evaluasi

### Data pengembangan (batch "first art", 15 pesanan)

**Ini bukan akurasi sistem.** Aturan parser regex dan prompt LLM v2 disusun sambil melihat
batch ini, jadi angka di bawah adalah akurasi pengembangan.

| Metrik | Parser aturan | LLM run 1 (prompt v1, tanpa tuning) | LLM run 2a (prompt v2, dituning pada batch ini) |
| --- | --- | --- | --- |
| Akurasi per pesanan (7 field benar) | 15/15 | 9/15 | 15/15 |
| Total sisa tagihan (kunci Rp335.000) | Rp335.000 | Rp185.000 | Rp335.000 |
| Rekap produksi cocok | ya | tidak | ya |
| Salah catat terdeteksi | 4/4 | 4/4 | 4/4 |
| Alarm palsu (dari 11 baris benar) | 0 | 6 | 0 |
| Waktu 15 baris | < 0,1 dtk | 137 dtk | 105 dtk |

LLM: `qwen2.5-7b-instruct-1m` (varian konteks 1M dari Qwen2.5-7B-Instruct), kuantisasi Q4_K_M,
LM Studio 0.4.30, RTX 3060 12 GB, `temperature=0`, structured output JSON schema.

Yang bisa disimpulkan dari tabel ini:

- **Run 1** adalah satu-satunya angka LLM tanpa tuning. Kesalahannya condong ke arah berbahaya:
  angka bertanda minus (`-135k`) terbaca sebagai uang masuk, sehingga tagihan Rp135.000
  terbaca lunas dan total sisa kurang Rp150.000. Simbol ✅ salah dibaca pada 8 dari 12 baris.
- **4/4 pada run 1 tidak sebanding** dengan 4/4 parser aturan: dicapai bersama 6 alarm palsu.
- **15/15 pada run 2a tidak berarti LLM setara parser aturan.** Perbaikan v2 (simbol dideteksi
  Python, aturan dan 5 contoh sintetis yang menyasar kesalahan run 1) disusun dari batch ini.
  Kontribusi masing-masing perubahan belum dipisahkan (tidak ada run ablasi).

Log lengkap, termasuk balasan mentah model: [`docs/eksperimen_llm.md`](docs/eksperimen_llm.md).

### Data uji buta

**Belum ada.** Rekap batch lain beserta kunci jawaban dari catatan pembayaran sedang diminta
dari admin Noise* (target minimal 50 pesanan). Parser aturan dan prompt LLM v2 dibekukan sebelum
data itu dilihat (commit `d7f55be`); model dipilih sebelumnya (`qwen2.5-7b-instruct-1m`).
Prosedur: [`docs/panduan_uji_buta.md`](docs/panduan_uji_buta.md).

| Metrik | Parser aturan | Parser LLM |
| --- | --- | --- |
| Akurasi per pesanan | belum diuji | belum diuji |

## Batasan

- **Akurasi belum diketahui.** Satu-satunya data berlabel adalah 15 pesanan yang juga dipakai
  untuk menyusun kedua parser.
- **Parser aturan rapuh terhadap format baru** (urutan field lain, singkatan baru, nama dengan
  tanda kurung). Baris yang tidak terbaca ditandai, tidak ditebak, tetapi tetap perlu admin.
- **Validasi hanya menangkap ketidakcocokan simbol vs nominal.** Jika simbol dan nominal sama-sama
  salah tapi konsisten, atau satu pesanan lupa ditulis, sistem tidak tahu.
- **Pengelompokan tagihan per nama panggilan**: dua pembeli dengan nama sama akan digabung.
  Nomor pesanan ditampilkan supaya admin bisa memeriksa.
- **Parser LLM lambat** (~7 dtk/baris di RTX 3060; penyebab belum diperiksa) dan bergantung pada
  dukungan structured output di server; jika ditolak, ada fallback ekstraksi JSON dari teks.
- Link `wa.me/?text=` tanpa nomor belum diuji di semua perangkat.

## Rencana pengembangan

1. Uji buta (sedang berjalan), lalu laporkan perbandingan apa adanya.
2. Mode hibrida: parser aturan sebagai utama, LLM hanya untuk baris yang tidak terbaca atau
   sebagai pemeriksa kedua (beda hasil -> peringatan). Manfaatnya perlu dibuktikan di data uji buta.
3. Ablasi prompt v2 untuk mengetahui perubahan mana yang berpengaruh.
4. Draf balasan DM Instagram dari FAQ dan katalog (RAG sederhana).
5. Antarmuka tempel-lalu-klik untuk admin (mis. halaman web lokal) alih-alih CLI.

## Struktur

```
main.py            CLI rekap, tagihan, ekspor
evaluate.py        bandingkan hasil dengan kunci jawaban
bandingkan.py      tabel parser aturan vs LLM + sidik jari kode
cek_kunci.py       periksa format/konsistensi kunci jawaban
samarkan.py        samarkan nama pembeli
src/config.py      harga, ukuran, warna, simbol
src/parser_rules.py, src/parser_llm.py, src/logic.py, src/rekap.py, src/tagihan.py
data/              rekap & kunci (lihat Privasi)
docs/              log eksperimen, panduan uji buta, skrip demo
tests/             64 test (pytest)
```

## Privasi

Rekap asli berisi nama panggilan pembeli. Untuk contoh dan demo dipakai versi tersamar
(`data/*_anon.*`, dibuat dengan `samarkan.py`). Sebelum repo dipublikasikan: hapus file berisi
nama asli **dari seluruh riwayat git** (atau mulai repo publik baru hanya dengan data tersamar),
dan pastikan pemilik Noise* mengizinkan. Nomor HP dan alamat pembeli tidak pernah disimpan.


