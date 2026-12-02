"""lz77.py - Kompresi LZ77 dengan jendela geser (sliding window).

Ide dasar: jika urutan byte yang sedang dibaca pernah muncul di data
sebelumnya (di dalam "jendela" 4096 byte terakhir), cukup tulis petunjuk
mundur (jarak, panjang) ke kemunculan sebelumnya, tidak perlu menulis ulang
byte-nya.

Setiap token diawali 1 bit penanda (varian LZSS dari LZ77):
  0 + 8 bit              -> LITERAL : satu byte ditulis apa adanya
  1 + 12 bit + 4 bit     -> MATCH   : (jarak - 1) dan (panjang - 3)

  - Jarak  : 1..4096 byte ke belakang
  - Panjang: 3..18 byte (kecocokan lebih pendek dari 3 tidak menguntungkan)
  - Kecocokan boleh "tumpang tindih" (jarak < panjang), sehingga deretan
    byte yang sama (AAAA...) pun terkompresi dengan baik.

Pencarian kecocokan dipercepat dengan tabel hash: kunci = 3 byte, nilai =
daftar posisi kemunculannya (hanya MAX_CHAIN posisi terbaru yang dicoba).

Format payload: aliran bit token (padding 0 di akhir). Token terpendek
adalah 9 bit, sedangkan padding maksimal 7 bit, sehingga decoder tahu
kapan harus berhenti.
"""

from bitio import BitReader, BitWriter

OFFSET_BITS = 12
LENGTH_BITS = 4
WINDOW_SIZE = 1 << OFFSET_BITS      # 4096
MIN_MATCH = 3
MAX_MATCH = MIN_MATCH + (1 << LENGTH_BITS) - 1   # 18
MAX_CHAIN = 48                       # batas kandidat per pencarian


def compress(data):
    """Kompres `data` (bytes) dan kembalikan bytes hasil kompresi."""
    n = len(data)
    writer = BitWriter()
    table = {}  # 3 byte -> daftar posisi (urut naik)
    i = 0
    while i < n:
        best_len = 0
        best_off = 0
        if i + MIN_MATCH <= n:
            candidates = table.get(data[i:i + MIN_MATCH])
            if candidates:
                limit = min(MAX_MATCH, n - i)
                for pos in reversed(candidates[-MAX_CHAIN:]):
                    if i - pos > WINDOW_SIZE:
                        break  # kandidat berikutnya makin jauh
                    length = MIN_MATCH
                    while length < limit and data[pos + length] == data[i + length]:
                        length += 1
                    if length > best_len:
                        best_len = length
                        best_off = i - pos
                        if length == limit:
                            break

        if best_len >= MIN_MATCH:
            writer.write(1, 1)
            writer.write(best_off - 1, OFFSET_BITS)
            writer.write(best_len - MIN_MATCH, LENGTH_BITS)
            step = best_len
        else:
            writer.write(0, 1)
            writer.write(data[i], 8)
            step = 1

        # Daftarkan posisi-posisi yang baru dilewati ke tabel hash
        for j in range(i, i + step):
            if j + MIN_MATCH <= n:
                key = data[j:j + MIN_MATCH]
                chain = table.get(key)
                if chain is None:
                    table[key] = [j]
                else:
                    chain.append(j)
                    if len(chain) > 2 * MAX_CHAIN:
                        del chain[:-MAX_CHAIN]
        i += step

    return writer.finish()


def decompress(payload):
    """Kembalikan data asli dari hasil `compress`."""
    reader = BitReader(payload)
    out = bytearray()
    while reader.remaining() >= 9:
        if reader.read(1) == 0:
            out.append(reader.read(8))
        else:
            if reader.remaining() < OFFSET_BITS + LENGTH_BITS:
                raise ValueError("Data LZ77 rusak: token terpotong")
            offset = reader.read(OFFSET_BITS) + 1
            length = reader.read(LENGTH_BITS) + MIN_MATCH
            if offset > len(out):
                raise ValueError("Data LZ77 rusak: jarak melebihi data yang ada")
            start = len(out) - offset
            for k in range(length):          # byte-per-byte agar tumpang tindih aman
                out.append(out[start + k])
    return bytes(out)
