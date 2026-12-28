import pytest

from inti.eksperimen import bentangkan
from inti.skenario import KesalahanSkenario, baca_mentah, daftar, muat, rangkai, susun, ubah


def buat(**isi):
    return susun(rangkai({"versi_skema": 1, "domain": "minimarket", "nama": "uji",
                          "dasar": "S0_normal", **isi}))


@pytest.mark.parametrize("nama", daftar())
def uji_semua_file_valid(nama):
    assert muat(nama).peringatan == []


@pytest.mark.parametrize("isi, potongan", [
    ({"parameter": {"staf_tetap": -1}}, "parameter.staf_tetap: minimal 1"),
    ({"parameter": {"kapasitas_rk": 50}}, "parameter.kapasitas_rk: nama ini tidak dikenal"),
    ({"parameter": {"respons_ganti": 90}}, "harus 100%"),
    ({"parameter": {"jam_buka": "23:00"}}, "jam_buka harus sebelum"),
    ({"parameter": {"jam_kirim": 1020}}, "tanda kutip"),
    ({"parameter": {"kapasitas_rak": {"nilai": 50, "sumber": "tebakan"}}}, "sumber harus"),
    ({"parameter": {"waktu_isi_rak": float("nan")}}, "terhingga"),
    ({"kebijakan": {"prioritas_staf": {"aturan": "bebas"}}}, "pilihannya"),
    ({"kebijakan": {"buka_kasir_kedua": {"aturan": "acak"}}}, "pilihannya"),
    ({"kebijakan": {"diskon": {"aturan": "x"}}}, "nama ini tidak dikenal"),
    ({"kejadian": [{"jenis": "gempa"}]}, "pilihannya"),
    ({"kejadian": [{"jenis": "telat_kirim", "hari": 1}]}, "mundur_hari: wajib diisi"),
    ({"eksperimen": {"ulangan": 0}}, "minimal 1"),
    ({"parametr": {}}, "Bagian tidak dikenal"),
    ({"parameter": [1]}, "pasangan nama"),
    ({"dasar": "tidak_ada"}, "tidak ditemukan"),
])
def uji_input_salah_ditolak_dengan_pesan_jelas(isi, potongan):
    with pytest.raises(KesalahanSkenario) as e:
        buat(**isi)
    assert potongan in str(e.value)


def uji_hanya_perbedaan_yang_berubah():
    a, b = muat("S0_normal"), muat("S1_ramai")
    beda = {k for k, v in a.parameter if v != getattr(b.parameter, k)}
    assert beda == {"pengali_kedatangan"} and a.kebijakan == b.kebijakan


def uji_ganti_aturan_membuang_pengaturan_lama():
    s = buat(kebijakan={"buka_kasir_kedua": {"aturan": "tidak_pernah"}})
    assert s.kebijakan.buka_kasir_kedua.model_dump() == {"aturan": "tidak_pernah"}


def uji_rujukan_melingkar(tmp_path):
    (tmp_path / "a.yaml").write_text("dasar: b")
    (tmp_path / "b.yaml").write_text("dasar: a")
    with pytest.raises(KesalahanSkenario, match="dirinya sendiri"):
        baca_mentah("a", tmp_path)


def uji_parameter_data_yang_dibuka_diberi_tanda():
    mentah = baca_mentah("S0_normal")
    mentah["terkalibrasi"] = True
    mentah["parameter"]["layanan_normal"]["sumber"] = "data"
    assert susun(mentah).terkalibrasi
    diubah = susun(ubah(mentah, {"layanan_normal": 2}))
    assert not diubah.terkalibrasi and "layanan_normal" in diubah.peringatan[0]


def uji_kejadian_di_luar_masa_ukur_diperingatkan():
    assert "hari 40" in buat(kejadian=[{"jenis": "staf_absen", "hari": 40}]).peringatan[0]


def uji_uji_rentang_membuat_semua_kombinasi():
    s = buat(eksperimen={"uji_rentang": {"buka_kasir_kedua.ambang": [2, 4], "pengali_kedatangan": [1, 1.4, 1.8]}})
    hasil = bentangkan(s)
    assert len({x.nama for x in hasil}) == 6
    assert hasil[-1].kebijakan.buka_kasir_kedua.ambang == 4
