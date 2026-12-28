"""Jalankan banyak ulangan secara paralel dan simpan hasilnya."""

import itertools
import json
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml

from inti.skenario import KesalahanSkenario, Skenario, susun, ubah

VERSI_MODEL = "0.3.0"


@dataclass
class Hasil:
    ulangan: pd.DataFrame   # satu baris per skenario dan ulangan
    per_jam: pd.DataFrame
    per_hari: pd.DataFrame
    skenario: list[Skenario]


def satu_ulangan(s: Skenario, ulangan: int) -> dict:
    from domain import ambil_domain

    model = ambil_domain(s.domain).Model(s, ulangan)
    model.jalankan()
    return model.hasil()


def jalankan(daftar: list[Skenario], ulangan: int | None = None, benih: int | None = None,
             pekerja: int | None = None, lapor=None) -> Hasil:
    """ulangan dan benih dari skenario pertama dipakai untuk semua agar bisa dipasangkan."""
    nama = [s.nama for s in daftar]
    if len(set(nama)) != len(nama):
        raise KesalahanSkenario("Nama skenario yang dibandingkan harus berbeda.")
    ulangan = ulangan or daftar[0].eksperimen.ulangan
    benih = daftar[0].eksperimen.benih if benih is None else benih
    for s in daftar:
        s.eksperimen = s.eksperimen.model_copy(update={"benih": benih, "ulangan": ulangan})
    tugas = list(itertools.product(range(len(daftar)), range(ulangan)))
    terkumpul = {}
    pekerja = min(pekerja or os.cpu_count() or 1, len(tugas))
    if pekerja == 1:
        for n, (i, u) in enumerate(tugas, 1):
            terkumpul[i, u] = satu_ulangan(daftar[i], u)
            if lapor:
                lapor(n, len(tugas))
    else:
        with ProcessPoolExecutor(pekerja) as kolam:
            janji = {kolam.submit(satu_ulangan, daftar[i], u): (i, u) for i, u in tugas}
            for n, f in enumerate(as_completed(janji), 1):
                terkumpul[janji[f]] = f.result()
                if lapor:
                    lapor(n, len(tugas))
    tabel = {"kpi": [], "per_jam": [], "per_hari": []}
    for i, u in tugas:
        kunci = {"skenario": nama[i], "ulangan": u}
        r = terkumpul[i, u]
        tabel["kpi"].append({**kunci, **r["kpi"]})
        for bagian in ("per_jam", "per_hari"):
            tabel[bagian] += [{**kunci, **b} for b in r[bagian]]
    return Hasil(pd.DataFrame(tabel["kpi"]), pd.DataFrame(tabel["per_jam"]),
                 pd.DataFrame(tabel["per_hari"]), daftar)


def bentangkan(s: Skenario, rentang: dict[str, list] | None = None) -> list[Skenario]:
    """Buat satu skenario untuk setiap kombinasi nilai uji rentang."""
    rentang = rentang or s.eksperimen.uji_rentang
    if not rentang:
        raise KesalahanSkenario("Uji rentang kosong. Isi eksperimen.uji_rentang.")
    keluar = []
    for kombinasi in itertools.product(*rentang.values()):
        perubahan = dict(zip(rentang, kombinasi))
        mentah = ubah(s.mentah, perubahan)
        # Nilai yang tidak bervariasi tidak perlu disebut di nama.
        mentah["nama"] = ", ".join(f"{k}={v}" for k, v in perubahan.items()
                                   if len(rentang[k]) > 1) or s.nama
        keluar.append(susun(mentah))
    return keluar


def simpan(hasil: Hasil, folder: Path) -> Path:
    tujuan = folder / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    tujuan.mkdir(parents=True)
    hasil.ulangan.to_parquet(tujuan / "ulangan.parquet")
    hasil.per_jam.to_parquet(tujuan / "per_jam.parquet")
    hasil.per_hari.to_parquet(tujuan / "per_hari.parquet")
    (tujuan / "skenario.yaml").write_text(yaml.safe_dump_all(
        [{k: v for k, v in s.mentah.items() if not k.startswith("_")}
         | {"eksperimen": s.eksperimen.model_dump()} for s in hasil.skenario],
        allow_unicode=True, sort_keys=False), encoding="utf-8")
    (tujuan / "info.json").write_text(json.dumps({
        "versi_model": VERSI_MODEL,
        "dibuat": datetime.now().isoformat(timespec="seconds"),
        "benih": hasil.skenario[0].eksperimen.benih,
        "ulangan": hasil.skenario[0].eksperimen.ulangan,
        "peringatan": {s.nama: s.peringatan for s in hasil.skenario},
        "terkalibrasi": {s.nama: s.terkalibrasi for s in hasil.skenario},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return tujuan
