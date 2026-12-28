import json
import math

import numpy as np
import pytest

from domain.minimarket.model import ModelMinimarket
from domain.minimarket.rekaman import rekam_sehari
from inti.eksperimen import jalankan, satu_ulangan
from inti.skenario import KesalahanSkenario, baca_mentah, daftar, muat, rangkai, susun, ubah
from uji import buat_acuan


def buat(perubahan=None, kejadian=None, dasar="S0_normal", nama=None, **eksperimen):
    mentah = ubah(baca_mentah(dasar), perubahan or {})
    if kejadian is not None:
        mentah["kejadian"] = kejadian
    if nama:
        mentah["nama"] = nama
    mentah["eksperimen"] = {**mentah["eksperimen"], **eksperimen}
    return susun(mentah)


def model_jalan(s, ulangan=0):
    m = ModelMinimarket(s, ulangan)
    m.jalankan()
    return m


def kebijakan(s, nama, isi):
    return susun(rangkai({"versi_skema": 1, "domain": "minimarket", "nama": s.nama,
                          "dasar": "S0_normal", "parameter": s.mentah["parameter"],
                          "kebijakan": {nama: isi}, "eksperimen": s.mentah["eksperimen"]}))


# ---------- verifikasi terhadap teori ----------
def uji_antrean_cocok_dengan_rumus_mm1():
    """Toko buka 24 jam, laju tetap, tanpa stok dan tanpa pelanggan pergi."""
    jarak, layanan = 1.207, 0.871
    s = buat({"hitung_stok": False, "staf_serbaguna": 0, "kenaikan_peluang_pergi": 0,
              "jarak_kedatangan_normal": jarak, "layanan_normal": layanan,
              "jam_buka": 0, "jam_tutup": 24, "jam_sibuk_mulai": 12, "jam_sibuk_selesai": 12},
             hari_pemanasan=2, hari_ukur=28, ulangan=24)
    rata = jalankan([s]).ulangan.tunggu_normal
    beban = layanan / jarak
    teori = beban * layanan / (1 - beban)
    assert rata.mean() == pytest.approx(teori, rel=0.05)


@pytest.mark.parametrize("ambang, harapan", [(2, 0.44), (4, 0.81), (6, 1.17)])
def uji_cocok_dengan_hitungan_terpisah(ambang, harapan):
    """Nilai harapan dari program lain yang dibuat saat tahap desain (DESAIN.md bagian 8)."""
    s = buat({"hitung_stok": False, "kenaikan_peluang_pergi": 0, "buka_kasir_kedua.ambang": ambang},
             hari_pemanasan=0, hari_ukur=28, ulangan=10)
    assert jalankan([s]).ulangan.tunggu_sibuk.mean() == pytest.approx(harapan, rel=0.08)


def uji_jumlah_pelanggan_sesuai_laju():
    s = buat(hari_pemanasan=0, hari_ukur=100)
    harapan = 180 / 1.207 + 720 / 1.827
    galat = 4 * math.sqrt(harapan / 100)
    assert satu_ulangan(s, 0)["kpi"]["pelanggan_per_hari"] == pytest.approx(harapan, abs=galat)


# ---------- konservasi ----------
@pytest.mark.parametrize("nama", daftar())
@pytest.mark.parametrize("prioritas, bantuan, tetap", [
    ("kasir_dulu", "saat_sepi", 1), ("rak_dulu", "saat_rak_kosong", 2),
    ("rak_kritis_dulu", "saat_sepi", 3), ("kasir_dulu", "tidak_pernah", 1)])
def uji_konservasi(nama, prioritas, bantuan, tetap):
    s = buat({"prioritas_staf.aturan": prioritas, "bantuan_staf_tetap.aturan": bantuan,
              "staf_tetap": tetap, "pengali_kedatangan": 1.8}, dasar=nama)
    m = model_jalan(s)
    c = m.cacah
    assert m.stok_awal + m.diterima == m.terjual + sum(m.rak) + sum(m.gudang)
    assert m.pelanggan_masuk == m.pelanggan_keluar
    assert c["pelanggan"] == c["transaksi"] + c["pelanggan_pergi"] + c["pulang_kosong"]
    assert c["unit_diminta"] == (c["unit_terjual"] + c["hilang_antrean"]
                                 + c["hilang_rak"] + c["unit_tertunda"])
    assert min(m.rak) >= 0 and min(m.gudang) >= 0
    di_truk = sum(sum(x[1].isi.values()) for x in m._dijalan)
    menunggu = sum(sum(x.isi.values()) for x in m.kiriman_menunggu)
    digarap = sum(sum(x.tugas[1].isi.values()) for x in m.semua_staf
                  if x.tugas and x.tugas[0] == "terima")
    assert sum(m.dipesan) == di_truk + menunggu + digarap


@pytest.mark.parametrize("jumlah", [1, 3])
def uji_waktu_staf_habis_terbagi(jumlah):
    m = model_jalan(buat({"staf_serbaguna": jumlah}))
    for kelompok, orang in (("serbaguna", jumlah), ("tetap", 1)):
        total = sum(m.menit_staf[kelompok].values()) / 28
        assert 900 * orang - 1e-6 <= total <= 900 * orang + 15 * orang


# ---------- uji ekstrem ----------
def uji_tanpa_pelanggan():
    k = satu_ulangan(buat({"pengali_kedatangan": 0}), 0)["kpi"]
    assert k["pelanggan_per_hari"] == k["terjual_per_hari"] == 0
    assert math.isnan(k["tunggu_sibuk"]) and k["staf_menganggur"] == pytest.approx(900)


def uji_tanpa_kiriman_stok_habis():
    m = model_jalan(buat({"jumlah_pesan": 0, "titik_pesan": 0}))
    assert m.terjual == m.stok_awal == 12 * 40
    assert m.hasil()["kpi"]["kosong_nyata"] == pytest.approx(100)


def uji_staf_dan_stok_berlebih_tidak_ada_yang_hilang():
    k = satu_ulangan(buat({"staf_tetap": 4, "staf_serbaguna": 4, "kapasitas_rak": 500,
                           "titik_pesan": 2000, "jumlah_pesan": 2000}), 0)["kpi"]
    assert k["hilang_per_hari"] == 0 and k["tunggu_sibuk"] < 0.01


def uji_beban_berat_tetap_selesai():
    m = model_jalan(buat({"pengali_kedatangan": 5, "waktu_pindah": 0}, hari_ukur=3))
    assert m.cacah["pelanggan_pergi"] > 0


@pytest.mark.parametrize("aturan", [
    {"aturan": "tidak_pernah"},
    {"aturan": "jadwal_jam", "mulai": "17:00", "selesai": "20:00", "jumlah": 1}])
def uji_aturan_kasir_lain(aturan):
    s = kebijakan(buat(), "buka_kasir_kedua", aturan)
    k = satu_ulangan(s, 0)["kpi"]
    if aturan["aturan"] == "tidak_pernah":
        assert k["staf_kasir"] == 0
    else:
        assert 180 <= k["staf_kasir"] <= 190


# ---------- perilaku yang diharapkan ----------
def uji_ambang_rendah_mempercepat_kasir_dan_menyita_rak():
    a, b = (satu_ulangan(buat({"buka_kasir_kedua.ambang": x}), 0)["kpi"] for x in (2, 6))
    assert a["tunggu_sibuk"] < b["tunggu_sibuk"] and a["staf_kasir"] > b["staf_kasir"]


def uji_prioritas_rak_mengurangi_rak_kosong():
    ubahan = {"pengali_kedatangan": 1.8}
    a, b = (satu_ulangan(buat({**ubahan, "prioritas_staf.aturan": x}), 0)["kpi"]
            for x in ("kasir_dulu", "rak_dulu"))
    assert b["kosong_semu"] < a["kosong_semu"] and b["tunggu_sibuk"] > a["tunggu_sibuk"]


def uji_kejadian_hanya_mengubah_sesudah_harinya():
    dasar = satu_ulangan(buat(), 0)["per_hari"]
    absen = satu_ulangan(muat("S3_staf_absen"), 0)["per_hari"]
    assert dasar[:9] == absen[:9]
    assert absen[9]["hilang_rak"] > dasar[9]["hilang_rak"] + 100


def uji_telat_kirim_memundurkan_kiriman():
    """Persediaan tipis membuat keterlambatan terlihat."""
    tipis = {"titik_pesan": 180, "jumlah_pesan": 180}
    telat = [{"jenis": "telat_kirim", "hari": h, "mundur_hari": 2} for h in range(5, 10)]
    a = satu_ulangan(buat(tipis), 0)["kpi"]
    b = satu_ulangan(buat(tipis, telat), 0)["kpi"]
    assert b["kosong_nyata"] > a["kosong_nyata"] + 1


def uji_lonjakan_hanya_pada_jamnya():
    s = buat(kejadian=[{"jenis": "lonjakan_pelanggan", "mulai": "12:00", "selesai": "13:00", "faktor": 3}])
    a, b = satu_ulangan(buat(), 0)["per_jam"], satu_ulangan(s, 0)["per_jam"]
    rasio = [y["kedatangan"] / x["kedatangan"] for x, y in zip(a, b)]
    assert rasio[5] == pytest.approx(3, rel=0.15)
    assert np.delete(rasio, 5) == pytest.approx(1, rel=0.15)


def uji_staf_tetap_membantu_saat_sepi():
    tanpa, rak_kosong, sepi = (satu_ulangan(buat({"bantuan_staf_tetap.aturan": x}, dasar="S3_staf_absen"), 0)
                               for x in ("tidak_pernah", "saat_rak_kosong", "saat_sepi"))
    assert tanpa["kpi"]["tetap_rak"] == 0 < rak_kosong["kpi"]["tetap_rak"] < sepi["kpi"]["tetap_rak"]
    hilang = [x["per_hari"][9]["hilang_rak"] for x in (tanpa, rak_kosong, sepi)]
    assert hilang[2] < hilang[1] < hilang[0]


def uji_toko_tanpa_staf_serbaguna_tetap_bisa_berjalan():
    k = satu_ulangan(buat({"staf_serbaguna": 0}), 0)["kpi"]
    assert k["tetap_rak"] > 200 and k["terjual_per_hari"] > 1000


def uji_staf_tetap_kembali_saat_ada_pelanggan():
    """Pelanggan yang datang ke kasir kosong hanya menunggu staf berjalan kembali."""
    s = buat({"pengali_kedatangan": 0.1, "waktu_pindah": 2, "staf_serbaguna": 0, "layanan_normal": 0.2,
              "layanan_sibuk": 0.2, "ambang_isi_rak": 0.95})
    m = model_jalan(s)
    tunggu = np.array(m.tunggu_normal + m.tunggu_sibuk)
    assert (tunggu > 1.99).any() and np.percentile(tunggu, 90) <= 4.5


# ---------- keterulangan ----------
def uji_benih_sama_hasil_sama():
    s = buat()
    assert satu_ulangan(s, 3) == satu_ulangan(s, 3)
    assert satu_ulangan(s, 3) != satu_ulangan(s, 4)


def uji_pelanggan_sama_antar_kebijakan():
    h = jalankan([buat(nama="a"), buat({"prioritas_staf.aturan": "rak_dulu"}, nama="b")],
                 ulangan=2, pekerja=1).ulangan
    assert list(h[h.skenario == "a"].pelanggan_per_hari) == list(h[h.skenario == "b"].pelanggan_per_hari)


# ---------- rekaman untuk animasi ----------
@pytest.mark.parametrize("nama, hari", [("S0_normal", 1), ("S3_staf_absen", 10), ("S1_ramai", 28)])
def uji_rekaman_sama_dengan_statistik(nama, hari):
    """Memutar ulang rekaman harus menghasilkan angka harian yang sama dengan model."""
    s = buat({"pengali_kedatangan": 1.8}, dasar=nama)
    r = rekam_sehari(s, hari)
    p = r["peristiwa"]
    harian = satu_ulangan(s, 0)["per_hari"][hari - 1]
    assert [x[0] for x in p] == sorted(x[0] for x in p)
    assert sum(x[1] == "ambil" for x in p) == harian["diminta"]
    assert sum(x[1] == "ambil" and x[4] == "hilang" for x in p) == harian["hilang_rak"]
    assert sum(x[3] for x in p if x[1] == "pergi") == harian["hilang_antrean"]
    pelanggan = {x[2] for x in p if x[1] == "datang"}
    selesai = [x[2] for x in p if x[1] in ("bayar", "pergi", "kosong")]
    assert len(selesai) == len(set(selesai)) and set(selesai) == pelanggan
    antre = []
    for x in p:
        if x[1] == "antre":
            antre.append(x[2])
        elif x[1] == "layan":
            assert antre.pop(0) == x[2]
    assert not antre


def uji_merekam_tidak_mengubah_hasil():
    s = buat()
    m = ModelMinimarket(s, 0, rekam_hari=5)
    m.jalankan()
    assert m.hasil() == satu_ulangan(s, 0)


# ---------- logika agen ----------
@pytest.mark.parametrize("nomor", range(54))
def uji_aturan_bawaan_sama_dengan_model_sebelum_aturan(nomor):
    """acuan.json dihitung dengan kode lama, saat keputusan staf masih ditulis langsung di kode."""
    acuan = json.loads(buat_acuan.BERKAS.read_text(encoding="utf-8"))[nomor]
    assert buat_acuan.hitung(acuan["kebijakan"]) == acuan["hasil"]


def aturan(maka, *jika):
    return {"jika": [dict(zip(("ukuran", "banding", "nilai"), s)) for s in jika], "maka": maka}


def dengan_logika(logika, perubahan=None, **eksperimen):
    s = buat(perubahan, **eksperimen)
    return susun({**s.mentah, "logika": logika})


def uji_aturan_tulisan_sendiri_dipakai():
    """Tanpa aturan ke kasir, staf serbaguna tidak pernah di kasir. Hasilnya sama dengan kebijakan tidak_pernah."""
    tulis = dengan_logika({"staf_serbaguna": [aturan("kerjakan")]})
    r = satu_ulangan(tulis, 0)
    assert r["kpi"]["staf_kasir"] == 0
    assert r["kpi"]["tunggu_sibuk"] > satu_ulangan(buat(), 0)["kpi"]["tunggu_sibuk"]


def uji_aturan_jam_ditinjau_tepat_waktu():
    s = dengan_logika({"staf_serbaguna": [aturan("layani", ("antrean", ">=", 1), ("jam", ">=", 12)),
                                          aturan("siaga", ("jam", ">=", 12)), aturan("ke_kasir", ("jam", ">=", 12)),
                                          aturan("ke_rak"), aturan("kerjakan")]})
    p = [x for x in rekam_sehari(s, 2)["peristiwa"] if x[1] == "putusan" and x[2] == 0]
    assert min(x[0] for x in p if x[4] == "ke_kasir" and x[0] > 430) == 12 * 60


def uji_urutan_aturan_berpengaruh():
    """Yang berlaku adalah kasus pertama yang cocok, walaupun kasus di bawahnya juga cocok."""
    tetap, pergi = ({"jika": [{"ukuran": "antrean", "banding": ">=", "nilai": 1}], "peluang": x} for x in (0, 100))

    def pelanggan_pergi(*kasus):
        return satu_ulangan(dengan_logika({"pelanggan_antrean": list(kasus)}), 0)["kpi"]["pergi_per_hari"]

    assert pelanggan_pergi(tetap, pergi) == 0 < pelanggan_pergi(pergi, tetap)


@pytest.mark.parametrize("logika, pesan", [
    ({"staf_tetap": [aturan("ke_rak")]}, "layani"),
    ({"pelanggan_rak": [{"ganti": 50, "pindah": 50, "tunda": 50, "batal": 0}]}, "100%"),
    ({"urutan_tugas": ["kiriman"]}, "rak_kosong"),
    ({"staf_serbaguna": [aturan("terbang")]}, "pilihannya"),
    ({"kucing": []}, "tidak dikenal"),
])
def uji_logika_yang_salah_ditolak(logika, pesan):
    with pytest.raises(KesalahanSkenario, match=pesan):
        dengan_logika(logika)


def uji_aturan_bertentangan_tidak_membuat_macet():
    s = dengan_logika({"staf_serbaguna": [aturan("ke_kasir"), aturan("ke_rak")]}, {"waktu_pindah": 0})
    with pytest.raises(KesalahanSkenario, match="bertentangan"):
        satu_ulangan(s, 0)


def uji_logika_diwarisi_dan_bisa_dikembalikan():
    isi = {"versi_skema": 1, "domain": "minimarket", "dasar": "S0_normal", "logika": {"urutan_tugas": ["kiriman", "rak_kosong", "rak_menipis"]}}
    mentah = rangkai(isi)
    assert susun(mentah).logika.urutan_tugas[0] == "kiriman"
    assert susun({**mentah, "logika": {**mentah["logika"], "urutan_tugas": None}}).logika.urutan_tugas is None
