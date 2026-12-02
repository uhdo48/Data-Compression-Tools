"""bitio.py - Utilitas penulisan dan pembacaan data per bit.

Algoritma Huffman dan LZW menghasilkan kode dengan panjang bit yang tidak
tetap (tidak selalu 8 bit), sehingga kita butuh alat untuk "menyusun" bit-bit
tersebut menjadi byte yang utuh.
"""


class BitWriter:
    """Menyusun bit demi bit menjadi deretan byte (bit paling kiri dulu)."""

    def __init__(self):
        self._out = bytearray()
        self._buffer = 0   # penampung bit yang belum membentuk 1 byte penuh
        self._nbits = 0    # jumlah bit yang sedang ada di penampung

    def write(self, value, nbits):
        """Tulis `value` sebagai `nbits` bit (value harus < 2**nbits)."""
        self._buffer = (self._buffer << nbits) | value
        self._nbits += nbits
        while self._nbits >= 8:
            self._nbits -= 8
            self._out.append((self._buffer >> self._nbits) & 0xFF)
        self._buffer &= (1 << self._nbits) - 1

    def finish(self):
        """Selesai menulis. Sisa bit (jika ada) diisi 0 sampai genap 1 byte."""
        if self._nbits:
            self._out.append((self._buffer << (8 - self._nbits)) & 0xFF)
            self._buffer = 0
            self._nbits = 0
        return bytes(self._out)


class BitReader:
    """Membaca bit demi bit dari deretan byte (bit paling kiri dulu)."""

    def __init__(self, data):
        self._data = data
        self._pos = 0                  # posisi bit saat ini
        self._total = len(data) * 8    # total bit yang tersedia

    def remaining(self):
        """Jumlah bit yang belum dibaca."""
        return self._total - self._pos

    def read(self, nbits):
        """Baca `nbits` bit dan kembalikan sebagai bilangan bulat."""
        if nbits > self.remaining():
            raise EOFError("Data habis saat membaca bit")
        start = self._pos
        end = start + nbits
        first_byte = start >> 3
        last_byte = (end - 1) >> 3
        chunk = int.from_bytes(self._data[first_byte:last_byte + 1], "big")
        total_bits = (last_byte - first_byte + 1) * 8
        shift = total_bits - ((start & 7) + nbits)
        self._pos = end
        return (chunk >> shift) & ((1 << nbits) - 1)
