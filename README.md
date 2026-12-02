# Aplikasi Kompresi Berkas (RLE, Huffman, LZ77)

Aplikasi kompresi berkas ala WinRAR/7-Zip mini yang algoritmanya dibuat sendiri, ditulis dengan **Python 3** murni (tanpa library eksternal). Bisa dipakai lewat **GUI** (Tkinter) maupun **command line**, dan bisa mengompres **file** maupun **folder** di Windows (bukan file virtual).

## Kesesuaian dengan Fitur Wajib (Aplikasi 2)

| Fitur wajib | Status | Keterangan |
|---|---|---|
| Kompres 1 file menjadi `.kres` / `.huff` / `.rle` | Ada | RLE menjadi `.rle`, Huffman menjadi `.huff`, LZ77 menjadi `.kres` |
| Dekompres menjadi file asli 100% | Ada | Diverifikasi ukuran dan CRC32; jika tidak cocok, program menolak hasilnya |
| Pilih algoritma RLE, Huffman, LZ77 | Ada | Ketiganya tersedia. LZW ikut disertakan sebagai algoritma tambahan |
| Tampilkan Ukuran Asli, Ukuran Hasil, Rasio Kompresi (%), Waktu Kompresi | Ada | Tampil di tabel GUI dan di CLI. Tersedia juga perbandingan semua algoritma sekaligus |
| Kompres folder (banyak file sekaligus) | Ada | Seluruh isi folder (termasuk subfolder) dikemas menjadi satu berkas hasil |
| Mode GUI | Ada | `python gui.py` atau `python main.py` |

## Struktur Proyek

```
data-compression-tool/
├── gui.py               # Mode GUI (Tkinter)
├── main.py              # CLI (tanpa argumen = buka GUI)
├── compressor.py        # Format berkas, registri algoritma, kompres/dekompres file & folder, benchmark
├── archive.py           # Mengemas folder (banyak file) menjadi satu aliran byte
├── rle.py               # Algoritma RLE
├── huffman.py           # Algoritma Huffman
├── lz77.py              # Algoritma LZ77 (jendela geser)
├── lzw.py               # Algoritma LZW (tambahan)
├── bitio.py             # Utilitas baca/tulis bit
├── test_compression.py  # 35 unit test
├── contoh.txt           # File contoh untuk dicoba
└── README.md
```

## Cara Menjalankan

Kebutuhan: **Python 3.8+**. Tkinter sudah termasuk pada instalasi Python di Windows (di Linux: `sudo apt install python3-tk`).

### Mode GUI

```bash
python gui.py
```

Di Windows, file `gui.py` atau `main.py` juga bisa dibuka dengan klik ganda. Jika `python` tidak dikenali, gunakan `py`.

Tab **Kompres**:
1. Klik **File...** atau **Folder...** untuk memilih sumber.
2. Pilih algoritma (RLE, Huffman, LZ77, atau LZW).
3. (Opsional) Klik **Ubah...** untuk memilih lokasi simpan. Jika dikosongkan, hasil disimpan di samping sumber, misalnya `contoh.txt` menjadi `contoh.txt.huff`.
4. Klik **Mulai Kompres**. Tabel menampilkan Ukuran Asli, Ukuran Hasil, Rasio Kompresi (%), Hemat (%), dan Waktu Kompresi.
5. Klik **Bandingkan Semua Algoritma** untuk menjalankan keempat algoritma pada sumber yang sama. Baris hijau menandai hasil terkecil. Pada mode ini tidak ada file yang disimpan.

Tab **Dekompres**:
1. Klik **Pilih...** lalu pilih berkas `.rle`, `.huff`, `.kres`, atau `.lzw`. Algoritma dikenali otomatis dari header berkas.
2. Klik **Mulai Dekompres**. File dipulihkan ke `nama_dekompresi.ext`, sedangkan arsip folder diekstrak ke `nama_dekompresi/`. File asli tidak pernah tertimpa.

### Mode Command Line

```bash
python main.py kompres contoh.txt -a huffman      # -> contoh.txt.huff
python main.py kompres contoh.txt -a lz77         # -> contoh.txt.kres
python main.py kompres contoh.txt -a rle          # -> contoh.txt.rle
python main.py kompres C:\Tugas\Foto -a lz77      # folder -> Foto.kres
python main.py dekompres contoh.txt.kres          # -> contoh_dekompresi.txt
python main.py dekompres Foto.kres -o D:\Hasil    # folder tujuan
python main.py banding contoh.txt                 # bandingkan semua algoritma
python main.py tabel contoh.txt -n 10             # tabel kode Huffman
python main.py info contoh.txt.kres               # info header
python -m unittest -v                             # jalankan unit test
```

## Contoh Hasil

`python main.py banding contoh.txt` (2.161 byte teks bahasa Indonesia):

```
Algoritma Ukuran Asli Ukuran Hasil  Rasio (%)  Hemat (%)    T.Kompres  T.Dekompres  Valid
-----------------------------------------------------------------------------------------
RLE           2.11 KB      4.20 KB     198.84     -98.84     0.0003 s     0.0004 s     OK
HUFFMAN       2.11 KB      1.42 KB      67.47      32.53     0.0006 s     0.0009 s     OK
LZ77          2.11 KB      1.19 KB      56.36      43.64     0.0018 s     0.0010 s     OK
LZW           2.11 KB      1.21 KB      57.33      42.67     0.0009 s     0.0008 s     OK
```

Rasio Kompresi (%) = ukuran hasil / ukuran asli x 100, jadi makin kecil makin baik. Waktu bisa berbeda di setiap komputer.

Analisis singkat:
- **RLE memperbesar file** karena teks biasa hampir tidak punya byte sama berurutan. RLE cocok untuk data berulang (misalnya gambar bitmap polos).
- **Huffman** menghemat sekitar 32% karena huruf yang sering muncul diberi kode pendek.
- **LZ77** terbaik pada contoh ini karena teks memiliki banyak frasa yang berulang.
- File yang sudah terkompresi (ZIP, JPEG, MP3) hampir tidak bisa dikompres lagi.

## Cara Kerja Algoritma

### RLE
Deretan byte yang sama diganti dengan (jumlah, nilai): `AAAAABBBC` menjadi `(5,A) (3,B) (1,C)`. Kompleksitas O(n).

### Huffman
1. Hitung frekuensi tiap byte.
2. Gabungkan dua simpul berfrekuensi terkecil secara berulang (min-heap) sampai terbentuk satu pohon.
3. Jalur akar ke daun menjadi kode (kiri = 0, kanan = 1). Kode bersifat prefix-free.
4. Tabel frekuensi disimpan di berkas, decoder membangun pohon yang sama persis.

Kompleksitas O(n + k log k), k = jumlah simbol unik (maksimal 256).

### LZ77
Algoritma kamus dengan **jendela geser** (sliding window) 4096 byte. Jika urutan byte yang sedang dibaca pernah muncul di dalam jendela, cukup tulis petunjuk mundur (jarak, panjang) alih-alih byte-nya. Setiap token diawali 1 bit penanda:

| Token | Bit | Arti |
|---|---|---|
| Literal | `0` + 8 bit | Satu byte ditulis apa adanya |
| Match | `1` + 12 bit + 4 bit | (jarak - 1) dan (panjang - 3); jarak 1..4096, panjang 3..18 |

Kecocokan boleh tumpang tindih (jarak lebih kecil dari panjang), sehingga `AAAA...` terkompresi sangat baik. Pencarian kecocokan dipercepat dengan tabel hash 3 byte. Ini varian LZ77 yang memakai bit penanda (dikenal sebagai LZSS) agar byte yang tidak berulang tidak membengkak.

### LZW (tambahan)
Kamus 256 entri awal yang tumbuh dinamis. Lebar kode naik otomatis dari 9 sampai 16 bit.

## Kompresi Folder

Semua file di dalam folder (termasuk subfolder) dikemas menjadi satu aliran byte (`archive.py`) berisi path relatif, ukuran, dan isi tiap file. Aliran itu lalu dikompres sekali oleh algoritma pilihan, konsep yang sama dengan TAR + GZIP. Saat dekompresi, struktur folder dibangun kembali, dan path berbahaya (misalnya `../`) ditolak supaya file tidak bisa ditulis di luar folder tujuan. Folder kosong tidak ikut disimpan.

## Format Berkas Hasil Kompresi

| Offset | Ukuran | Isi |
|---|---|---|
| 0 | 4 byte | Penanda `DCT1` |
| 4 | 1 byte | ID algoritma (1 = RLE, 2 = Huffman, 3 = LZW, 4 = LZ77). Bit `0x80` menandakan isinya folder |
| 5 | 8 byte | Ukuran data asli (big-endian) |
| 13 | 4 byte | CRC32 data asli |
| 17 | sisa | Payload hasil kompresi |

Ekstensi berkas hanya label untuk pengguna. Saat dekompresi, algoritma dibaca dari header, jadi berkas tetap bisa dibuka walaupun ekstensinya diganti.

## Pengujian

`python -m unittest -v` menjalankan 35 tes, mencakup:
- Round-trip RLE, Huffman, LZ77, dan LZW pada data kosong, 1 byte, 1 jenis byte, semua nilai byte 0-255, teks, dan data acak
- Kasus batas: run RLE lebih dari 255, kecocokan LZ77 tumpang tindih, kamus LZW penuh
- Ekstensi `.rle` / `.huff` / `.kres`, header, dan deteksi file rusak (magic salah, payload diubah)
- Kompres dan dekompres file nyata serta folder dengan subfolder, file kosong, dan nama berkarakter Unicode
- Penolakan folder kosong dan path berbahaya di dalam arsip

## Batasan dan Pengembangan Lanjutan

- Seluruh file dibaca ke memori sekaligus, jadi cocok untuk file kecil sampai menengah (puluhan MB).
- Folder kosong tidak ikut dikompres.
- Pengembangan: kompresi per blok (streaming), bilah kemajuan berdasarkan persentase, seret dan lepas (drag and drop) file ke jendela GUI, DEFLATE (LZ77 + Huffman), atau enkripsi hasil kompresi.
