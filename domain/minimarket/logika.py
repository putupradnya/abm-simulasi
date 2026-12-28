"""Logika agen sebagai daftar aturan JIKA-MAKA yang bisa dibaca dan diubah tanpa menyentuh kode.

Aturan diperiksa dari atas. Yang pertama cocok dan bisa dilakukan akan dipakai.
Jika skenario tidak menulis aturannya sendiri, aturan disusun dari parameter dan kebijakan oleh bawaan().
"""

import operator
from typing import Literal

from pydantic import Field, model_validator

from inti.skenario import Ketat

BANDING = {">=": operator.ge, ">": operator.gt, "=": operator.eq, "<": operator.lt, "<=": operator.le}

# ---------- yang bisa dilihat agen: nama -> (label, satuan, cara mengukur) ----------
UKURAN_STAF = {
    "antrean": ("antrean", "orang", lambda m, s: len(m.antrean)),
    "belum_ditangani": ("antrean yang belum dituju rekan", "orang", lambda m, s: len(m.antrean) - s.rekan_menuju_kasir()),
    "menuju_kasir": ("rekan yang sedang menuju kasir", "orang", lambda m, s: s.rekan_menuju_kasir()),
    "rak_kosong": ("rak kosong yang belum ditangani rekan", "rak", lambda m, s: m.rak_kosong_bagi(s)),
    "tugas": ("tugas rak yang menunggu", "tugas", lambda m, s: m.jumlah_tugas()),
    "pekerjaan_rak": ("tugas rak yang menunggu atau sedang dikerjakannya", "tugas",
                      lambda m, s: m.jumlah_tugas() + (s.tugas is not None and m.buka_sekarang)),
    "jam": ("jam", "jam", lambda m, s: m.jam),
    "nomor": ("nomor staf", "", lambda m, s: s.nomor + 1),
}
UKURAN_PELANGGAN = {
    "antrean": ("antrean", "orang", lambda m, a: len(m.antrean)),
    "keranjang": ("isi keranjang", "barang", lambda m, a: len(a.keranjang)),
    "gagal": ("barang yang tidak didapat", "barang", lambda m, a: a.gagal),
    "jam": ("jam", "jam", lambda m, a: m.jam),
}
# Untuk pesanan, yang diamati adalah satu kategori barang, bukan satu agen.
UKURAN_PESAN = {
    "posisi_stok": ("stok rak, gudang, dan pesanan", "unit", lambda m, k: m.rak[k] + m.gudang[k] + m.dipesan[k]),
    "stok_toko": ("stok rak dan gudang", "unit", lambda m, k: m.rak[k] + m.gudang[k]),
    "dipesan": ("barang yang sedang dipesan", "unit", lambda m, k: m.dipesan[k]),
}
AKSI_STAF = {
    "layani": ("layani pelanggan berikutnya", "di kasir"),
    "siaga": ("tetap siaga di kasir", "di kasir"),
    "ke_rak": ("pindah ke rak", "di kasir"),
    "ke_kasir": ("pindah ke kasir", "di rak"),
    "kerjakan": ("kerjakan tugas rak berikutnya", "di rak"),
}
AKSI_PESAN = {"pesan": "pesan sebanyak", "pesan_sampai": "pesan sampai stok menjadi"}
TUGAS = {"rak_kosong": "rak kosong", "kiriman": "terima kiriman", "rak_menipis": "rak paling menipis"}
RESPONS = {"ganti": "ambil barang lain", "pindah": "beli di toko lain", "tunda": "tunda", "batal": "batal"}

Banding = Literal[">=", ">", "=", "<", "<="]


class SyaratStaf(Ketat):
    ukuran: Literal[tuple(UKURAN_STAF)]
    banding: Banding
    nilai: float = Field(ge=-100, le=10000)


class SyaratPelanggan(SyaratStaf):
    ukuran: Literal[tuple(UKURAN_PELANGGAN)]


class SyaratPesan(SyaratStaf):
    ukuran: Literal[tuple(UKURAN_PESAN)]


class Aturan(Ketat):
    aktif: bool = True
    jika: list[SyaratStaf] = []  # semua syarat harus terpenuhi, kosong berarti selalu

    def cocok(self, tabel, model, subjek) -> bool:
        return self.aktif and all(
            BANDING[s.banding](tabel[s.ukuran][2](model, subjek), s.nilai) for s in self.jika)

    def terlihat(self, tabel, model, subjek) -> dict:
        """Nilai yang dilihat agen saat memutuskan, untuk ditampilkan."""
        return {s.ukuran: round(tabel[s.ukuran][2](model, subjek), 2) for s in self.jika}


class AturanStaf(Aturan):
    maka: Literal[tuple(AKSI_STAF)]


class KasusRakKosong(Aturan):
    jika: list[SyaratPelanggan] = []
    ganti: float = Field(ge=0, le=100)
    pindah: float = Field(ge=0, le=100)
    tunda: float = Field(ge=0, le=100)
    batal: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def _total(self):
        total = self.ganti + self.pindah + self.tunda + self.batal
        if abs(total - 100) > 0.01:
            raise ValueError(f"total empat peluang harus 100%, sekarang {total:g}%")
        return self


class KasusAntrean(Aturan):
    jika: list[SyaratPelanggan] = []
    peluang: float = Field(ge=0, le=100)      # % pergi saat syarat baru terpenuhi
    naik: float = Field(0, ge=0, le=100)      # tambahan % untuk tiap orang di atas batas antrean

    def peluang_pergi(self, antrean: int) -> float:
        batas = next((s.nilai + (s.banding == ">") for s in self.jika
                      if s.ukuran == "antrean" and s.banding in (">=", ">")), None)
        lebih = 0 if batas is None else max(antrean - batas, 0)
        return min(self.peluang + self.naik * lebih, 100)


class AturanPesan(Aturan):
    jika: list[SyaratPesan] = []
    maka: Literal[tuple(AKSI_PESAN)]
    jumlah: int = Field(ge=0, le=5000)


class Logika(Ketat):
    """Bagian yang kosong memakai aturan bawaan."""
    pelanggan_rak: list[KasusRakKosong] | None = None
    pelanggan_antrean: list[KasusAntrean] | None = None
    staf_tetap: list[AturanStaf] | None = None
    staf_serbaguna: list[AturanStaf] | None = None
    urutan_tugas: list[Literal[tuple(TUGAS)]] | None = None
    pesanan: list[AturanPesan] | None = None

    @model_validator(mode="after")
    def _masuk_akal(self):
        if self.staf_tetap is not None and not any(a.aktif and a.maka == "layani" for a in self.staf_tetap):
            raise ValueError('staf tetap harus punya aturan aktif "layani pelanggan berikutnya"')
        if self.urutan_tugas is not None and sorted(self.urutan_tugas) != sorted(TUGAS):
            raise ValueError("urutan_tugas harus memuat " + ", ".join(TUGAS) + ", masing-masing sekali")
        return self


# Parameter dan kebijakan yang tidak berlaku lagi saat bagian logika ini ditulis sendiri.
DIGANTIKAN = {
    "pelanggan_rak": ("respons_ganti", "respons_pindah", "respons_tunda", "respons_batal"),
    "pelanggan_antrean": ("ambang_antrean_pergi", "kenaikan_peluang_pergi"),
    "staf_tetap": ("bantuan_staf_tetap",),
    "staf_serbaguna": ("buka_kasir_kedua", "prioritas_staf"),
    "urutan_tugas": (),
    "pesanan": ("pesan_ulang", "titik_pesan"),
}


def bawaan(p, k) -> Logika:
    """Susun aturan dari parameter p dan kebijakan k."""
    def syarat(ukuran, banding, nilai):
        return {"ukuran": ukuran, "banding": banding, "nilai": nilai}

    ada_antrean = syarat("antrean", ">=", 1)
    rak = {"kasir_dulu": [], "rak_dulu": [syarat("pekerjaan_rak", "=", 0)],
           "rak_kritis_dulu": [syarat("rak_kosong", "=", 0)]}[k.prioritas_staf.aturan]
    kasir = k.buka_kasir_kedua
    serbaguna = []
    if kasir.aturan == "panjang_antrean":
        serbaguna = [
            {"jika": [ada_antrean, *rak], "maka": "layani"},
            {"jika": [syarat("antrean", ">=", kasir.ambang), syarat("menuju_kasir", "=", 0), *rak], "maka": "ke_kasir"}]
    elif kasir.aturan == "jadwal_jam":
        jadwal = [syarat("jam", ">=", kasir.mulai), syarat("jam", "<", kasir.selesai),
                  syarat("nomor", "<=", kasir.jumlah), *rak]
        serbaguna = [{"jika": [ada_antrean, *jadwal], "maka": "layani"},
                     {"jika": jadwal, "maka": "siaga"}, {"jika": jadwal, "maka": "ke_kasir"}]
    serbaguna += [{"jika": [], "maka": "ke_rak"}, {"jika": [syarat("tugas", ">=", 1)], "maka": "kerjakan"}]

    bantu = {"tidak_pernah": [], "saat_sepi": [{"jika": [syarat("tugas", ">=", 1)], "maka": "ke_rak"}],
             "saat_rak_kosong": [{"jika": [syarat("rak_kosong", ">=", 1)], "maka": "ke_rak"}]}
    tetap = [{"jika": [ada_antrean], "maka": "layani"},
             {"jika": [syarat("belum_ditangani", ">=", 1)], "maka": "ke_kasir"},
             *bantu[k.bantuan_staf_tetap.aturan],
             {"jika": [syarat("tugas", ">=", 1)], "maka": "kerjakan"},
             {"jika": [syarat("pekerjaan_rak", "=", 0)], "maka": "ke_kasir"}]

    naik = p.kenaikan_peluang_pergi * 100
    return Logika(
        pelanggan_rak=[{"ganti": p.respons_ganti, "pindah": p.respons_pindah,
                        "tunda": p.respons_tunda, "batal": p.respons_batal}],
        pelanggan_antrean=[{"jika": [syarat("antrean", ">=", p.ambang_antrean_pergi)], "peluang": naik, "naik": naik}],
        staf_tetap=tetap, staf_serbaguna=serbaguna, urutan_tugas=["rak_kosong", "kiriman", "rak_menipis"],
        pesanan=[{"jika": [syarat("posisi_stok", "<=", p.titik_pesan)], "maka": "pesan", "jumlah": p.jumlah_pesan}
                 if k.pesan_ulang.aturan == "titik_pesan" else
                 {"jika": [], "maka": "pesan_sampai", "jumlah": p.titik_pesan}])


def lengkap(p, k, logika: Logika | None) -> Logika:
    """Aturan yang benar-benar berlaku: tulisan sendiri jika ada, selebihnya bawaan."""
    dasar = bawaan(p, k)
    if logika is None:
        return dasar
    return dasar.model_copy(update={n: v for n in Logika.model_fields if (v := getattr(logika, n)) is not None})


# ---------- kalimat untuk ditampilkan ----------
def _angka(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def kalimat_syarat(tabel, s) -> str:
    label, satuan, _ = tabel[s.ukuran]
    if s.ukuran == "jam":
        menit = round(s.nilai * 60)
        return f"jam {s.banding} {menit // 60:02d}.{menit % 60:02d}".replace(">=", "≥").replace("<=", "≤")
    if s.nilai == 0 and s.banding == "=":
        return f"tidak ada {label}"
    if s.nilai == 1 and s.banding == ">=":
        return f"ada {label}"
    return f"{label} {s.banding} {_angka(s.nilai)} {satuan}".strip().replace(">=", "≥").replace("<=", "≤")


def kalimat_jika(tabel, aturan) -> str:
    isi = " dan ".join(kalimat_syarat(tabel, s) for s in aturan.jika)
    isi = f"jika {isi}" if isi else "selain itu"
    if isinstance(aturan, AturanStaf):  # tiap aksi staf hanya mungkin di satu tempat
        isi = f"{AKSI_STAF[aturan.maka][1]}, {isi}"
    return isi[0].upper() + isi[1:]


def kalimat_maka(aturan) -> str:
    if isinstance(aturan, AturanStaf):
        return AKSI_STAF[aturan.maka][0]
    if isinstance(aturan, AturanPesan):
        return f"{AKSI_PESAN[aturan.maka]} {aturan.jumlah} unit"
    if isinstance(aturan, KasusAntrean):
        naik = f", naik {_angka(aturan.naik)}% tiap orang di atas batas" if aturan.naik else ""
        return f"pergi dengan peluang {_angka(aturan.peluang)}%{naik}"
    return ", ".join(f"{RESPONS[n]} {_angka(getattr(aturan, n))}%" for n in RESPONS)


TABEL = {"pelanggan_rak": UKURAN_PELANGGAN, "pelanggan_antrean": UKURAN_PELANGGAN, "staf_tetap": UKURAN_STAF,
         "staf_serbaguna": UKURAN_STAF, "pesanan": UKURAN_PESAN}


def kalimat(logika: Logika) -> dict:
    """Semua aturan dalam bentuk kalimat, per bagian."""
    isi = {n: [{"jika": kalimat_jika(t, a), "maka": kalimat_maka(a), "aktif": a.aktif} for a in getattr(logika, n)]
           for n, t in TABEL.items()}
    ukuran = {u: [label, satuan] for t in TABEL.values() for u, (label, satuan, _) in t.items()}
    return isi | {"ukuran": ukuran, "urutan_tugas": [TUGAS[x] for x in logika.urutan_tugas]}
