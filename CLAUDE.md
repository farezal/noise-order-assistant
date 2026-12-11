# Noise* Order Assistant: konteks untuk sesi Claude Code

Proyek portofolio: rekap pre-order kaos Noise* dari teks bebas admin -> rekap produksi, keuangan, tagihan, peringatan.

## Alur
teks rekap -> parser (rules | llm) -> fakta mentah -> src/logic.py -> src/rekap.py

## Kontrak
- Kedua parser menghasilkan fakta mentah dengan skema sama (lihat docstring parser_rules.parse_baris).
  Field opsional `catatan_parser` (list[str]) = hal yang tidak terbaca; logic menjadikannya peringatan.
- Parser TIDAK menafsirkan status/harga. Semua penafsiran di src/logic.py.
- Nominal > simbol. Ketidakcocokan -> peringatan, bukan perbaikan diam-diam.

## Perintah
- `python main.py data/rekap_batch1.txt [--parser llm] [--csv hasil.csv] [--tagihan-wa] [--csv-tagihan hasil_tagihan.csv] [--batch NAMA]`
- `python evaluate.py data/rekap_batch1.txt data/kunci_batch1.csv [--parser llm]`
- `python -m pytest -q`
- `python cek_kunci.py KUNCI.csv REKAP.txt`
- `python bandingkan.py REKAP.txt KUNCI.csv [--simpan hasil.md] [--hanya-rules]`

## Aturan kejujuran (wajib)
- PARSER & PROMPT DIBEKUKAN sejak commit d7f55be. Jangan ubah src/parser_rules.py, src/parser_llm.py, src/logic.py, src/config.py sampai uji buta selesai dilaporkan.
- 15/15 pada batch1 = akurasi PENGEMBANGAN (aturan disusun sambil melihat batch itu).
- Jangan ubah parser/prompt sambil melihat data/uji_buta.txt. Jika terlanjur, data itu tidak buta lagi.
- Jangan buat data uji sintetis lalu melaporkannya sebagai data asli.
- data/ berisi nama panggilan asli: samarkan (pembeli_01, ...) sebelum repo dipublikasikan. Demo/README pakai data/*_anon.*. Nama asli ada di riwayat git: repo publik harus dimulai baru atau riwayat dibersihkan. data/peta_samaran*.csv tidak boleh di-commit.

## Status tahap
- [x] Tahap 1: parser aturan, logika, rekap, CLI
- [x] Tahap 2: evaluate.py + unit test
- [x] Tahap 3: parser LLM berjalan di LM Studio. Run 1 (qwen2.5-7b-instruct-1m): 9/15, lihat docs/eksperimen_llm.md
- [~] Tahap 4: alat siap (cek_kunci.py, bandingkan.py, docs/panduan_uji_buta.md, template). Menunggu data dari admin. Model terpilih: qwen2.5-7b-instruct-1m + prompt v2
- [x] Tahap 5: --csv (per pesanan), --tagihan-wa / --csv-tagihan (src/tagihan.py, per pembeli, wa.me tanpa nomor, tanda CEK DULU). RAG DM opsional: belum
- [x] Tahap 6: README (tabel hasil dipisah jujur), docs/skrip_demo.md, --ringkas, samarkan.py + data/*_anon.* untuk demo. Tabel uji buta di README masih 'belum ada'

## Parser LLM
- Per baris, temperature=0, response_format json_schema; jika ditolak server -> ekstraksi JSON dari teks.
- Python yang memecah baris & mengambil nomor urut; LLM hanya mengekstrak field.
- Normalisasi deterministik setelah LLM (alias ukuran, angka < 1000 = ribuan, buang tanda minus).
- LLM_DEBUG=1 mencetak balasan mentah model.
