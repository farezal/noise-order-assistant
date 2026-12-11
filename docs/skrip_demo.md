# Skrip demo (~2 menit)

Pakai data tersamar (`data/rekap_batch1_anon.txt`). Jangan tampilkan file berisi nama asli di video.

## Persiapan (sebelum merekam)

- Terminal PowerShell: font besar (Ctrl+scroll), lebar ~120 kolom, di folder proyek, `.venv` aktif.
- Buka `data/rekap_batch1_anon.txt` di Notepad, Ctrl+A, Ctrl+C (siap ditempel).
- Latihan sekali penuh. Cek bahwa emoji ✅ dan ☑️ tampil benar setelah ditempel ke terminal.
  Jika tidak (tergantung font/konsol), pakai jalur cadangan: `python main.py data/rekap_batch1_anon.txt`.
- JANGAN memakai `Get-Content file | python main.py -` di Windows PowerShell 5.1: emoji bisa
  berubah menjadi `?` di pipa dan simbol tidak terbaca.

## Alur

| Waktu | Layar | Narasi |
| --- | --- | --- |
| 0:00–0:15 | Notepad berisi rekap | "Ini rekap pre-order asli dari admin, nama sudah disamarkan. Formatnya bebas: ukuran menempel ke angka, ada DP, ada minus untuk sisa, dan simbol centang yang sering salah." |
| 0:15–0:30 | `python main.py -` → tempel → Enter → Ctrl+Z → Enter | "Saya tempel apa adanya ke program." |
| 0:30–0:50 | Bagian REKAP PRODUKSI dan KEUANGAN | "Langsung keluar rekap ukuran untuk produksi: M 8, S 2, dan seterusnya. Nilai pesanan Rp2.075.000, uang masuk Rp1.740.000, sisa Rp335.000." |
| 0:50–1:10 | DAFTAR TAGIHAN | "Ini yang masih harus ditagih, dengan sisa per pesanan." |
| 1:10–1:35 | PERLU DICEK ADMIN | "Bagian terpenting: empat baris ini simbolnya tidak cocok dengan nominal. Tiga diberi centang lunas padahal baru bayar sebagian; totalnya Rp150.000 yang tercatat lunas. Program tidak memperbaiki diam-diam, tapi menandai untuk dicek admin." |
| 1:35–1:55 | `python main.py data/rekap_batch1_anon.txt --tagihan-wa --ringkas` | "Untuk penagihan, satu pesan per pembeli. Pembeli 04 punya dua pesanan, jadi digabung. Yang berasal dari baris bermasalah ditandai CEK DULU." |
| 1:55–2:05 | (opsional) buka satu link wa.me dari `--csv-tagihan` | "Linknya membuka WhatsApp dengan pesan terisi; nomor HP tidak disimpan." |
| 2:05–2:15 | README bagian Hasil | "Saya juga membandingkan parser aturan dengan LLM lokal. Tanpa tuning, LLM salah membaca minus sebagai uang masuk. Perbandingan yang adil sedang menunggu data uji buta." |

## Yang tidak boleh dikatakan

- "Akurasi 100%". 15/15 adalah akurasi pengembangan pada data yang dipakai menyusun parser.
- "Sistem menemukan 4 kesalahan" tanpa konteks. Kesalahan itu sudah ditemukan admin;
  yang benar: "validasi otomatis menandai keempat kesalahan yang sebelumnya ditemukan manual, tanpa alarm palsu".
- "LLM sama bagusnya dengan parser aturan". Belum ada data uji buta.
