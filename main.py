#!/usr/bin/env python3
"""main.py - Antarmuka Aplikasi Kompresi Berkas (CLI dan GUI).

Menjalankan tanpa argumen akan membuka tampilan GUI.

Perintah:
  python main.py gui
  python main.py kompres   FILE_ATAU_FOLDER [-a rle|huffman|lz77|lzw] [-o OUTPUT]
  python main.py dekompres HASIL_KOMPRESI [-o OUTPUT]
  python main.py banding   FILE_ATAU_FOLDER
  python main.py tabel     FILE [-n JUMLAH]
  python main.py info      HASIL_KOMPRESI
"""

import argparse
import sys

import compressor
import huffman
from compressor import format_size


def symbol_label(byte):
    """Representasi byte yang enak dibaca di tabel."""
    if byte == 32:
        return "' ' (spasi)"
    if 33 <= byte <= 126:
        return "'%s'" % chr(byte)
    names = {10: "\\n (baris baru)", 13: "\\r", 9: "\\t (tab)", 0: "\\0"}
    return names.get(byte, "0x%02X" % byte)


def cmd_gui(args):
    try:
        import gui
    except ImportError as exc:
        print("Error: Tkinter tidak tersedia (%s). Pasang Python dengan Tkinter "
              "(pada Windows sudah termasuk saat instalasi)." % exc, file=sys.stderr)
        return 1
    gui.main()
    return 0


def cmd_kompres(args):
    result, dst = compressor.compress_path(args.file, args.algoritma, args.output)
    jenis = "folder, %d file" % result.file_count if result.is_folder else "file"
    print("Algoritma        : %s" % result.algorithm.upper())
    print("Sumber           : %s (%s)" % (args.file, jenis))
    print("Ukuran asli      : %s" % format_size(result.original_size))
    print("Ukuran hasil     : %s -> %s" % (format_size(result.compressed_size), dst))
    print("Rasio kompresi   : %.2f %% (ukuran hasil / ukuran asli)" % result.ratio_percent)
    if result.saving_percent >= 0:
        print("Penghematan      : %.2f %%" % result.saving_percent)
    else:
        print("Penghematan      : %.2f %% (hasil justru MEMBESAR; algoritma ini "
              "kurang cocok untuk data ini)" % result.saving_percent)
    print("Waktu kompresi   : %.4f detik" % result.compress_time)
    return 0


def cmd_dekompres(args):
    dst, size, count = compressor.decompress_file(args.file, args.output)
    if count == 1 and not _is_dir(dst):
        print("Berhasil dekompresi -> %s (%s)" % (dst, format_size(size)))
    else:
        print("Berhasil dekompresi -> folder %s (%d file, %s)" % (dst, count, format_size(size)))
    print("Verifikasi CRC32    : OK (hasil sama persis dengan data asli)")
    return 0


def _is_dir(path):
    import os
    return os.path.isdir(path)


def cmd_banding(args):
    results = compressor.benchmark_path(args.file)
    original = results[0].original_size
    if original == 0:
        print("Data kosong, tidak ada yang dibandingkan.")
        return 1

    print("Perbandingan algoritma untuk: %s (%s)\n" % (args.file, format_size(original)))
    header = "%-9s %11s %11s %10s %10s %12s %12s %6s" % (
        "Algoritma", "Ukuran Asli", "Ukuran Hasil", "Rasio (%)", "Hemat (%)",
        "T.Kompres", "T.Dekompres", "Valid")
    print(header)
    print("-" * len(header))
    for r in results:
        print("%-9s %11s %12s %10.2f %10.2f %10.4f s %10.4f s %6s" % (
            r.algorithm.upper(), format_size(r.original_size),
            format_size(r.compressed_size), r.ratio_percent, r.saving_percent,
            r.compress_time, r.decompress_time, "OK" if r.verified else "GAGAL"))

    best = min(results, key=lambda r: r.compressed_size)
    print("\nHasil terkecil: %s (%s)" % (best.algorithm.upper(),
                                       format_size(best.compressed_size)))
    return 0 if all(r.verified for r in results) else 2


def cmd_tabel(args):
    with open(args.file, "rb") as f:
        data = f.read()
    rows = huffman.code_table(data)
    if not rows:
        print("File kosong.")
        return 1

    total = len(data)
    print("Tabel kode Huffman untuk: %s (%d simbol unik)\n" % (args.file, len(rows)))
    header = "%-16s %10s %9s  %s" % ("Simbol", "Frekuensi", "Persen", "Kode Huffman")
    print(header)
    print("-" * len(header))
    for symbol, freq, code in rows[:args.n]:
        print("%-16s %10d %8.2f%%  %s" % (symbol_label(symbol), freq,
                                         100.0 * freq / total, code))
    if len(rows) > args.n:
        print("... (%d simbol lainnya tidak ditampilkan, gunakan -n untuk menambah)"
              % (len(rows) - args.n))

    avg = sum(f * len(c) for _, f, c in rows) / float(total)
    print("\nRata-rata panjang kode : %.3f bit/simbol (sebelum dikompres: 8 bit)" % avg)
    return 0


def cmd_info(args):
    name, original_size, crc, is_folder = compressor.read_header_file(args.file)
    import os
    print("File           : %s" % args.file)
    print("Jenis isi      : %s" % ("FOLDER" if is_folder else "file tunggal"))
    print("Algoritma      : %s" % name.upper())
    print("Ukuran asli    : %s" % format_size(original_size))
    print("Ukuran berkas  : %s" % format_size(os.path.getsize(args.file)))
    print("CRC32 asli     : %08X" % crc)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Aplikasi Kompresi Berkas - RLE, Huffman, LZ77 (dan LZW). "
                    "Jalankan tanpa argumen untuk membuka GUI.")
    sub = parser.add_subparsers(dest="perintah")
    sub.required = True

    p = sub.add_parser("gui", help="buka tampilan GUI")
    p.set_defaults(fungsi=cmd_gui)

    p = sub.add_parser("kompres", help="kompres sebuah file atau folder")
    p.add_argument("file", help="file atau folder yang akan dikompres")
    p.add_argument("-a", "--algoritma", choices=list(compressor.ALGORITHMS),
                   default="huffman", help="algoritma kompresi (bawaan: huffman)")
    p.add_argument("-o", "--output", help="nama file hasil (bawaan: <sumber>.<ekstensi algoritma>)")
    p.set_defaults(fungsi=cmd_kompres)

    p = sub.add_parser("dekompres", help="kembalikan hasil kompresi ke bentuk semula")
    p.add_argument("file", help="file .rle / .huff / .kres / .lzw yang akan didekompres")
    p.add_argument("-o", "--output", help="file hasil (atau folder tujuan untuk arsip folder)")
    p.set_defaults(fungsi=cmd_dekompres)

    p = sub.add_parser("banding", help="bandingkan semua algoritma pada file/folder")
    p.add_argument("file")
    p.set_defaults(fungsi=cmd_banding)

    p = sub.add_parser("tabel", help="tampilkan tabel kode Huffman sebuah file")
    p.add_argument("file")
    p.add_argument("-n", type=int, default=15, help="jumlah baris yang ditampilkan (bawaan: 15)")
    p.set_defaults(fungsi=cmd_tabel)

    p = sub.add_parser("info", help="tampilkan informasi header hasil kompresi")
    p.add_argument("file")
    p.set_defaults(fungsi=cmd_info)

    return parser


def main(argv=None):
    if argv is None and len(sys.argv) == 1:
        argv = ["gui"]  # klik ganda / tanpa argumen -> buka GUI
    args = build_parser().parse_args(argv)
    try:
        return args.fungsi(args)
    except FileNotFoundError as exc:
        print("Error: file tidak ditemukan: %s" % exc.filename, file=sys.stderr)
    except (OSError, ValueError) as exc:  # termasuk compressor.FormatError
        print("Error: %s" % exc, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
