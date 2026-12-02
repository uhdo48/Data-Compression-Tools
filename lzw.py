"""lzw.py - Kompresi Lempel-Ziv-Welch (LZW) dengan kode berlebar variabel.

Ide dasar: encoder membangun "kamus" berisi pola byte yang pernah muncul.
Pola yang berulang cukup ditulis sebagai 1 nomor kode kamus.

  - Kamus awal berisi 256 entri (kode 0..255 = 1 byte tunggal).
  - Encoder mencari pola terpanjang `w` yang ada di kamus, menulis kodenya,
    lalu menambahkan `w + byte_berikutnya` sebagai entri baru.
  - Decoder membangun kamus yang sama persis saat membaca kode, sehingga
    kamus TIDAK perlu disimpan di dalam file.

Lebar kode dimulai dari 9 bit dan naik otomatis (10, 11, ... 16 bit) seiring
kamus membesar. Setelah kamus penuh (65536 entri), kamus berhenti bertambah.

Format payload: aliran bit kode-kode LZW (padding 0 di akhir).
"""

from bitio import BitReader, BitWriter

INITIAL_BITS = 9
MAX_BITS = 16
MAX_CODES = 1 << MAX_BITS


def compress(data):
    """Kompres `data` (bytes) dan kembalikan bytes hasil kompresi."""
    if not data:
        return b""

    dictionary = {bytes((i,)): i for i in range(256)}
    next_code = 256
    code_bits = INITIAL_BITS
    writer = BitWriter()

    w = b""
    for byte in data:
        wc = w + bytes((byte,))
        if wc in dictionary:
            w = wc
        else:
            writer.write(dictionary[w], code_bits)
            if next_code < MAX_CODES:
                dictionary[wc] = next_code
                next_code += 1
                # Kode berikutnya bisa bernilai hingga next_code - 1,
                # jadi lebar bit dinaikkan jika sudah tidak muat.
                if next_code > (1 << code_bits) and code_bits < MAX_BITS:
                    code_bits += 1
            w = bytes((byte,))

    writer.write(dictionary[w], code_bits)
    return writer.finish()


def decompress(payload):
    """Kembalikan data asli dari hasil `compress`."""
    if not payload:
        return b""

    reader = BitReader(payload)
    table = [bytes((i,)) for i in range(256)]
    code_bits = INITIAL_BITS

    code = reader.read(code_bits)
    if code >= 256:
        raise ValueError("Data LZW rusak: kode pertama tidak valid")
    w = table[code]
    out = bytearray(w)

    while reader.remaining() >= code_bits:
        code = reader.read(code_bits)
        if code < len(table):
            entry = table[code]
        elif code == len(table):
            # Kasus khusus (pola KwKwK): kode merujuk entri yang baru akan
            # dibuat pada langkah ini.
            entry = w + w[:1]
        else:
            raise ValueError("Data LZW rusak: kode %d tidak ada di kamus" % code)

        out += entry

        if len(table) < MAX_CODES:
            table.append(w + entry[:1])
            # Decoder selalu "tertinggal satu entri" dari encoder, maka
            # pengecekan lebar bit memakai len(table) + 1.
            if len(table) + 1 > (1 << code_bits) and code_bits < MAX_BITS:
                code_bits += 1
        w = entry

    return bytes(out)
