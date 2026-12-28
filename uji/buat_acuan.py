"""Simpan hasil model ke uji/acuan.json, untuk memeriksa bahwa perubahan kode tidak mengubah perilaku bawaan.

Jalankan hanya jika perilaku bawaan memang sengaja diubah:
    uv run python -m uji.buat_acuan
"""

import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from inti.eksperimen import satu_ulangan
from inti.skenario import baca_mentah, susun, ubah

BERKAS = Path(__file__).with_name("acuan.json")
KASIR = [{"aturan": "tidak_pernah"}, {"aturan": "panjang_antrean", "ambang": 4},
         {"aturan": "jadwal_jam", "mulai": 16.5, "selesai": 20, "jumlah": 1}]


def kasus():
    """Semua gabungan kebijakan, pada toko ramai dengan staf yang absen dan kiriman yang telat."""
    for kasir, prioritas, bantuan, pesan in itertools.product(
            KASIR, ("kasir_dulu", "rak_dulu", "rak_kritis_dulu"),
            ("tidak_pernah", "saat_rak_kosong", "saat_sepi"), ("titik_pesan", "rutin_harian")):
        yield [kasir, prioritas, bantuan, pesan]


def hitung(k) -> dict:
    kasir, prioritas, bantuan, pesan = k
    mentah = ubah(baca_mentah("S0_normal"), {"pengali_kedatangan": 1.7, "staf_serbaguna": 2})
    mentah["kebijakan"] = {"buka_kasir_kedua": kasir, "prioritas_staf": {"aturan": prioritas},
                           "bantuan_staf_tetap": {"aturan": bantuan}, "pesan_ulang": {"aturan": pesan}}
    mentah["kejadian"] = [{"jenis": "staf_absen", "hari": 3}, {"jenis": "telat_kirim", "hari": 2, "mundur_hari": 1}]
    mentah["eksperimen"] = {**mentah["eksperimen"], "hari_pemanasan": 2, "hari_ukur": 5}
    r = satu_ulangan(susun(mentah), 0)
    return {"kpi": {n: None if v != v else round(v, 6) for n, v in r["kpi"].items()},
            "per_hari": [[h["diminta"], h["hilang_antrean"], h["hilang_rak"]] for h in r["per_hari"]]}


if __name__ == "__main__":
    semua = list(kasus())
    with ProcessPoolExecutor() as kolam:
        hasil = list(kolam.map(hitung, semua))
    BERKAS.write_text(json.dumps([{"kebijakan": k, "hasil": h} for k, h in zip(semua, hasil)], indent=1), encoding="utf-8")
    print(len(hasil), "kasus tersimpan")
