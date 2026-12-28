"""Aliran angka acak terpisah per keperluan dan per hari.

Dua skenario dengan benih dan nomor ulangan yang sama mendapat pelanggan yang
sama, sehingga selisih hasilnya berasal dari kebijakan.
"""

import numpy as np

_ALIRAN = {"kedatangan": 0, "jumlah": 1, "pilihan": 2, "belanja": 3,
           "respons": 4, "pergi": 5, "layanan": 6}


class Acak:
    def __init__(self, benih: int, ulangan: int):
        self.benih = benih
        self.ulangan = ulangan

    def aliran(self, nama: str, hari: int) -> np.random.Generator:
        kunci = (self.ulangan, _ALIRAN[nama], hari)
        return np.random.default_rng(np.random.SeedSequence(self.benih, spawn_key=kunci))


def waktu_kedatangan(rng: np.random.Generator, batas: list[float], laju: list[float]) -> np.ndarray:
    """Proses Poisson dengan laju tetap per potongan waktu.

    batas: n+1 titik waktu; laju: n laju kedatangan per menit.
    """
    kumulatif = np.concatenate([[0.0], np.cumsum(np.diff(batas) * np.asarray(laju))])
    total = kumulatif[-1]
    if total <= 0:
        return np.empty(0)
    bagian, jumlah = [], 0.0
    while jumlah <= total:
        potongan = jumlah + np.cumsum(rng.standard_exponential(256))
        bagian.append(potongan)
        jumlah = potongan[-1]
    titik = np.concatenate(bagian)
    titik = titik[titik < total]
    potongan = np.searchsorted(kumulatif, titik, side="right") - 1
    return np.asarray(batas)[potongan] + (titik - kumulatif[potongan]) / np.asarray(laju)[potongan]
