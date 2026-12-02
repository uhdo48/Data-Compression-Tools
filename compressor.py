"""compressor.py - Inti aplikasi: format file kompresi, registri algoritma,
kompresi/dekompresi file DAN folder, dan benchmark perbandingan algoritma.

Ekstensi hasil kompresi (ditentukan oleh algoritma):
  RLE -> .rle     Huffman -> .huff     LZ77 -> .kres     LZW -> .lzw

Format isi file hasil kompresi:
  Offset  Ukuran  Isi
  0       4       Penanda "DCT1"
  4       1       ID algoritma (1=RLE, 2=Huffman, 3=LZW, 4=LZ77).
                  Bit tertinggi (0x80) = 1 berarti isinya SEBUAH FOLDER.
  5       8       Ukuran data asli (byte, big-endian)
  13      4       CRC32 data asli (memastikan hasil dekompresi 100% sama)
  17      ...     Payload hasil kompresi dari algoritma terkait

Untuk folder, seluruh isi folder dikemas dulu menjadi satu aliran byte
(lihat archive.py), baru aliran itu dikompres.
"""

import os
import struct
import time
import zlib
from typing import List, Optional

import archive
import huffman
import lz77
import lzw
import rle

MAGIC = b"DCT1"
FOLDER_FLAG = 0x80
_HEADER = struct.Struct(">4sBQI")
HEADER_SIZE = _HEADER.size

# nama algoritma -> (id di dalam file, modul implementasi, ekstensi file)
ALGORITHMS = {
    "rle": (1, rle, ".rle"),
    "huffman": (2, huffman, ".huff"),
    "lz77": (4, lz77, ".kres"),
    "lzw": (3, lzw, ".lzw"),
}
_ID_TO_NAME = {algo_id: name for name, (algo_id, _, _) in ALGORITHMS.items()}
KNOWN_EXTENSIONS = {ext for (_, _, ext) in ALGORITHMS.values()} | {".dct"}


class FormatError(ValueError):
    """File kompresi tidak valid, rusak, atau hasil dekompresi tidak cocok."""


def format_size(n):
    """Ubah jumlah byte menjadi teks yang mudah dibaca (B, KB, MB, GB)."""
    if n < 1024:
        return "%d B" % n
    size = float(n)
    for unit in ("KB", "MB", "GB"):
        size /= 1024.0
        if size < 1024.0 or unit == "GB":
            return "%.2f %s" % (size, unit)


class Result:
    """Ringkasan hasil kompresi satu algoritma (untuk ditampilkan)."""

    def __init__(self, algorithm, original_size, compressed_size,
                 compress_time, decompress_time=0.0, verified=None,
                 is_folder=False, file_count=1):
        self.algorithm = algorithm
        self.original_size = original_size
        self.compressed_size = compressed_size
        self.compress_time = compress_time
        self.decompress_time = decompress_time
        self.verified = verified  # type: Optional[bool]
        self.is_folder = is_folder
        self.file_count = file_count

    @property
    def ratio(self):
        """Rasio ukuran hasil / ukuran asli (makin kecil makin bagus)."""
        if self.original_size == 0:
            return 1.0
        return self.compressed_size / self.original_size

    @property
    def ratio_percent(self):
        """Rasio Kompresi (%) = ukuran hasil / ukuran asli x 100."""
        return self.ratio * 100.0

    @property
    def saving_percent(self):
        """Persentase penghematan ruang (negatif berarti file membesar)."""
        return (1.0 - self.ratio) * 100.0


def _crc(data):
    return zlib.crc32(data) & 0xFFFFFFFF


# --------------------------------------------------------------------------
# Level byte (data di memori)
# --------------------------------------------------------------------------

def _build_blob(data, algorithm, is_folder):
    if algorithm not in ALGORITHMS:
        raise ValueError("Algoritma tidak dikenal: %s (pilihan: %s)"
                         % (algorithm, ", ".join(ALGORITHMS)))
    algo_id, module, _ = ALGORITHMS[algorithm]
    payload = module.compress(data)
    raw_id = algo_id | (FOLDER_FLAG if is_folder else 0)
    header = _HEADER.pack(MAGIC, raw_id, len(data), _crc(data))
    return header + payload


def compress_bytes(data, algorithm):
    """Kompres bytes menjadi blob (header + payload)."""
    return _build_blob(data, algorithm, False)


def read_header(blob):
    """Baca header. Mengembalikan (nama_algoritma, ukuran_asli, crc, is_folder)."""
    if len(blob) < HEADER_SIZE:
        raise FormatError("File terlalu kecil, bukan file hasil kompresi yang valid")
    magic, raw_id, original_size, crc = _HEADER.unpack_from(blob)
    if magic != MAGIC:
        raise FormatError("Bukan file hasil aplikasi ini (penanda 'DCT1' tidak ditemukan)")
    algo_id = raw_id & ~FOLDER_FLAG & 0xFF
    if algo_id not in _ID_TO_NAME:
        raise FormatError("ID algoritma tidak dikenal: %d" % algo_id)
    return _ID_TO_NAME[algo_id], original_size, crc, bool(raw_id & FOLDER_FLAG)


def read_header_file(path):
    """Baca header dari sebuah file di disk tanpa membaca seluruh isinya."""
    with open(path, "rb") as f:
        return read_header(f.read(HEADER_SIZE))


def _decode(blob):
    """Dekompres dan verifikasi. Mengembalikan (data, is_folder)."""
    name, original_size, crc, is_folder = read_header(blob)
    module = ALGORITHMS[name][1]
    try:
        data = module.decompress(blob[HEADER_SIZE:])
    except (ValueError, EOFError, KeyError, IndexError, struct.error) as exc:
        raise FormatError("Data terkompresi rusak: %s" % exc) from exc

    if len(data) != original_size:
        raise FormatError("Ukuran hasil dekompresi (%d) tidak sama dengan "
                          "ukuran asli di header (%d)" % (len(data), original_size))
    if _crc(data) != crc:
        raise FormatError("CRC32 tidak cocok: data rusak atau berubah")
    return data, is_folder


def decompress_bytes(blob):
    """Kembalikan data asli dari blob dan verifikasi keutuhannya."""
    return _decode(blob)[0]


# --------------------------------------------------------------------------
# Level file dan folder
# --------------------------------------------------------------------------

def default_compress_name(src, algorithm):
    """Nama hasil kompresi bawaan: 'a.txt' + huffman -> 'a.txt.huff'."""
    return os.path.normpath(src) + ALGORITHMS[algorithm][2]


def _strip_known_ext(path):
    root, ext = os.path.splitext(path)
    return root if ext.lower() in KNOWN_EXTENSIONS else path


def default_decompress_name(src):
    """Nama hasil dekompresi bawaan (tidak menimpa file asli).

    'a.txt.huff' -> 'a_dekompresi.txt'
    """
    root, ext = os.path.splitext(_strip_known_ext(src))
    return root + "_dekompresi" + ext


def default_decompress_dir(src):
    """Folder tujuan bawaan untuk arsip folder: 'tugas.kres' -> 'tugas_dekompresi'."""
    return _strip_known_ext(src) + "_dekompresi"


def _load_source(src):
    """Baca file atau kemas folder. Mengembalikan (data, is_folder, jumlah_file, ukuran_asli)."""
    if os.path.isdir(src):
        data, count, total = archive.pack_folder(src)
        if count == 0:
            raise ValueError("Folder kosong: tidak ada file yang bisa dikompres")
        return data, True, count, total
    if os.path.isfile(src):
        with open(src, "rb") as f:
            data = f.read()
        return data, False, 1, len(data)
    raise FileNotFoundError(2, "No such file or directory", src)


def compress_path(src, algorithm, dst=None):
    """Kompres sebuah FILE atau FOLDER. Mengembalikan (Result, path_output)."""
    if algorithm not in ALGORITHMS:
        raise ValueError("Algoritma tidak dikenal: %s" % algorithm)
    data, is_folder, count, source_size = _load_source(src)

    start = time.perf_counter()
    blob = _build_blob(data, algorithm, is_folder)
    elapsed = time.perf_counter() - start

    if dst is None:
        dst = default_compress_name(src, algorithm)
    with open(dst, "wb") as f:
        f.write(blob)

    result = Result(algorithm, source_size, len(blob), elapsed,
                    is_folder=is_folder, file_count=count)
    return result, dst


compress_file = compress_path  # nama lama, tetap didukung


def decompress_file(src, dst=None):
    """Dekompres file hasil kompresi (file ataupun folder).

    Mengembalikan (path_output, total_ukuran_byte, jumlah_file).
    Untuk arsip folder, `dst` adalah FOLDER tujuan; isinya diekstrak ke
    dalam <dst>/<nama folder asli>/...
    """
    with open(src, "rb") as f:
        blob = f.read()
    data, is_folder = _decode(blob)

    if is_folder:
        if dst is None:
            dst = default_decompress_dir(src)
        try:
            files = archive.unpack_archive(data, dst)
        except (ValueError, struct.error) as exc:
            raise FormatError("Arsip folder rusak: %s" % exc) from exc
        return dst, len(data), len(files)

    if dst is None:
        dst = default_decompress_name(src)
    with open(dst, "wb") as f:
        f.write(data)
    return dst, len(data), 1


def benchmark(data):
    # type: (bytes) -> List[Result]
    """Jalankan semua algoritma pada `data`, ukur waktu dan cek kebenarannya."""
    results = []
    for name in ALGORITHMS:
        start = time.perf_counter()
        blob = compress_bytes(data, name)
        t_comp = time.perf_counter() - start

        start = time.perf_counter()
        restored = decompress_bytes(blob)
        t_decomp = time.perf_counter() - start

        results.append(Result(name, len(data), len(blob), t_comp, t_decomp,
                              verified=(restored == data)))
    return results


def benchmark_path(src):
    """Benchmark untuk sebuah file atau folder. Mengembalikan list Result."""
    data, is_folder, count, source_size = _load_source(src)
    results = benchmark(data)
    for r in results:
        r.original_size = source_size
        r.is_folder = is_folder
        r.file_count = count
    return results
