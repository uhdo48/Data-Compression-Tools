"""gui.py - Mode GUI (Tkinter) untuk Aplikasi Kompresi Berkas.

Jalankan dengan:  python gui.py      atau      python main.py gui

Tkinter sudah termasuk pada instalasi Python di Windows/macOS.
(Linux: sudo apt install python3-tk)

Proses kompresi dijalankan di thread terpisah supaya jendela tidak "hang"
saat memproses file besar.
"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import compressor
from compressor import format_size

ALGO_CHOICES = [
    ("RLE (.rle)", "rle"),
    ("Huffman (.huff)", "huffman"),
    ("LZ77 (.kres)", "lz77"),
    ("LZW (.lzw, tambahan)", "lzw"),
]

# (kunci, judul kolom, lebar, rata)
COLUMNS = [
    ("algo", "Algoritma", 90, "w"),
    ("asli", "Ukuran Asli", 100, "e"),
    ("hasil", "Ukuran Hasil", 105, "e"),
    ("rasio", "Rasio Kompresi (%)", 150, "e"),
    ("hemat", "Hemat (%)", 90, "e"),
    ("tkomp", "Waktu Kompresi", 135, "e"),
    ("tdekomp", "Waktu Dekompresi", 150, "e"),
    ("valid", "Valid", 60, "center"),
]

COMPRESSED_TYPES = [
    ("Berkas hasil kompresi", "*.kres *.huff *.rle *.lzw *.dct"),
    ("Semua berkas", "*.*"),
]


class App:
    def __init__(self, root):
        self.root = root
        root.title("Aplikasi Kompresi Berkas - RLE, Huffman, LZ77")
        root.geometry("960x640")
        root.minsize(900, 560)

        self.src_var = tk.StringVar()
        self.algo_var = tk.StringVar(value="huffman")
        self.out_var = tk.StringVar()
        self.dsrc_var = tk.StringVar()
        self.dout_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Siap. Pilih file atau folder untuk dikompres.")
        self.summary_var = tk.StringVar()
        self.buttons = []

        self._build()

    # ------------------------------------------------------------------
    # Pembuatan tampilan
    # ------------------------------------------------------------------
    def _button(self, parent, text, command):
        btn = ttk.Button(parent, text=text, command=command)
        self.buttons.append(btn)
        return btn

    def _build(self):
        ttk.Label(self.root, text="Aplikasi Kompresi Berkas",
                  font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=12, pady=(12, 0))
        ttk.Label(self.root, text="Kompres file atau folder dengan RLE, Huffman, dan LZ77. "
                                  "Hasil dekompresi dijamin sama persis dengan aslinya (diverifikasi CRC32).",
                  wraplength=900, justify="left").pack(anchor="w", padx=12, pady=(0, 6))

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="x", padx=12, pady=6)
        notebook.add(self._build_compress_tab(notebook), text="  Kompres  ")
        notebook.add(self._build_decompress_tab(notebook), text="  Dekompres  ")

        frame = ttk.LabelFrame(self.root, text="Hasil dan Perbandingan")
        frame.pack(fill="both", expand=True, padx=12, pady=6)
        self.tree = ttk.Treeview(frame, columns=[c[0] for c in COLUMNS],
                                 show="headings", height=6)
        for key, title, width, anchor in COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor=anchor, stretch=True)
        self.tree.tag_configure("best", background="#d8f3dc", foreground="#14213d")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        ttk.Label(frame, textvariable=self.summary_var, wraplength=860,
                  justify="left").pack(anchor="w", padx=8, pady=(0, 8))

        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=12, pady=(0, 10))
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=160)
        self.progress.pack(side="right")
        ttk.Label(bar, textvariable=self.status_var).pack(side="left")

    def _build_compress_tab(self, parent):
        tab = ttk.Frame(parent, padding=12)
        tab.columnconfigure(1, weight=1)

        ttk.Label(tab, text="Sumber:").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(tab, textvariable=self.src_var).grid(row=0, column=1, sticky="ew", padx=8)
        box = ttk.Frame(tab)
        box.grid(row=0, column=2)
        self._button(box, "File...", self.choose_file).pack(side="left", padx=2)
        self._button(box, "Folder...", self.choose_folder).pack(side="left", padx=2)

        ttk.Label(tab, text="Algoritma:").grid(row=1, column=0, sticky="w", pady=5)
        algo = ttk.Frame(tab)
        algo.grid(row=1, column=1, columnspan=2, sticky="w", padx=8)
        for text, value in ALGO_CHOICES:
            ttk.Radiobutton(algo, text=text, value=value,
                            variable=self.algo_var).pack(side="left", padx=(0, 14))

        ttk.Label(tab, text="Simpan ke:").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(tab, textvariable=self.out_var).grid(row=2, column=1, sticky="ew", padx=8)
        self._button(tab, "Ubah...", self.choose_output).grid(row=2, column=2)
        ttk.Label(tab, text="Kosongkan agar disimpan otomatis di samping sumber.",
                  foreground="gray").grid(row=3, column=1, sticky="w", padx=8)

        actions = ttk.Frame(tab)
        actions.grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self._button(actions, "Mulai Kompres", self.do_compress).pack(side="left", padx=(0, 8))
        self._button(actions, "Bandingkan Semua Algoritma",
                     self.do_compare).pack(side="left")
        return tab

    def _build_decompress_tab(self, parent):
        tab = ttk.Frame(parent, padding=12)
        tab.columnconfigure(1, weight=1)

        ttk.Label(tab, text="Berkas kompresi:").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(tab, textvariable=self.dsrc_var).grid(row=0, column=1, sticky="ew", padx=8)
        self._button(tab, "Pilih...", self.choose_dfile).grid(row=0, column=2)

        ttk.Label(tab, text="Simpan ke:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(tab, textvariable=self.dout_var).grid(row=1, column=1, sticky="ew", padx=8)
        self._button(tab, "Ubah...", self.choose_doutput).grid(row=1, column=2)
        ttk.Label(tab, text="Kosongkan agar otomatis (file: nama_dekompresi.ext, "
                            "folder: nama_dekompresi/).",
                  foreground="gray").grid(row=2, column=1, sticky="w", padx=8)

        self._button(tab, "Mulai Dekompres", self.do_decompress).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        return tab

    # ------------------------------------------------------------------
    # Pemilihan file / folder
    # ------------------------------------------------------------------
    def choose_file(self):
        path = filedialog.askopenfilename(title="Pilih file yang akan dikompres")
        if path:
            self.src_var.set(path)
            self.out_var.set("")

    def choose_folder(self):
        path = filedialog.askdirectory(title="Pilih folder yang akan dikompres")
        if path:
            self.src_var.set(path)
            self.out_var.set("")

    def choose_output(self):
        algo = self.algo_var.get()
        ext = compressor.ALGORITHMS[algo][2]
        src = self.src_var.get().strip()
        initial = os.path.basename(compressor.default_compress_name(src, algo)) if src else ""
        path = filedialog.asksaveasfilename(
            title="Simpan hasil kompresi sebagai", defaultextension=ext,
            initialfile=initial,
            filetypes=[("Berkas kompresi", "*" + ext), ("Semua berkas", "*.*")])
        if path:
            self.out_var.set(path)

    def choose_dfile(self):
        path = filedialog.askopenfilename(title="Pilih berkas hasil kompresi",
                                          filetypes=COMPRESSED_TYPES)
        if path:
            self.dsrc_var.set(path)
            self.dout_var.set("")

    def choose_doutput(self):
        src = self.dsrc_var.get().strip()
        if not src or not os.path.isfile(src):
            messagebox.showinfo("Pilih berkas dulu", "Pilih berkas hasil kompresi terlebih dahulu.")
            return
        try:
            _, _, _, is_folder = compressor.read_header_file(src)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Berkas tidak valid", str(exc))
            return
        if is_folder:
            path = filedialog.askdirectory(title="Pilih folder tujuan ekstraksi")
        else:
            path = filedialog.asksaveasfilename(
                title="Simpan hasil dekompresi sebagai",
                initialfile=os.path.basename(compressor.default_decompress_name(src)))
        if path:
            self.dout_var.set(path)

    # ------------------------------------------------------------------
    # Aksi
    # ------------------------------------------------------------------
    def _check_source(self):
        src = self.src_var.get().strip()
        if not src or not os.path.exists(src):
            messagebox.showwarning("Sumber belum dipilih",
                                   "Pilih file atau folder yang valid terlebih dahulu.")
            return None
        return src

    def do_compress(self):
        src = self._check_source()
        if not src:
            return
        algo = self.algo_var.get()
        dst = self.out_var.get().strip() or None
        self.run_async("Mengompres dengan %s ..." % algo.upper(),
                       lambda: compressor.compress_path(src, algo, dst),
                       self.on_compressed)

    def do_compare(self):
        src = self._check_source()
        if not src:
            return
        self.run_async("Membandingkan semua algoritma ...",
                       lambda: compressor.benchmark_path(src), self.on_compared)

    def do_decompress(self):
        src = self.dsrc_var.get().strip()
        if not src or not os.path.isfile(src):
            messagebox.showwarning("Berkas belum dipilih",
                                   "Pilih berkas hasil kompresi yang valid terlebih dahulu.")
            return
        dst = self.dout_var.get().strip() or None
        self.run_async("Mendekompresi ...",
                       lambda: compressor.decompress_file(src, dst), self.on_decompressed)

    # ------------------------------------------------------------------
    # Thread latar belakang
    # ------------------------------------------------------------------
    def run_async(self, message, work, done):
        self.set_busy(True, message)
        results = queue.Queue()

        def target():
            try:
                results.put(("ok", work()))
            except Exception as exc:  # ditampilkan ke pengguna
                results.put(("error", exc))

        threading.Thread(target=target, daemon=True).start()
        self.root.after(100, lambda: self._poll(results, done))

    def _poll(self, results, done):
        try:
            kind, value = results.get_nowait()
        except queue.Empty:
            self.root.after(100, lambda: self._poll(results, done))
            return
        self.set_busy(False)
        if kind == "ok":
            done(value)
        else:
            self.status_var.set("Gagal.")
            if isinstance(value, FileNotFoundError):
                msg = "File tidak ditemukan: %s" % value.filename
            else:
                msg = str(value)
            messagebox.showerror("Terjadi kesalahan", msg)

    def set_busy(self, busy, message=None):
        for btn in self.buttons:
            btn.config(state="disabled" if busy else "normal")
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()
        if message:
            self.status_var.set(message)

    # ------------------------------------------------------------------
    # Menampilkan hasil
    # ------------------------------------------------------------------
    def clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def add_row(self, r, with_decompress=True, tag=""):
        self.tree.insert("", "end", tags=(tag,) if tag else (), values=(
            r.algorithm.upper(),
            format_size(r.original_size),
            format_size(r.compressed_size),
            "%.2f" % r.ratio_percent,
            "%.2f" % r.saving_percent,
            "%.4f detik" % r.compress_time,
            ("%.4f detik" % r.decompress_time) if with_decompress else "-",
            ("OK" if r.verified else "GAGAL") if with_decompress else "-",
        ))

    def on_compressed(self, value):
        r, dst = value
        self.clear_tree()
        self.add_row(r, with_decompress=False)
        jenis = "folder (%d file)" % r.file_count if r.is_folder else "file"
        text = ("Sumber: %s.   Ukuran Asli: %s   |   Ukuran Hasil: %s   |   "
                "Rasio Kompresi: %.2f%%   |   Waktu Kompresi: %.4f detik"
                % (jenis, format_size(r.original_size), format_size(r.compressed_size),
                   r.ratio_percent, r.compress_time))
        if r.saving_percent < 0:
            text += "\nPerhatian: hasil lebih besar dari aslinya. Coba algoritma lain."
        self.summary_var.set(text)
        self.status_var.set("Selesai. Tersimpan di: %s" % dst)

    def on_compared(self, results):
        self.clear_tree()
        best = min(results, key=lambda r: r.compressed_size)
        for r in results:
            self.add_row(r, tag="best" if r is best else "")
        self.summary_var.set("Hasil terkecil: %s (%s). Baris hijau = ukuran hasil paling kecil."
                             % (best.algorithm.upper(), format_size(best.compressed_size)))
        self.status_var.set("Perbandingan selesai (tidak ada file yang disimpan).")

    def on_decompressed(self, value):
        dst, size, count = value
        self.clear_tree()
        if os.path.isdir(dst):
            text = "Berhasil! %d file (%s) diekstrak ke folder:\n%s" % (count, format_size(size), dst)
        else:
            text = "Berhasil! File (%s) dipulihkan ke:\n%s" % (format_size(size), dst)
        self.summary_var.set(text + "\nVerifikasi CRC32: OK, hasil sama persis dengan data asli.")
        self.status_var.set("Dekompresi selesai.")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
