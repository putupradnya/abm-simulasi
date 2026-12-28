"""Panel simulasi. Jalankan dengan: uv run streamlit run tampilan/app.py"""

import re
import sys
from contextlib import contextmanager
from pathlib import Path

import streamlit as st
import yaml

AKAR = Path(__file__).resolve().parent.parent
if str(AKAR) not in sys.path:
    sys.path.insert(0, str(AKAR))

from domain import ambil_domain  # noqa: E402
from inti.eksperimen import bentangkan, jalankan, simpan  # noqa: E402
from inti.skenario import (FOLDER, KesalahanSkenario, baca_mentah, daftar, rangkai,  # noqa: E402
                           susun, ubah)
from inti.statistik import bandingkan, ringkas  # noqa: E402
from domain.minimarket.rekaman import rekam_sehari  # noqa: E402
from tampilan import animasi, grafik, logika  # noqa: E402

ATURAN = {
    "tidak_pernah": "Tidak pernah", "panjang_antrean": "Saat antrean panjang", "jadwal_jam": "Pada jam tertentu",
    "titik_pesan": "Saat stok menyentuh titik pesan", "rutin_harian": "Setiap malam sampai titik pesan",
    "saat_sepi": "Setiap kali kasir sepi", "saat_rak_kosong": "Hanya jika ada rak kosong",
    "kasir_dulu": "Kasir dulu", "rak_dulu": "Rak dulu", "rak_kritis_dulu": "Rak yang sudah kosong dulu",
}
KEJADIAN = {"lonjakan_pelanggan": "Lonjakan pelanggan", "telat_kirim": "Telat kirim", "staf_absen": "Staf absen"}
DI_LOGIKA = "Sekarang diatur di tab Logika agen"
UTAMA = ["pengali_kedatangan", "staf_tetap", "staf_serbaguna", "kapasitas_rak"]
JAM = [f"{m // 60:02d}:{m % 60:02d}" for m in range(0, 1441, 30)]


def teks_jam(x: float) -> str:
    menit = round(x * 60)
    return f"{menit // 60:02d}:{menit % 60:02d}"


def pilih_jam(wadah, label, nilai, **lain):
    kini = teks_jam(nilai)
    pilihan = sorted({*JAM, kini})
    return wadah.selectbox(label, pilihan, index=pilihan.index(kini), **lain)


def isian_parameter(wadah, dasar, s, nama, mati=False):
    """Tampilkan satu isian. Mengembalikan nilai baru, atau None jika tidak berubah."""
    f = type(s.parameter).model_fields[nama]
    info = f.json_schema_extra
    kini = getattr(s.parameter, nama)
    label = f"{f.title} ({info['satuan']})" if info["satuan"] else f.title
    opsi = {"key": f"{dasar}:{nama}", "disabled": mati,
            "help": DI_LOGIKA if mati else f"Sumber nilai awal: {s.sumber[nama]}"}
    if isinstance(kini, bool):
        baru = wadah.toggle(label, kini, **opsi)
    elif info["satuan"] == "jam":
        baru = pilih_jam(wadah, label, kini, **opsi)
        return baru if baru != teks_jam(kini) else None
    else:
        batas = {k: getattr(m, k) for m in f.metadata for k in ("ge", "le") if hasattr(m, k)}
        tipe = int if f.annotation is int else float
        if nama in UTAMA:
            baru = wadah.slider(label, tipe(batas["ge"]), tipe(batas["le"]), tipe(kini),
                                step=1 if tipe is int else 0.1, **opsi)
        else:
            langkah = 1 if tipe is int else 0.1 if batas["le"] > 1 else 0.01
            angka = {} if tipe is int else {"format": "%g"}
            baru = wadah.number_input(label, tipe(batas["ge"]), tipe(batas["le"]), tipe(kini),
                                      step=langkah, **angka, **opsi)
    return baru if baru != kini else None


def isian_kebijakan(wadah, dasar, s, mati) -> dict:
    k, hasil = s.kebijakan, {}

    def pilih(label, kunci, pilihan):
        kini = getattr(k, kunci).aturan
        return wadah.selectbox(label, pilihan, index=pilihan.index(kini), format_func=ATURAN.get,
                               key=f"{dasar}:{kunci}", disabled=kunci in mati,
                               help=DI_LOGIKA if kunci in mati else None)

    aturan = pilih("Buka kasir kedua", "buka_kasir_kedua", ["tidak_pernah", "panjang_antrean", "jadwal_jam"])
    isi = {"aturan": aturan}
    kini = k.buka_kasir_kedua
    tutup = "buka_kasir_kedua" in mati
    if aturan == "panjang_antrean":
        isi["ambang"] = wadah.slider("Dibuka saat antrean mencapai (orang)", 1, 30,
                                     getattr(kini, "ambang", 4), key=f"{dasar}:ambang", disabled=tutup)
    elif aturan == "jadwal_jam":
        a, b = wadah.columns(2)
        isi["mulai"] = pilih_jam(a, "Mulai", getattr(kini, "mulai", 17), key=f"{dasar}:k1a", disabled=tutup)
        isi["selesai"] = pilih_jam(b, "Selesai", getattr(kini, "selesai", 20), key=f"{dasar}:k1b", disabled=tutup)
        isi["jumlah"] = wadah.number_input("Staf yang dijadwalkan", 1, 4, getattr(kini, "jumlah", 1),
                                           key=f"{dasar}:k1c", disabled=tutup)
    if type(kini).model_validate(isi) != kini if aturan == kini.aturan else True:
        hasil["buka_kasir_kedua"] = isi
    for label, kunci, pilihan in (
            ("Prioritas staf serbaguna", "prioritas_staf", ["kasir_dulu", "rak_kritis_dulu", "rak_dulu"]),
            ("Staf tetap membantu rak", "bantuan_staf_tetap", ["tidak_pernah", "saat_rak_kosong", "saat_sepi"]),
            ("Pesan ulang barang", "pesan_ulang", ["titik_pesan", "rutin_harian"])):
        baru = pilih(label, kunci, pilihan)
        if baru != getattr(k, kunci).aturan:
            hasil[kunci] = {"aturan": baru}
    return hasil


def kalimat_kejadian(k: dict) -> str:
    if k["jenis"] == "lonjakan_pelanggan":
        hari = f"hari {k['hari']}" if k.get("hari") else "setiap hari"
        jam = [x if isinstance(x, str) else teks_jam(x) for x in (k["mulai"], k["selesai"])]
        return f"Pelanggan x{k['faktor']:g}, {hari}, {jam[0]}-{jam[1]}"
    if k["jenis"] == "telat_kirim":
        return f"Kiriman hari {k['hari']} mundur {k['mundur_hari']} hari"
    return f"{k.get('jumlah', 1)} staf absen, mulai hari {k['hari']}, {k.get('lama_hari', 1)} hari"


def isian_kejadian(wadah, dasar, s) -> list:
    kunci = f"{dasar}:kejadian"
    isi = st.session_state.setdefault(kunci, [k.model_dump() for k in s.kejadian])
    for i, k in enumerate(isi):
        a, b = wadah.columns([5, 2], vertical_alignment="center")
        a.write(kalimat_kejadian(k))
        if b.button("Hapus", key=f"{kunci}:hapus:{i}"):
            isi.pop(i)
            st.rerun()
    if not isi:
        wadah.caption("Belum ada kejadian.")
    jenis = wadah.selectbox("Jenis kejadian", list(KEJADIAN), format_func=KEJADIAN.get, key=f"{kunci}:jenis")
    akhir = s.eksperimen.hari_ukur
    baru = {"jenis": jenis}
    tiap = jenis == "lonjakan_pelanggan" and wadah.checkbox("Setiap hari", key=f"{kunci}:tiap")
    if not tiap:
        baru["hari"] = wadah.number_input(f"Hari ke- (1 sampai {akhir})", 1, akhir, min(10, akhir), key=f"{kunci}:hari")
    if jenis == "lonjakan_pelanggan":
        a, b = wadah.columns(2)
        baru["mulai"] = pilih_jam(a, "Mulai", 12, key=f"{kunci}:mulai")
        baru["selesai"] = pilih_jam(b, "Selesai", 13, key=f"{kunci}:selesai")
        baru["faktor"] = wadah.number_input("Pengali pelanggan", 0.0, 10.0, 2.0, 0.1, key=f"{kunci}:faktor")
    elif jenis == "telat_kirim":
        baru["mundur_hari"] = wadah.number_input("Mundur (hari)", 1, 14, 1, key=f"{kunci}:mundur")
    else:
        baru["jumlah"] = wadah.number_input("Jumlah staf", 1, 4, 1, key=f"{kunci}:jumlah")
        baru["lama_hari"] = wadah.number_input("Lama (hari)", 1, 30, 1, key=f"{kunci}:lama")
    if wadah.button("Tambah kejadian", key=f"{kunci}:tambah"):
        isi.append(baru)
        st.rerun()
    return isi


def samping() -> tuple[dict, dict | None]:
    """Kembalikan skenario dasar dan rancangan pengguna (None jika tidak ada perubahan)."""
    b = st.sidebar
    b.header("Rancang skenario")
    pilihan = daftar()
    nama_file = {n: baca_mentah(n).get("nama", n) for n in pilihan}
    dasar = b.selectbox("Mulai dari", pilihan, format_func=nama_file.get, key="dasar")
    mentah = baca_mentah(dasar)
    s = susun(mentah)

    parameter, mati = {}, logika.digantikan(dasar, mentah)

    def isi(wadah, nama):
        baru = isian_parameter(wadah, dasar, s, nama, nama in mati)
        if baru is not None:
            parameter[nama] = baru

    for nama in UTAMA:
        isi(b, nama)
    b.subheader("Kebijakan")
    kebijakan = isian_kebijakan(b, dasar, s, mati)
    with b.expander("Kejadian"):
        kejadian = isian_kejadian(st, dasar, s)
    kelompok = {}
    for nama, f in type(s.parameter).model_fields.items():
        if nama not in UTAMA:
            kelompok.setdefault(f.json_schema_extra["kelompok"], []).append(nama)
    for judul, isinya in kelompok.items():
        with b.expander(f"Parameter {judul.lower()}"):
            for nama in isinya:
                isi(st, nama)

    anak = {"versi_skema": 1, "domain": s.domain, "nama": f"{s.nama}, diubah", "dasar": dasar}
    if parameter:
        anak["parameter"] = parameter
    if kebijakan:
        anak["kebijakan"] = kebijakan
    if aturan := logika.perubahan(dasar, mentah):
        anak["logika"] = aturan
    if kejadian != [k.model_dump() for k in s.kejadian]:
        anak["kejadian"] = [{k: v for k, v in x.items() if v is not None} for x in kejadian]
    berubah = len(anak) > 4
    return mentah, anak if berubah else None


def simpan_rancangan(anak):
    with st.popover("Simpan rancangan"):
        nama = st.text_input("Nama skenario", placeholder="Contoh: Akhir pekan, 2 staf")
        if st.button("Simpan", type="primary", disabled=not nama.strip()):
            berkas = re.sub(r"[^a-z0-9]+", "_", nama.lower()).strip("_")
            jalur = FOLDER / f"{berkas}.yaml"
            terpakai = {baca_mentah(n).get("nama") for n in daftar()}
            if not berkas:
                st.error("Nama harus memuat huruf atau angka.")
            elif jalur.exists() or nama.strip() in terpakai:
                st.error("Nama ini sudah dipakai. Pilih nama lain.")
            else:
                jalur.write_text(yaml.safe_dump({**anak, "nama": nama.strip()}, allow_unicode=True,
                                                sort_keys=False), encoding="utf-8")
                st.success(f"Tersimpan sebagai skenario/{jalur.name}")


def jalankan_dengan_bilah(skenario, ulangan):
    bilah = st.progress(0.0, "Menyiapkan simulasi")
    try:
        return jalankan(skenario, ulangan,
                        lapor=lambda n, t: bilah.progress(n / t, f"{n} dari {t} simulasi selesai"))
    finally:
        bilah.empty()


def angka(x, digit=2) -> str:
    """Format angka Indonesia, dengan titik ribuan dan koma desimal."""
    return "-" if x != x else f"{x:,.{digit}f}".translate(str.maketrans(",.", ".,"))


def tabel_kpi(r, kpi, nama):
    t = r.assign(teks=[f"{angka(a, 1 if a >= 100 else 2)} ± {angka(b, 1 if a >= 100 else 2)}"
                       for a, b in zip(r.rata, r.selang)])
    t = t.pivot(index="kpi", columns="skenario", values="teks").loc[list(kpi), nama]
    t.index = [f"{kpi[k][0]} ({kpi[k][1]})" for k in t.index]
    t.index.name = "Ukuran"
    return t


def kesimpulan(hasil, kpi, nama):
    """Satu kalimat per skenario tentang beda terhadap acuan."""
    for x in bandingkan(hasil.ulangan, nama[0], ["hilang_persen"]).itertuples():
        if x.jelas:
            arah = "lebih banyak" if x.selisih > 0 else "lebih sedikit"
            st.markdown(f"- **{x.skenario}**: penjualan hilang {angka(abs(x.selisih))} poin persen {arah} "
                        f"daripada {nama[0]} (± {angka(x.selang)}).")
        else:
            st.markdown(f"- **{x.skenario}**: penjualan hilang belum jelas berbeda dari {nama[0]}.")


def tampilkan_banding(hasil, w):
    kpi = ambil_domain(hasil.skenario[0].domain).kpi
    nama = [s.nama for s in hasil.skenario]
    r = ringkas(hasil.ulangan, list(kpi))
    if len(nama) > 1:
        kesimpulan(hasil, kpi, nama)
    st.subheader("Penjualan hilang menurut sebabnya")
    st.plotly_chart(grafik.sebab_hilang(r, nama, w), key="g1", config={"displayModeBar": False})
    st.subheader("Waktu tunggu per jam")
    jam = hasil.per_jam.groupby(["skenario", "jam"], as_index=False).mean(numeric_only=True)
    st.plotly_chart(grafik.garis(jam, "jam", "tunggu", nama, w, "jam mulai antre", "menit", "menit"),
                    key="g2", config={"displayModeBar": False})
    st.subheader("Unit hilang per hari")
    hari = hasil.per_hari.assign(hilang=lambda d: d.hilang_antrean + d.hilang_rak)
    hari = hari.groupby(["skenario", "hari"], as_index=False).mean(numeric_only=True)
    st.plotly_chart(grafik.garis(hari, "hari", "hilang", nama, w, "hari pengukuran", "unit", "unit"),
                    key="g3", config={"displayModeBar": False})
    st.subheader("Semua ukuran")
    st.caption("Rata-rata dan selang kepercayaan 95%.")
    st.dataframe(tabel_kpi(r, kpi, nama), height="content")


@st.cache_data(show_spinner="Merekam satu hari simulasi", max_entries=12)
def rekaman(mentah, hari, ulangan):
    return rekam_sehari(susun(mentah), hari, ulangan)


def tab_animasi(mentah, anak, mode) -> tuple[int, int]:
    """Mengembalikan hari dan ulangan yang diputar, dipakai juga oleh tab Logika agen."""
    mentahan = rangkai(anak) if anak else mentah
    s = susun(mentahan)
    lain = {n: baca_mentah(n).get("nama", n) for n in daftar()}
    if not anak:
        del lain[st.session_state.dasar]
    cepat = {f"aturan:{a}": f"Skenario ini, dengan aturan {ATURAN[a].lower()}"
             for a in ("kasir_dulu", "rak_kritis_dulu", "rak_dulu") if a != s.kebijakan.prioritas_staf.aturan and s.logika.staf_serbaguna is None}
    if s.logika.model_dump(exclude_none=True):
        cepat = {"bawaan": "Skenario ini, dengan logika agen bawaan", **cepat}
    layar = st.container()  # animasi di atas, pengaturannya di bawah
    a, b, c = st.columns([3, 1, 1])
    pilihan = a.selectbox("Putar bersama skenario lain", [None, *cepat, *lain],
                          format_func=lambda n: "Tidak, satu saja" if n is None else {**cepat, **lain}[n])
    kejadian = [k.hari for k in s.kejadian if k.hari]
    hari = b.number_input("Hari ke-", 1, s.eksperimen.hari_ukur, min(kejadian, default=1),
                          key=f"hari_animasi:{st.session_state.dasar}:{min(kejadian, default=1)}")
    ulangan = c.number_input("Ulangan ke-", 1, 200, 1, help="Tiap ulangan punya pelanggan acak yang berbeda.")
    putar = [(s.nama, mentahan)]
    if pilihan == "bawaan":
        putar = [(f"{s.nama}: logika yang diubah", mentahan), (f"{s.nama}: logika bawaan", {**mentahan, "logika": {}})]
    elif pilihan in cepat:
        baru = ubah(mentahan, {"prioritas_staf.aturan": pilihan.partition(":")[2]})
        putar = [(f"{s.nama}: {ATURAN[s.kebijakan.prioritas_staf.aturan].lower()}", mentahan),
                 (f"{s.nama}: {ATURAN[pilihan.partition(':')[2]].lower()}", baru)]
    elif pilihan:
        putar.append((lain[pilihan], baca_mentah(pilihan)))
    isi = []
    for nama, m in putar:
        if hari > susun(m).eksperimen.hari_ukur:
            st.warning(f"{nama} tidak punya hari ke-{hari}.")
        else:
            isi.append((nama, rekaman(m, hari, ulangan - 1)))
    if isi:
        layar.iframe(animasi.halaman(isi, mode), alt="Animasi simulasi toko")
        st.caption("Animasi memutar satu hari dari satu ulangan, jadi angkanya bisa berbeda dari rata-rata. "
                   "Untuk menarik kesimpulan, pakai tab Bandingkan skenario. "
                   "Jenis barang, rupa orang, dan tata letak toko hanya ilustrasi.")
    return hari, ulangan


def tab_banding(mentah, anak, w):
    lain = {n: baca_mentah(n).get("nama", n) for n in daftar()}
    del lain[st.session_state.dasar]
    maks = grafik.MAKS_SKENARIO - 1 - bool(anak)
    pilihan = st.multiselect("Bandingkan dengan", list(lain), format_func=lain.get,
                             max_selections=maks, placeholder="Pilih skenario lain")
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    ulangan = a.slider("Ulangan per skenario", 5, 200, 20, 5, help="Makin banyak, makin sempit rentang hasilnya.")
    mentahan = [mentah, *([rangkai(anak)] if anak else []), *(baca_mentah(n) for n in pilihan)]
    skenario = [susun(m) for m in mentahan]
    st.caption("Yang dijalankan: " + "; ".join(s.nama for s in skenario) + f". Acuan: {skenario[0].nama}.")
    for s in skenario:
        for p in s.peringatan:
            st.warning(f"{s.nama}: {p}")
    if b.button("Jalankan", type="primary", width="stretch", key="jalan1"):
        st.session_state.banding = (mentahan, ulangan, jalankan_dengan_bilah(skenario, ulangan))
    if "banding" not in st.session_state:
        st.info("Ubah skenario di samping kiri, lalu tekan Jalankan.")
        return
    dipakai, u, hasil = st.session_state.banding
    if dipakai != mentahan or u != ulangan:
        st.warning("Pengaturan sudah berubah. Hasil di bawah masih dari pengaturan sebelumnya.")
    tampilkan_banding(hasil, w)
    if st.button("Simpan hasil ke folder"):
        st.success(f"Tersimpan di {simpan(hasil, AKAR / 'hasil').relative_to(AKAR)}")


def tab_rentang(mentah, anak, w):
    s = susun(rangkai(anak) if anak else mentah)
    kpi = ambil_domain(s.domain).kpi
    mati = logika.digantikan(st.session_state.dasar, mentah)
    medan = {n: f for n, f in type(s.parameter).model_fields.items() if f.annotation in (int, float) and n not in mati
             and f.json_schema_extra["satuan"] not in ("jam", "%")}
    label = {n: f"{f.title} ({f.json_schema_extra['satuan']})" for n, f in medan.items()}
    if s.kebijakan.buka_kasir_kedua.aturan == "panjang_antrean" and "buka_kasir_kedua" not in mati:
        label = {"buka_kasir_kedua.ambang": "Ambang buka kasir kedua (orang)", **label}
    a, b = st.columns(2)
    nama = a.selectbox("Yang diubah", list(label), format_func=label.get)
    teks = b.text_input("Nilai, pisahkan dengan titik koma", "1; 1,4; 1,8" if nama == "pengali_kedatangan" else "2; 3; 4; 6",
                        key=f"rentang:{nama}")
    c, d = st.columns(2)
    banding = c.toggle("Bandingkan tiga prioritas staf", value=False, disabled="prioritas_staf" in mati,
                       help=DI_LOGIKA if "prioritas_staf" in mati else None) and "prioritas_staf" not in mati
    ukuran = d.selectbox("Ukuran", list(kpi), format_func=lambda k: f"{kpi[k][0]} ({kpi[k][1]})")
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    ulangan = a.slider("Ulangan per titik", 5, 100, 10, 5)
    if b.button("Jalankan", type="primary", width="stretch", key="jalan2"):
        try:
            nilai = sorted({float(x.replace(",", ".")) for x in teks.split(";") if x.strip()})
        except ValueError:
            st.error("Nilai harus berupa angka, misalnya 1; 1,4; 1,8.")
            return
        if not 2 <= len(nilai) <= 12:
            st.error("Isi 2 sampai 12 nilai yang berbeda.")
            return
        nilai = [int(x) if x.is_integer() else x for x in nilai]
        aturan = ["kasir_dulu", "rak_kritis_dulu", "rak_dulu"] if banding else [s.kebijakan.prioritas_staf.aturan]
        daftar_s = bentangkan(s, {"prioritas_staf.aturan": aturan, nama: nilai})
        hasil = jalankan_dengan_bilah(daftar_s, ulangan)
        r = ringkas(hasil.ulangan, list(kpi))
        titik = {x.nama: (ATURAN[r_], n) for x, (r_, n) in zip(
            daftar_s, [(r_, n) for r_ in aturan for n in nilai])}
        r["nilai"] = r.skenario.map(lambda n: titik[n][1])
        r["skenario"] = r.skenario.map(lambda n: titik[n][0])
        st.session_state.rentang = (label[nama], s.nama, r, s.mentah)
    if "rentang" in st.session_state:
        judul, asal, r, dipakai = st.session_state.rentang
        if dipakai != s.mentah:
            st.warning("Skenario sudah berubah. Hasil di bawah masih dari skenario sebelumnya.")
        t = r[r.kpi == ukuran]
        st.subheader(f"{kpi[ukuran][0]} menurut {judul[0].lower() + judul[1:]}")
        st.caption(f"Skenario: {asal}. Garis tegak adalah selang kepercayaan 95%.")
        garis = list(dict.fromkeys(t.skenario))
        st.plotly_chart(grafik.garis(t, "nilai", "rata", garis, w, judul, kpi[ukuran][1], kpi[ukuran][1],
                                     selang="selang", tinggi=380), key="g4", config={"displayModeBar": False})
        isi = t.assign(teks=[f"{angka(x)} ± {angka(y)}" for x, y in zip(t.rata, t.selang)])
        isi = isi.pivot(index="nilai", columns="skenario", values="teks")[garis]
        isi.index = [angka(x, 0 if float(x).is_integer() else 2) for x in isi.index]
        isi.index.name = judul
        st.dataframe(isi)


def tab_isi(mentah, anak):
    if anak:
        st.write("Yang berbeda dari skenario dasar:")
        st.code(yaml.safe_dump(anak, allow_unicode=True, sort_keys=False), language="yaml")
        simpan_rancangan(anak)
    else:
        st.write("Belum ada perubahan dari skenario dasar.")
    s = susun(rangkai(anak) if anak else mentah)
    sumber = [{"Parameter": f.title,
               "Nilai": teks_jam(v) if f.json_schema_extra["satuan"] == "jam" else
               ("ya" if v else "tidak") if isinstance(v, bool) else f"{v:g}".replace(".", ","),
               "Satuan": f.json_schema_extra["satuan"], "Sumber": s.sumber[n]}
              for n, f in type(s.parameter).model_fields.items() for v in [getattr(s.parameter, n)]]
    st.subheader("Semua parameter dan asal angkanya")
    st.dataframe(sumber, hide_index=True, height="content")


@contextmanager
def galat_di_tempat():
    """Kesalahan saat simulasi berjalan ditampilkan di tabnya, tanpa mematikan tab lain."""
    try:
        yield
    except KesalahanSkenario as e:
        st.error(str(e))


def utama():
    st.set_page_config("Simulasi minimarket", layout="wide")
    mode = "dark" if st.context.theme.type == "dark" else "light"
    w = grafik.WARNA[mode]
    st.html("<style>.stMainBlockContainer { padding-top: 3.5rem; }</style>")
    st.header("Simulasi minimarket")
    mentah, anak = samping()
    dasar = st.session_state.dasar
    try:
        s = susun(rangkai(anak) if anak else mentah)
    except KesalahanSkenario as e:
        st.error("Skenario ini belum bisa dijalankan:\n\n" + str(e).replace("\n", "\n\n"))
        if logika.gudang(dasar, mentah):  # aturannya tetap ditampilkan supaya bisa diperbaiki
            logika.tab_logika(dasar, mentah, None, None, 1, mode)
        return
    if not s.terkalibrasi:
        st.caption(":orange[**Belum dikalibrasi dengan data toko.**] Hasilnya menunjukkan perilaku model, "
                   "bukan rekomendasi.")
    putar = (1, 1)
    z, l, a, b, c = st.tabs(["Animasi", "Logika agen", "Bandingkan skenario", "Uji rentang", "Isi skenario"])
    with z, galat_di_tempat():
        putar = tab_animasi(mentah, anak, mode)
    with l, galat_di_tempat():
        logika.tab_logika(dasar, mentah, s, lambda m: rekaman(m, putar[0], putar[1] - 1), putar[0], mode)
    with a, galat_di_tempat():
        tab_banding(mentah, anak, w)
    with b, galat_di_tempat():
        tab_rentang(mentah, anak, w)
    with c:
        tab_isi(mentah, anak)


# Proses pekerja mengimpor ulang berkas ini, jadi panel hanya boleh jalan sebagai program utama.
if __name__ == "__main__":
    utama()
