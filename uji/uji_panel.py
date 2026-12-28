from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from inti.skenario import FOLDER, daftar, muat
from tampilan import animasi

BERKAS = str(Path(__file__).resolve().parent.parent / "tampilan" / "app.py")


def uji_panel_terbuka_dan_mengenali_perubahan():
    at = AppTest.from_file(BERKAS, default_timeout=60).run()
    assert not at.exception and not at.error
    at.slider(key="S0_normal:staf_serbaguna").set_value(2).run()
    assert not at.exception
    assert any("Normal, diubah" in c.value for c in at.caption)


def uji_panel_menjelaskan_input_yang_bertentangan():
    at = AppTest.from_file(BERKAS, default_timeout=60).run()
    at.number_input(key="S0_normal:respons_ganti").set_value(90.0).run()
    assert not at.exception and "100%" in at.error[0].value


@pytest.mark.parametrize("nama", daftar())
def uji_panel_tiap_skenario_dasar_bisa_dibuka(nama):
    at = AppTest.from_file(BERKAS, default_timeout=60)
    at.session_state["dasar"] = nama
    at.run()
    assert not at.exception and not at.error
    assert any(muat(nama).nama in c.value for c in at.caption)


def uji_panel_tambah_kejadian_lalu_simpan():
    jalur = FOLDER / "uji_sementara_panel.yaml"
    jalur.unlink(missing_ok=True)
    try:
        at = AppTest.from_file(BERKAS, default_timeout=60).run()
        at.selectbox(key="S0_normal:kejadian:jenis").set_value("staf_absen").run()
        at.button(key="S0_normal:kejadian:tambah").click().run()
        at.text_input[0 if at.text_input[0].label == "Nama skenario" else -1].set_value("Uji sementara panel").run()
        next(b for b in at.button if b.label == "Simpan").click().run()
        assert not at.exception and jalur.exists()
        s = muat("uji_sementara_panel")
        assert [k.jenis for k in s.kejadian] == ["staf_absen"] and s.kejadian[0].hari == 10
        assert s.parameter == muat("S0_normal").parameter
    finally:
        jalur.unlink(missing_ok=True)


def uji_nama_skenario_tidak_bisa_menyisipkan_kode():
    isi = animasi.halaman([("</script><script>alert(1)</script>", {})], "light")
    assert isi.count("</script>") == 2
    assert not any(x in isi for x in ("__DATA__", "__WARNA__", "__TOKO3D__"))


def uji_animasi_dua_aturan():
    at = AppTest.from_file(BERKAS, default_timeout=60).run()
    kotak = next(x for x in at.selectbox if x.label == "Putar bersama skenario lain")
    kotak.set_value("aturan:rak_kritis_dulu").run()
    assert not at.exception and not at.warning


def tombol(at, label):
    return next(b for b in at.button if b.label == label)


def uji_ubah_aturan_di_panel_lalu_kembalikan():
    at = AppTest.from_file(BERKAS, default_timeout=60).run()
    tombol(at, "Ubah aturan").click().run()
    assert not at.exception and at.selectbox(key="S0_normal:prioritas_staf").disabled
    simpanan = at.session_state["S0_normal:logika"]
    assert list(simpanan) == ["staf_serbaguna"]
    nomor = simpanan["staf_serbaguna"][1]["jika"][0]["_id"]
    at.number_input(key=f"logika:{nomor}:n:antrean").set_value(2).run()
    assert not at.exception and not at.error
    assert at.session_state["S0_normal:logika"]["staf_serbaguna"][1]["jika"][0]["nilai"] == 2
    tombol(at, "Tambah aturan").click().run()
    assert not at.exception and len(at.session_state["S0_normal:logika"]["staf_serbaguna"]) == 5
    tombol(at, "Kembalikan ke bawaan").click().run()
    assert not at.exception and not at.session_state["S0_normal:logika"]
    assert not at.selectbox(key="S0_normal:prioritas_staf").disabled


@pytest.mark.parametrize("agen", ["Pelanggan", "Staf tetap", "Kepala toko"])
def uji_tiap_agen_bisa_diubah(agen):
    at = AppTest.from_file(BERKAS, default_timeout=60)
    at.session_state["logika:agen"] = agen
    at.run()
    while any(b.label == "Ubah aturan" for b in at.button):
        tombol(at, "Ubah aturan").click().run()
        assert not at.exception and not at.error


def uji_aturan_tidak_sah_masih_bisa_diperbaiki():
    at = AppTest.from_file(BERKAS, default_timeout=60)
    at.session_state["logika:agen"] = "Staf tetap"
    at.run()
    tombol(at, "Ubah aturan").click().run()
    nomor = at.session_state["S0_normal:logika"]["staf_tetap"][0]["_id"]
    at.toggle(key=f"logika:{nomor}:a").set_value(False).run()
    assert not at.exception and "layani" in at.error[0].value
    at.toggle(key=f"logika:{nomor}:a").set_value(True).run()
    assert not at.exception and not at.error


def uji_aturan_yang_diubah_ikut_tersimpan():
    jalur = FOLDER / "uji_sementara_logika.yaml"
    jalur.unlink(missing_ok=True)
    try:
        at = AppTest.from_file(BERKAS, default_timeout=60).run()
        tombol(at, "Ubah aturan").click().run()
        nomor = at.session_state["S0_normal:logika"]["staf_serbaguna"][1]["jika"][0]["_id"]
        at.number_input(key=f"logika:{nomor}:n:antrean").set_value(2).run()
        next(x for x in at.text_input if x.label == "Nama skenario").set_value("Uji sementara logika").run()
        tombol(at, "Simpan").click().run()
        assert not at.exception
        assert muat("uji_sementara_logika").logika.staf_serbaguna[1].jika[0].nilai == 2
        lagi = AppTest.from_file(BERKAS, default_timeout=60)
        lagi.session_state["dasar"] = "uji_sementara_logika"
        lagi.run()
        assert not lagi.exception and lagi.selectbox(key="uji_sementara_logika:prioritas_staf").disabled
    finally:
        jalur.unlink(missing_ok=True)
