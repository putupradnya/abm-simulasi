"""Susun halaman animasi dari rekaman model."""

import json
from pathlib import Path

CETAKAN = Path(__file__).with_name("animasi.html")
TOKO_3D = Path(__file__).with_name("toko3d.js")
WARNA = {
    "light": {"skema": "light", "dasar": "#ffffff", "teks": "#191919", "redup": "#5c5c5c", "bidang": "#ececec", "garis": "#d4d4d4",
              "utama": "#1a5fb4", "fokus": "#1a5fb4", "pelanggan": "#257de0", "tetap": "#00b894",
              "serbaguna": "#f47230", "isi": "#8f9aa6", "tipis": "#d18f00", "bahaya": "#c62828", "kasir": "#4a5561"},
    "dark": {"skema": "dark", "dasar": "#191919", "teks": "#efefef", "redup": "#a8a8a8", "bidang": "#2e2e2e", "garis": "#454545",
             "utama": "#1f66c1", "fokus": "#62a0ea", "pelanggan": "#4b9bf0", "tetap": "#00b899",
             "serbaguna": "#f07a3c", "isi": "#75808c", "tipis": "#d9a11f", "bahaya": "#ff7b72", "kasir": "#b4bec9"},
}


def halaman(rekaman: list[tuple[str, dict]], mode: str) -> str:
    """rekaman berisi pasangan nama skenario dan rekaman harinya."""
    def aman(x):  # nama skenario berasal dari pengguna, jangan sampai menutup tag script
        return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    data = [{"nama": nama, "rekaman": r} for nama, r in rekaman]
    isi = CETAKAN.read_text(encoding="utf-8")
    isi = isi.replace("__TOKO3D__", TOKO_3D.read_text(encoding="utf-8"), 1)
    return isi.replace("__WARNA__", aman(WARNA[mode]), 1).replace("__DATA__", aman(data), 1)
