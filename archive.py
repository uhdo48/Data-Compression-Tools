"""archive.py - Mengemas isi sebuah folder (banyak file) menjadi SATU aliran
byte, supaya bisa dikompres sekaligus oleh algoritma apa pun (konsep yang
sama seperti TAR + GZIP, atau ZIP/RAR pada versi sederhana).

Format aliran byte hasil pengemasan:
  4 byte  : penanda "DIR1"
  4 byte  : jumlah file
  untuk setiap file:
    2 byte : panjang path (byte)
    n byte : path relatif UTF-8, pemisah '/', diawali nama folder induk
    8 byte : ukuran isi file
    n byte : isi file

Catatan: hanya file yang disimpan; folder kosong tidak ikut.
"""

import os
import struct

MAGIC = b"DIR1"
_COUNT = struct.Struct(">I")
_PATH_LEN = struct.Struct(">H")
_SIZE = struct.Struct(">Q")


def pack_folder(folder):
    """Kemas folder. Mengembalikan (bytes, jumlah_file, total_ukuran_file)."""
    folder = os.path.abspath(folder)
    parent = os.path.dirname(folder)

    entries = []
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = os.path.relpath(full, parent).replace(os.sep, "/")
            entries.append((rel, full))

    out = bytearray(MAGIC)
    out += _COUNT.pack(len(entries))
    total = 0
    for rel, full in entries:
        path_bytes = rel.encode("utf-8")
        if len(path_bytes) > 0xFFFF:
            raise ValueError("Path terlalu panjang: %s" % rel)
        with open(full, "rb") as f:
            content = f.read()
        out += _PATH_LEN.pack(len(path_bytes))
        out += path_bytes
        out += _SIZE.pack(len(content))
        out += content
        total += len(content)
    return bytes(out), len(entries), total


def unpack_archive(data, dest_dir):
    """Ekstrak hasil `pack_folder` ke `dest_dir`. Mengembalikan daftar file."""
    if data[:4] != MAGIC:
        raise ValueError("Bukan arsip folder yang valid")

    dest_root = os.path.abspath(dest_dir)
    pos = 4
    (count,) = _COUNT.unpack_from(data, pos)
    pos += _COUNT.size

    written = []
    for _ in range(count):
        (path_len,) = _PATH_LEN.unpack_from(data, pos)
        pos += _PATH_LEN.size
        rel = data[pos:pos + path_len].decode("utf-8")
        pos += path_len
        (size,) = _SIZE.unpack_from(data, pos)
        pos += _SIZE.size
        content = data[pos:pos + size]
        if len(content) != size:
            raise ValueError("Arsip folder terpotong")
        pos += size

        # Keamanan: tolak path berbahaya (../ atau path absolut) agar file
        # tidak bisa keluar dari folder tujuan.
        parts = [p for p in rel.split("/") if p]
        if not parts or any(p in (".", "..") for p in parts):
            raise ValueError("Path tidak aman di dalam arsip: %s" % rel)
        target = os.path.abspath(os.path.join(dest_root, *parts))
        if not target.startswith(dest_root + os.sep):
            raise ValueError("Path tidak aman di dalam arsip: %s" % rel)

        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(content)
        written.append(target)
    return written
