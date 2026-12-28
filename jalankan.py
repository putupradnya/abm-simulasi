"""Jalankan skenario dari terminal.

Contoh:
  uv run python jalankan.py S0_normal S1_ramai
  uv run python jalankan.py S1_ramai --rentang buka_kasir_kedua.ambang=2,3,4,6
"""

import argparse
import sys
from pathlib import Path

import yaml

from domain import ambil_domain
from inti.eksperimen import bentangkan, jalankan, simpan
from inti.skenario import KesalahanSkenario, daftar, muat
from inti.statistik import bandingkan, ringkas


def main():
    a = argparse.ArgumentParser(description="Bandingkan skenario. Yang pertama menjadi acuan.")
    a.add_argument("skenario", nargs="*", help=f"nama atau file YAML. Tersedia: {', '.join(daftar())}")
    a.add_argument("--rentang", action="append", default=[], metavar="NAMA=A,B,C",
                   help="uji beberapa nilai pada satu skenario, boleh diulang")
    a.add_argument("--uji-rentang", action="store_true", help="pakai uji_rentang dari file skenario")
    a.add_argument("--ulangan", type=int)
    a.add_argument("--benih", type=int)
    a.add_argument("--tanpa-simpan", action="store_true")
    o = a.parse_args()
    try:
        semua = [muat(n) for n in (o.skenario or ["S0_normal"])]
        if o.rentang or o.uji_rentang:
            if len(semua) != 1:
                raise KesalahanSkenario("Uji rentang hanya untuk satu skenario.")
            rentang = {}
            for r in o.rentang:
                nama, sama, isi = r.partition("=")
                if not sama:
                    raise KesalahanSkenario(f"Tulis --rentang sebagai NAMA=A,B,C, bukan '{r}'.")
                rentang[nama] = [yaml.safe_load(x) for x in isi.split(",")]
            semua = bentangkan(semua[0], rentang or None)
        if o.ulangan is not None and not 1 <= o.ulangan <= 1000:
            raise KesalahanSkenario("--ulangan harus 1 sampai 1000.")
        hasil = jalankan(semua, o.ulangan, o.benih,
                         lapor=lambda n, t: print(f"\r{n}/{t} simulasi", end="", file=sys.stderr))
    except KesalahanSkenario as e:
        sys.exit(f"Skenario tidak bisa dijalankan:\n{e}")
    print(file=sys.stderr)

    kpi = ambil_domain(semua[0].domain).kpi
    r = ringkas(hasil.ulangan, list(kpi))
    r["teks"] = [f"{x:.2f} ±{s:.2f}" for x, s in zip(r.rata, r.selang)]
    tabel = r.pivot(index="kpi", columns="skenario", values="teks")
    tabel = tabel.loc[list(kpi), [s.nama for s in semua]]
    tabel.index = [f"{kpi[k][0]} ({kpi[k][1]})" for k in tabel.index]
    print(tabel.to_string())
    if len(semua) > 1:
        acuan = semua[0].nama
        b = bandingkan(hasil.ulangan, acuan, ["hilang_persen", "tunggu_sibuk"])
        print(f"\nSelisih terhadap '{acuan}' (selang 95%):")
        for x in b.itertuples():
            tanda = "" if x.jelas else "  belum jelas berbeda"
            print(f"  {x.skenario}: {kpi[x.kpi][0]} {x.selisih:+.2f} ±{x.selang:.2f}{tanda}")
    for s in semua:
        for p in s.peringatan:
            print(f"Peringatan, {s.nama}: {p}")
    if not all(s.terkalibrasi for s in semua):
        print("\nModel belum dikalibrasi. Hasil ini menunjukkan perilaku model, bukan rekomendasi toko.")
    if not o.tanpa_simpan:
        print(f"Disimpan di {simpan(hasil, Path(__file__).parent / 'hasil')}")


if __name__ == "__main__":
    main()
