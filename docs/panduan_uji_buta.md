# Panduan data uji buta (Tahap 4)

Tujuan: mengukur parser aturan dan parser LLM pada data yang **belum pernah dilihat**
saat keduanya disusun. Hanya angka dari data ini yang boleh dipakai sebagai "akurasi" di README dan CV.

## Siapa yang menulis

- Rekap: salinan rekap pre-order **asli** dari admin Noise* (batch berikutnya, atau batch lama
  yang belum pernah dipakai di proyek ini). Bukan ditulis ulang, bukan dibuat Farezal, bukan dibuat AI.
- Kunci jawaban: ditulis **admin** dari catatan pembayaran yang sebenarnya (mutasi rekening/bukti transfer),
  bukan dari output program ini dan bukan dari simbol di rekap.

## Berapa banyak

Minimal **50 pesanan**. Dengan 15 pesanan, satu kesalahan = ~7 poin persen; selisih kecil antara
dua parser tidak bermakna. Boleh gabungan beberapa batch: salin ke satu file, nomor urut tetap
unik (mis. lanjutkan 16, 17, ... atau beri nomor ulang 1..n di rekap DAN kunci).

## File

1. `data/uji_buta.txt`: tempel rekap apa adanya (termasuk emoji dan salah ketik). Contoh format: `data/template_uji_buta.txt`.
2. `data/kunci_uji_buta.csv`: satu baris per pesanan, kolom sama persis dengan `data/template_kunci_uji_buta.csv`:

| Kolom | Isi |
| --- | --- |
| no | nomor urut, sama dengan di rekap |
| nama | nama panggilan |
| warna | putih / hitam |
| ukuran | S / M / L / XL / XXL / XXXL |
| lengan | pendek / panjang |
| harga | rupiah penuh, mis. 150000 |
| dibayar | uang yang benar-benar sudah masuk, rupiah penuh |
| sisa | harga - dibayar |
| status | lunas / dp / belum (dari uang yang masuk, bukan dari simbol) |
| salah_catat | 1 jika simbol di rekap tidak sesuai kenyataan, selain itu 0 |

Bisa diisi di Google Sheets lalu **File > Download > CSV**.

## Urutan menjalankan

```
python cek_kunci.py data/kunci_uji_buta.csv data/uji_buta.txt
python bandingkan.py data/uji_buta.txt data/kunci_uji_buta.csv --simpan hasil_uji_buta.md
```

`cek_kunci.py` tidak memakai parser; aman dijalankan lebih dulu untuk menemukan salah ketik di kunci.
Memperbaiki salah ketik di KUNCI boleh; mengubah PARSER atau PROMPT setelah melihat data ini tidak boleh.

## Aturan kejujuran

- Parser aturan dan prompt LLM v2 dibekukan di commit d7f55be (lihat `docs/eksperimen_llm.md`).
  Sidik jari kode tercetak di laporan `bandingkan.py`.
- Jika parser/prompt diubah setelah melihat data ini, data ini tidak lagi buta: laporkan hasil
  sebelum perubahan, lalu minta data uji baru untuk versi berikutnya.
- Laporkan hasilnya apa adanya, termasuk jika parser aturan atau LLM jauh lebih buruk dari batch1.

## Privasi

Data berisi nama panggilan asli. Jangan publikasikan repo sebelum nama disamarkan
(pembeli_01, ...) dan pemilik Noise* mengizinkan. Jangan menambahkan nomor HP atau alamat.
