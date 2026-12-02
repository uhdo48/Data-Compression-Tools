"""test_compression.py - Pengujian otomatis.

Jalankan dengan:  python -m unittest -v
"""

import os
import random
import struct
import tempfile
import unittest

import archive
import compressor
import huffman
import lz77
import lzw
import rle
from bitio import BitReader, BitWriter


def _sample_inputs():
    rng = random.Random(2026)
    teks = ("Kompresi data adalah teknik untuk memperkecil ukuran data. "
            "Data yang berulang dapat dikompresi dengan sangat baik. ") * 40
    return {
        "kosong": b"",
        "satu_byte": b"A",
        "dua_jenis": b"AB" * 100,
        "satu_jenis_panjang": b"Z" * 1000,          # run > 255 (RLE), tumpang tindih (LZ77)
        "semua_byte": bytes(range(256)),
        "teks": teks.encode("utf-8"),
        "acak_kecil": bytes(rng.randrange(256) for _ in range(500)),
        "kwkwk": b"a" * 50 + b"abababababab" * 10,  # memicu kasus khusus LZW
        "biner_bervariasi": bytes(rng.choice([0, 0, 0, 0, 255, 1, 2]) for _ in range(5000)),
        "pola_jauh": (b"0123456789" * 3 + bytes(rng.randrange(256) for _ in range(4200))) * 2,
    }


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def _read(path):
    with open(path, "rb") as f:
        return f.read()


class TestBitIO(unittest.TestCase):
    def test_tulis_baca(self):
        pola = [(5, 3), (1, 1), (300, 9), (0, 4), (65535, 16), (2, 2)]
        w = BitWriter()
        for value, nbits in pola:
            w.write(value, nbits)
        r = BitReader(w.finish())
        for value, nbits in pola:
            self.assertEqual(r.read(nbits), value)

    def test_baca_melebihi_data(self):
        r = BitReader(b"\xff")
        r.read(8)
        with self.assertRaises(EOFError):
            r.read(1)


class TestRoundTrip(unittest.TestCase):
    """Data -> kompres -> dekompres harus sama persis dengan data awal."""

    def _cek(self, module):
        for nama, data in _sample_inputs().items():
            with self.subTest(data=nama):
                self.assertEqual(module.decompress(module.compress(data)), data)

    def test_rle(self):
        self._cek(rle)

    def test_huffman(self):
        self._cek(huffman)

    def test_lzw(self):
        self._cek(lzw)

    def test_lz77(self):
        self._cek(lz77)

    def test_lzw_kamus_penuh(self):
        rng = random.Random(7)
        data = bytes(rng.randrange(256) for _ in range(300000))
        self.assertEqual(lzw.decompress(lzw.compress(data)), data)

    def test_lz77_data_acak_besar(self):
        rng = random.Random(8)
        data = bytes(rng.randrange(256) for _ in range(150000))
        self.assertEqual(lz77.decompress(lz77.compress(data)), data)


class TestPerilakuAlgoritma(unittest.TestCase):
    def test_rle_hasil_yang_diketahui(self):
        self.assertEqual(rle.compress(b"AAAAABBBC"),
                         bytes([5, 65, 3, 66, 1, 67]))

    def test_rle_batas_255(self):
        self.assertEqual(rle.compress(b"X" * 300), bytes([255, 88, 45, 88]))

    def test_huffman_mengecilkan_data_miring(self):
        data = b"A" * 900 + b"B" * 90 + b"C" * 10
        self.assertLess(len(huffman.compress(data)), len(data) // 4)

    def test_huffman_kode_bebas_awalan(self):
        rows = huffman.code_table(_sample_inputs()["teks"])
        kode = [c for _, _, c in rows]
        for i, a in enumerate(kode):
            for j, b in enumerate(kode):
                if i != j:
                    self.assertFalse(b.startswith(a), "%s awalan dari %s" % (a, b))

    def test_huffman_simbol_sering_kodenya_lebih_pendek(self):
        rows = huffman.code_table(b"A" * 100 + b"B" * 10 + b"C" * 1)
        panjang = {s: len(c) for s, _, c in rows}
        self.assertLessEqual(panjang[ord("A")], panjang[ord("B")])
        self.assertLessEqual(panjang[ord("B")], panjang[ord("C")])

    def test_lzw_mengecilkan_data_berulang(self):
        data = b"TOBEORNOTTOBEORTOBEORNOT" * 50
        self.assertLess(len(lzw.compress(data)), len(data) // 3)

    def test_lz77_mengecilkan_data_berulang(self):
        data = b"TOBEORNOTTOBEORTOBEORNOT" * 50
        self.assertLess(len(lz77.compress(data)), len(data) // 3)

    def test_lz77_deretan_sama_sangat_kecil(self):
        # 1000 byte sama harus menjadi puluhan byte saja (kecocokan tumpang tindih)
        self.assertLess(len(lz77.compress(b"Z" * 1000)), 150)

    def test_lz77_token_pertama_adalah_literal(self):
        # 1 byte -> 1 bit penanda + 8 bit = 9 bit = 2 byte
        self.assertEqual(len(lz77.compress(b"A")), 2)

    def test_rle_data_rusak(self):
        with self.assertRaises(ValueError):
            rle.decompress(b"\x03")  # panjang ganjil

    def test_lz77_jarak_tidak_valid(self):
        w = BitWriter()
        w.write(1, 1)        # penanda match, padahal belum ada data
        w.write(10, 12)
        w.write(0, 4)
        with self.assertRaises(ValueError):
            lz77.decompress(w.finish())


class TestFormat(unittest.TestCase):
    def test_roundtrip_semua_algoritma(self):
        for algo in compressor.ALGORITHMS:
            for nama, data in _sample_inputs().items():
                with self.subTest(algo=algo, data=nama):
                    blob = compressor.compress_bytes(data, algo)
                    self.assertEqual(compressor.decompress_bytes(blob), data)

    def test_ekstensi_sesuai_ketentuan_tugas(self):
        self.assertEqual(compressor.ALGORITHMS["rle"][2], ".rle")
        self.assertEqual(compressor.ALGORITHMS["huffman"][2], ".huff")
        self.assertEqual(compressor.ALGORITHMS["lz77"][2], ".kres")

    def test_header_menunjukkan_algoritma_dan_jenis(self):
        blob = compressor.compress_bytes(b"halo dunia", "lz77")
        name, size, _, is_folder = compressor.read_header(blob)
        self.assertEqual((name, size, is_folder), ("lz77", 10, False))

    def test_magic_salah(self):
        blob = bytearray(compressor.compress_bytes(b"halo dunia", "huffman"))
        blob[0] = ord("X")
        with self.assertRaises(compressor.FormatError):
            compressor.decompress_bytes(bytes(blob))

    def test_file_terlalu_kecil(self):
        with self.assertRaises(compressor.FormatError):
            compressor.decompress_bytes(b"DCT1")

    def test_deteksi_data_rusak(self):
        data = _sample_inputs()["teks"]
        for algo in compressor.ALGORITHMS:
            with self.subTest(algo=algo):
                blob = bytearray(compressor.compress_bytes(data, algo))
                blob[-3] ^= 0xFF  # rusak sebagian payload
                with self.assertRaises(compressor.FormatError):
                    compressor.decompress_bytes(bytes(blob))

    def test_algoritma_tidak_dikenal(self):
        with self.assertRaises(ValueError):
            compressor.compress_bytes(b"x", "zip")


class TestFile(unittest.TestCase):
    def test_kompres_dekompres_file(self):
        data = _sample_inputs()["teks"]
        ekstensi = {"rle": ".rle", "huffman": ".huff", "lz77": ".kres", "lzw": ".lzw"}
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "dokumen.txt")
            _write(src, data)

            for algo, ext in ekstensi.items():
                with self.subTest(algo=algo):
                    result, dst = compressor.compress_path(src, algo)
                    self.assertEqual(os.path.basename(dst), "dokumen.txt" + ext)
                    self.assertEqual(result.original_size, len(data))
                    self.assertFalse(result.is_folder)
                    out, size, count = compressor.decompress_file(dst)
                    self.assertEqual(os.path.basename(out), "dokumen_dekompresi.txt")
                    self.assertEqual(_read(out), data)
                    self.assertEqual((size, count), (len(data), 1))

    def test_file_tidak_ada(self):
        with self.assertRaises(FileNotFoundError):
            compressor.compress_path("/tidak/ada/file.txt", "rle")

    def test_benchmark(self):
        hasil = compressor.benchmark(_sample_inputs()["teks"])
        self.assertEqual({r.algorithm for r in hasil}, set(compressor.ALGORITHMS))
        self.assertTrue(all(r.verified for r in hasil))

    def test_rasio_persen(self):
        r = compressor.Result("rle", 200, 50, 0.1)
        self.assertAlmostEqual(r.ratio_percent, 25.0)
        self.assertAlmostEqual(r.saving_percent, 75.0)


class TestFolder(unittest.TestCase):
    def _buat_folder(self, tmp):
        base = os.path.join(tmp, "tugas")
        _write(os.path.join(base, "catatan.txt"), _sample_inputs()["teks"])
        _write(os.path.join(base, "sub", "data.bin"), bytes(range(256)) * 8)
        _write(os.path.join(base, "sub", "dalam", "kosong.txt"), b"")
        _write(os.path.join(base, "sub", "dalam", "n\u00e1ma tes.txt"), b"unicode ok")
        return base

    def test_kompres_folder_semua_algoritma(self):
        berkas = ["catatan.txt", "sub/data.bin", "sub/dalam/kosong.txt",
                  "sub/dalam/n\u00e1ma tes.txt"]
        for algo in compressor.ALGORITHMS:
            with self.subTest(algo=algo), tempfile.TemporaryDirectory() as tmp:
                base = self._buat_folder(tmp)
                result, dst = compressor.compress_path(base, algo)
                self.assertTrue(result.is_folder)
                self.assertEqual(result.file_count, 4)
                self.assertEqual(compressor.read_header_file(dst)[3], True)

                tujuan = os.path.join(tmp, "hasil")
                out, size, count = compressor.decompress_file(dst, tujuan)
                self.assertEqual(count, 4)
                for rel in berkas:
                    asli = _read(os.path.join(base, *rel.split("/")))
                    pulih = _read(os.path.join(tujuan, "tugas", *rel.split("/")))
                    self.assertEqual(pulih, asli, rel)

    def test_nama_bawaan_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = self._buat_folder(tmp)
            _, dst = compressor.compress_path(base, "lz77")
            self.assertEqual(os.path.basename(dst), "tugas.kres")
            out, _, _ = compressor.decompress_file(dst)
            self.assertEqual(os.path.basename(out), "tugas_dekompresi")
            self.assertTrue(os.path.isfile(os.path.join(out, "tugas", "catatan.txt")))

    def test_folder_kosong_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "kosong"))
            with self.assertRaises(ValueError):
                compressor.compress_path(os.path.join(tmp, "kosong"), "huffman")

    def test_benchmark_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = self._buat_folder(tmp)
            hasil = compressor.benchmark_path(base)
            self.assertTrue(all(r.verified and r.is_folder for r in hasil))

    def test_path_berbahaya_ditolak(self):
        # arsip buatan dengan path ../keluar.txt tidak boleh menulis di luar folder tujuan
        jahat = bytearray(archive.MAGIC) + struct.pack(">I", 1)
        path = b"../keluar.txt"
        jahat += struct.pack(">H", len(path)) + path + struct.pack(">Q", 3) + b"abc"
        with tempfile.TemporaryDirectory() as tmp:
            tujuan = os.path.join(tmp, "aman")
            os.makedirs(tujuan)
            with self.assertRaises(ValueError):
                archive.unpack_archive(bytes(jahat), tujuan)
            self.assertFalse(os.path.exists(os.path.join(tmp, "keluar.txt")))


if __name__ == "__main__":
    unittest.main()
