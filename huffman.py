"""huffman.py - Kompresi Huffman Coding.

Ide dasar: byte yang sering muncul diberi kode bit PENDEK, byte yang jarang
muncul diberi kode bit PANJANG. Kode dibuat dengan membangun pohon Huffman:

  1. Hitung frekuensi kemunculan tiap byte.
  2. Ambil 2 simpul dengan frekuensi terkecil, gabungkan menjadi 1 simpul
     induk (frekuensi = jumlah keduanya). Ulangi sampai tersisa 1 simpul.
  3. Jalur dari akar ke daun menjadi kode: kiri = 0, kanan = 1.

Format payload hasil kompresi:
  [2 byte : jumlah simbol unik (n)]
  [n x 5 byte : (1 byte nilai simbol, 4 byte frekuensi)]   <- tabel frekuensi
  [sisa      : aliran bit hasil encoding, bit terakhir diberi padding 0]

Decoder membangun ulang pohon yang SAMA dari tabel frekuensi (urutan
pembentukan pohon dibuat deterministik), jadi pohonnya tidak perlu disimpan.
"""

import heapq
import struct
from collections import Counter

from bitio import BitWriter

_COUNT = struct.Struct(">H")   # jumlah simbol unik
_ENTRY = struct.Struct(">BI")  # (simbol, frekuensi)


class _Node:
    """Simpul pohon Huffman. Daun punya `symbol`, simpul dalam punya anak."""

    __slots__ = ("freq", "symbol", "left", "right")

    def __init__(self, freq, symbol=None, left=None, right=None):
        self.freq = freq
        self.symbol = symbol
        self.left = left
        self.right = right


def _build_tree(freq):
    """Bangun pohon Huffman dari dict {simbol: frekuensi}."""
    heap = []
    counter = 0  # penentu urutan jika frekuensi sama (agar hasil deterministik)
    for symbol in sorted(freq):
        heap.append((freq[symbol], counter, _Node(freq[symbol], symbol)))
        counter += 1
    heapq.heapify(heap)

    while len(heap) > 1:
        f1, _, left = heapq.heappop(heap)
        f2, _, right = heapq.heappop(heap)
        parent = _Node(f1 + f2, None, left, right)
        heapq.heappush(heap, (f1 + f2, counter, parent))
        counter += 1
    return heap[0][2]


def _build_codes(root):
    """Telusuri pohon dan hasilkan dict {simbol: (kode_int, panjang_bit)}."""
    if root.symbol is not None:
        # Kasus khusus: hanya ada 1 jenis byte -> beri kode "0".
        return {root.symbol: (0, 1)}

    codes = {}
    stack = [(root, 0, 0)]
    while stack:
        node, code, length = stack.pop()
        if node.symbol is not None:
            codes[node.symbol] = (code, length)
        else:
            stack.append((node.right, (code << 1) | 1, length + 1))
            stack.append((node.left, code << 1, length + 1))
    return codes


def compress(data):
    """Kompres `data` (bytes) dan kembalikan bytes hasil kompresi."""
    if not data:
        return _COUNT.pack(0)
    if len(data) >= 2 ** 32:
        raise ValueError("Data terlalu besar untuk kompresor Huffman ini (maks 4 GB)")

    freq = Counter(data)
    codes = _build_codes(_build_tree(freq))

    header = bytearray(_COUNT.pack(len(freq)))
    for symbol in sorted(freq):
        header += _ENTRY.pack(symbol, freq[symbol])

    writer = BitWriter()
    for byte in data:
        code, length = codes[byte]
        writer.write(code, length)

    return bytes(header) + writer.finish()


def decompress(payload):
    """Kembalikan data asli dari hasil `compress`."""
    if len(payload) < _COUNT.size:
        raise ValueError("Data Huffman rusak: header tidak lengkap")
    (n,) = _COUNT.unpack_from(payload, 0)
    if n == 0:
        return b""
    if n > 256:
        raise ValueError("Data Huffman rusak: jumlah simbol tidak valid")

    body_start = _COUNT.size + n * _ENTRY.size
    if len(payload) < body_start:
        raise ValueError("Data Huffman rusak: tabel frekuensi tidak lengkap")

    freq = {}
    for i in range(n):
        symbol, f = _ENTRY.unpack_from(payload, _COUNT.size + i * _ENTRY.size)
        freq[symbol] = f

    total = sum(freq.values())
    if total == 0:
        return b""

    codes = _build_codes(_build_tree(freq))
    # Kunci pencarian = (1 << panjang) | kode, supaya kode "0" dan "00"
    # tidak tertukar. Karena kode Huffman bebas-awalan (prefix-free), kita
    # cukup menambah bit satu per satu sampai kunci cocok dengan sebuah simbol.
    decode_map = {(1 << length) | code: symbol
                  for symbol, (code, length) in codes.items()}

    out = bytearray()
    key = 1
    for byte in payload[body_start:]:
        for shift in range(7, -1, -1):
            key = (key << 1) | ((byte >> shift) & 1)
            symbol = decode_map.get(key)
            if symbol is not None:
                out.append(symbol)
                if len(out) == total:
                    return bytes(out)
                key = 1
    raise ValueError("Data Huffman rusak: aliran bit berakhir terlalu cepat")


def code_table(data):
    """Tabel kode Huffman untuk keperluan tampilan/analisis.

    Mengembalikan list of (simbol, frekuensi, kode_biner_string), diurutkan
    dari yang paling sering muncul.
    """
    if not data:
        return []
    freq = Counter(data)
    codes = _build_codes(_build_tree(freq))
    rows = []
    for symbol, f in freq.items():
        code, length = codes[symbol]
        rows.append((symbol, f, format(code, "0%db" % length)))
    rows.sort(key=lambda r: (-r[1], r[0]))
    return rows
