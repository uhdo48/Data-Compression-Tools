"""rle.py - Kompresi Run-Length Encoding (RLE) tingkat byte.

Ide dasar: deretan byte yang sama berurutan (disebut "run") diganti dengan
sepasang data (jumlah_pengulangan, nilai_byte).

Contoh:  AAAAABBBC  ->  (5,A) (3,B) (1,C)

Kelebihan : sangat sederhana dan cepat; bagus untuk data yang banyak
            pengulangannya (gambar bitmap polos, dsb).
Kekurangan: pada data yang jarang berulang (misalnya teks biasa), hasilnya
            justru bisa 2x lebih besar dari aslinya.
"""

MAX_RUN = 255  # jumlah pengulangan disimpan dalam 1 byte


def compress(data):
    """Kompres `data` (bytes) dan kembalikan bytes hasil kompresi."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        value = data[i]
        run = 1
        while i + run < n and data[i + run] == value and run < MAX_RUN:
            run += 1
        out.append(run)
        out.append(value)
        i += run
    return bytes(out)


def decompress(payload):
    """Kembalikan data asli dari hasil `compress`."""
    if len(payload) % 2 != 0:
        raise ValueError("Data RLE rusak: panjang data harus genap")
    out = bytearray()
    for i in range(0, len(payload), 2):
        run = payload[i]
        value = payload[i + 1]
        if run == 0:
            raise ValueError("Data RLE rusak: jumlah pengulangan bernilai 0")
        out.extend(bytes((value,)) * run)
    return bytes(out)
