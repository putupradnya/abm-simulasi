"""Tab Logika agen: lihat aturan tiap agen, seberapa sering dipakai, dan ubah isinya."""

from collections import Counter
from itertools import count, permutations

import streamlit as st

from domain.minimarket.logika import (AKSI_PESAN, AKSI_STAF, DIGANTIKAN, RESPONS, TABEL, TUGAS, Logika, bawaan,
                                      kalimat, lengkap)
from inti.skenario import susun
from tampilan.animasi import WARNA

AGEN = {
    "Pelanggan": [
        ("pelanggan_rak", "Saat barang yang dicari kosong",
         "Kasus pertama yang cocok dipakai, lalu satu dari empat respons diundi menurut peluangnya."),
        ("pelanggan_antrean", "Saat tiba di antrean kasir",
         "Jika tidak ada kasus yang cocok, atau undiannya tidak kena, pelanggan ikut mengantre.")],
    "Staf tetap": [
        ("staf_tetap", "Setiap kali harus memilih pekerjaan",
         "Diperiksa dari atas. Aturan yang aksinya tidak mungkin dilakukan di tempatnya berdiri dilewati.")],
    "Staf serbaguna": [
        ("staf_serbaguna", "Setiap kali harus memilih pekerjaan",
         "Diperiksa dari atas. Aturan yang aksinya tidak mungkin dilakukan di tempatnya berdiri dilewati.")],
    "Kepala toko": [
        ("urutan_tugas", "Tugas rak mana yang didahulukan", "Berlaku untuk semua staf yang mengerjakan tugas rak."),
        ("pesanan", "Saat toko tutup, untuk tiap kategori barang",
         "Aturan pertama yang cocok menentukan jumlah pesanan. Jika tidak ada yang cocok, tidak memesan.")],
}
KETERANGAN = {
    "Pelanggan": "Datang, mengunjungi rak satu per satu, lalu ke kasir. Keputusannya ada di dua titik.",
    "Staf tetap": "Bertempat di kasir. Memutuskan saat ada yang mengantre, selesai melayani, selesai bertugas, "
                  "tiba di tempat baru, atau saat rak perlu diisi.",
    "Staf serbaguna": "Bertempat di rak. Memutuskan pada saat yang sama seperti staf tetap. Bisa absen.",
    "Kepala toko": "Tidak terlihat di animasi. Mengatur urutan kerja dan memesan barang.",
}
BARU = {
    "staf_tetap": {"maka": "kerjakan"}, "staf_serbaguna": {"maka": "kerjakan"},
    "pelanggan_rak": {"ganti": 45.0, "pindah": 31.0, "tunda": 15.0, "batal": 9.0},
    "pelanggan_antrean": {"peluang": 5.0, "naik": 0.0}, "pesanan": {"maka": "pesan", "jumlah": 100},
}
TANDA = {">=": "minimal (≥)", ">": "lebih dari (>)", "=": "tepat (=)", "<": "kurang dari (<)", "<=": "maksimal (≤)"}
JAM = [x / 2 for x in range(49)]
_nomor = count()


# ---------- penyimpanan selama sesi ----------
def _beri_id(daftar):
    """Tiap aturan punya nomor tetap, supaya isian tidak tertukar saat urutannya berubah."""
    return [{**a, "_id": next(_nomor), "jika": [{**s, "_id": next(_nomor)} for s in a["jika"]]} for a in daftar]


def _tanpa_id(isi):
    if isinstance(isi, dict):
        return {k: _tanpa_id(v) for k, v in isi.items() if k != "_id"}
    return [_tanpa_id(x) for x in isi] if isinstance(isi, list) else isi


def gudang(dasar, mentah) -> dict:
    """Bagian logika yang ditulis sendiri oleh pengguna untuk skenario dasar ini."""
    kunci = f"{dasar}:logika"
    if kunci not in st.session_state:
        asli = Logika.model_validate(mentah.get("logika") or {}).model_dump(exclude_none=True)
        st.session_state[kunci] = {n: v if n == "urutan_tugas" else _beri_id(v) for n, v in asli.items()}
    return st.session_state[kunci]


def perubahan(dasar, mentah) -> dict:
    """Isi 'logika' untuk skenario anak: hanya bagian yang berbeda dari skenario dasar."""
    asli = Logika.model_validate(mentah.get("logika") or {}).model_dump(exclude_none=True)
    kini = _tanpa_id(gudang(dasar, mentah))
    return {n: kini.get(n) for n in DIGANTIKAN if kini.get(n) != asli.get(n)}


def digantikan(dasar, mentah) -> set[str]:
    """Parameter dan kebijakan di samping kiri yang sedang tidak berlaku."""
    return {x for n in gudang(dasar, mentah) for x in DIGANTIKAN[n]}


# ---------- pengamatan ----------
def pemakaian(r) -> dict[str, Counter]:
    """Berapa kali tiap aturan dipakai dalam rekaman satu hari."""
    pakai, rak = {n: Counter() for n in DIGANTIKAN}, list(r["rak"])
    for _, jenis, *x in r["peristiwa"]:
        if jenis == "ambil" and x[3] >= 0:
            pakai["pelanggan_rak"][x[3]] += 1
        elif jenis == "timbang":
            pakai["pelanggan_antrean"][x[1]] += 1
        elif jenis == "putusan":
            pakai[f"staf_{r['staf'][x[0]][0]}"][x[1]] += 1
        elif jenis == "pesan":
            pakai["pesanan"][x[1]] += 1
        elif jenis == "rak":
            rak[x[0]] = x[1]
        elif jenis == "staf" and x[1] in ("rak", "terima"):
            pakai["urutan_tugas"]["kiriman" if x[1] == "terima" else "rak_menipis" if rak[x[3]] else "rak_kosong"] += 1
    return pakai


def ukur_sehari(r) -> dict[str, float]:
    p = r["peristiwa"]
    tunggu = [x[4] for x in p if x[1] == "layan"]
    return {"Hilang, rak kosong": sum(x[1] == "ambil" and x[4] == "hilang" for x in p),
            "Hilang, antrean": sum(x[3] for x in p if x[1] == "pergi"),
            "Rata-rata tunggu": sum(tunggu) / len(tunggu) if tunggu else 0.0}


def alur_pelanggan(r, w) -> str:
    """Diagram alur dengan jumlah kejadian sebenarnya pada hari yang direkam."""
    jenis = Counter(x[1] for x in r["peristiwa"])
    barang = Counter(x[4] for x in r["peristiwa"] if x[1] == "ambil")
    kosong = barang["ganti"] + barang["tunda"] + barang["hilang"]
    simpul = {
        "datang": ("Datang", jenis["datang"], "orang"), "cari": ("Cari barang di rak", jenis["ambil"], "barang"),
        "ada": ("Barang ada", barang["ada"], "barang"), "kosong": ("Rak kosong", kosong, "barang"),
        "ganti": ("Ambil barang lain", barang["ganti"], "barang"), "tunda": ("Tunda", barang["tunda"], "barang"),
        "hilang": ("Beli di toko lain\\natau batal", barang["hilang"], "barang"),
        "kasir": ("Menuju kasir", jenis["antre"] + jenis["pergi"], "orang"),
        "tangan": ("Pulang tanpa barang", jenis["kosong"], "orang"),
        "pergi": ("Pergi karena antrean", jenis["pergi"], "orang"), "antre": ("Mengantre", jenis["antre"], "orang"),
        "bayar": ("Membayar", jenis["bayar"], "orang")}
    rugi = {"hilang", "pergi", "tangan"}
    isi = "".join('{} [label="{}\\n{} {}", color="{}"];'.format(
        n, a, f"{b:,}".replace(",", "."), c, w["bahaya" if n in rugi else "redup"]) for n, (a, b, c) in simpul.items())
    return (f'digraph {{ rankdir=LR; bgcolor="transparent"; nodesep=.18; ranksep=.35;'
            f'node [shape=box, style=rounded, fontname="sans-serif", fontsize=12, color="{w["redup"]}", fontcolor="{w["teks"]}"];'
            f'edge [color="{w["redup"]}", arrowsize=.6]; {isi}'
            "datang -> cari -> {ada kosong}; kosong -> {ganti tunda hilang}; {ada ganti} -> kasir -> {antre pergi};"
            "{tunda hilang} -> tangan [style=dashed]; antre -> bayar; }")


# ---------- mengubah ----------
def _tulis(isi, medan, kunci):
    isi[medan] = st.session_state[kunci]


def _tulis_ukuran(syarat, kunci):
    syarat["ukuran"] = st.session_state[kunci]
    syarat["nilai"] = 17.0 if syarat["ukuran"] == "jam" else 1


def _tulis_peluang(aturan, medan, kunci):
    """Empat peluang selalu berjumlah 100: 'batal' menampung sisanya."""
    lain = sum(aturan[n] for n in ("ganti", "pindah", "tunda") if n != medan)
    aturan[medan] = min(st.session_state[kunci], 100 - lain)
    st.session_state[kunci] = aturan[medan]
    aturan["batal"] = round(100 - lain - aturan[medan], 6)


def _geser(daftar, i, arah):
    daftar[i], daftar[i + arah] = daftar[i + arah], daftar[i]


def _tambah_syarat(aturan, bagian):
    aturan["jika"].append({"ukuran": next(iter(TABEL[bagian])), "banding": ">=", "nilai": 1, "_id": next(_nomor)})


def _tambah_aturan(daftar, bagian):
    """Aturan baru ditaruh paling atas, supaya tidak tertutup aturan 'selain itu'."""
    daftar.insert(0, {"aktif": True, "jika": [{"ukuran": next(iter(TABEL[bagian])), "banding": ">=", "nilai": 1,
                                               "_id": next(_nomor)}], **BARU[bagian], "_id": next(_nomor)})


def _mulai_ubah(simpanan, bagian, isi):
    simpanan[bagian] = isi if bagian == "urutan_tugas" else _beri_id(isi)


def _jam(x):
    return f"{int(x):02d}.{round(x % 1 * 60):02d}"


def _isian_syarat(aturan, s, j, bagian):
    tabel, k = TABEL[bagian], f"logika:{s['_id']}"
    a = st.container(horizontal=True, vertical_alignment="bottom")  # turun baris sendiri di layar sempit
    ukuran = list(tabel)
    a.selectbox("Jika" if j == 0 else "dan", ukuran, index=ukuran.index(s["ukuran"]), key=f"{k}:u", width=300,
                format_func=lambda u: tabel[u][0], on_change=_tulis_ukuran, args=(s, f"{k}:u"))
    a.selectbox("Perbandingan", list(TANDA), index=list(TANDA).index(s["banding"]), key=f"{k}:b", width=160,
                format_func=TANDA.get, on_change=_tulis, args=(s, "banding", f"{k}:b"))
    kn = f"{k}:n:{s['ukuran']}"
    if s["ukuran"] == "jam":
        pilihan = sorted({*JAM, s["nilai"]})
        a.selectbox("Pukul", pilihan, width=140, index=pilihan.index(s["nilai"]), key=kn, format_func=_jam,
                    on_change=_tulis, args=(s, "nilai", kn))
    else:
        a.number_input(tabel[s["ukuran"]][1].capitalize() or "Nilai", 0, 10000, int(s["nilai"]), key=kn, width=140,
                       on_change=_tulis, args=(s, "nilai", kn))
    a.button("", icon=":material/close:", key=f"{k}:x", help="Hapus syarat ini",
             on_click=aturan["jika"].remove, args=(s,))


def _isian_maka(a, bagian):
    k = f"logika:{a['_id']}"
    if bagian.startswith("staf"):
        st.selectbox("Maka", list(AKSI_STAF), index=list(AKSI_STAF).index(a["maka"]), key=f"{k}:m",
                     format_func=lambda x: f"{AKSI_STAF[x][0]} (hanya saat {AKSI_STAF[x][1]})",
                     on_change=_tulis, args=(a, "maka", f"{k}:m"))
    elif bagian == "pesanan":
        x, y = st.columns(2)
        x.selectbox("Maka", list(AKSI_PESAN), index=list(AKSI_PESAN).index(a["maka"]), key=f"{k}:m",
                    format_func=AKSI_PESAN.get, on_change=_tulis, args=(a, "maka", f"{k}:m"))
        y.number_input("Unit", 0, 5000, int(a["jumlah"]), 10, key=f"{k}:j", on_change=_tulis, args=(a, "jumlah", f"{k}:j"))
    elif bagian == "pelanggan_antrean":
        x, y = st.columns(2)
        x.number_input("Maka pergi dengan peluang (%)", 0.0, 100.0, float(a["peluang"]), .5, "%g", key=f"{k}:p",
                       on_change=_tulis, args=(a, "peluang", f"{k}:p"))
        y.number_input("Naik tiap orang di atas batas (%)", 0.0, 100.0, float(a["naik"]), .5, "%g", key=f"{k}:t",
                       on_change=_tulis, args=(a, "naik", f"{k}:t"),
                       help="Batasnya adalah angka pada syarat antrean (≥ atau >). Tanpa syarat itu, peluang tidak naik.")
    else:
        kolom = st.columns(4)
        for wadah, n in zip(kolom, ("ganti", "pindah", "tunda")):
            wadah.number_input(f"{RESPONS[n].capitalize()} (%)", 0.0, 100.0, float(a[n]), 1.0, "%g", key=f"{k}:{n}",
                               on_change=_tulis_peluang, args=(a, n, f"{k}:{n}"))
        kolom[3].metric("Batal (sisanya)", f"{a['batal']:g}%".replace(".", ","))


def _ubah_aturan(daftar, bagian, pakai):
    st.button("Tambah aturan", icon=":material/add:", key=f"logika:{bagian}:tambah", on_click=_tambah_aturan, args=(daftar, bagian))
    for i, a in enumerate(daftar):
        k = f"logika:{a['_id']}"
        with st.container(border=True):
            baris = st.container(horizontal=True, vertical_alignment="center")
            baris.markdown(f"**Aturan {i + 1}**" + (f", dipakai {pakai[i]} kali" if pakai is not None else ""), width="stretch")
            baris.toggle("Aktif", a["aktif"], key=f"{k}:a", on_change=_tulis, args=(a, "aktif", f"{k}:a"))
            baris.button("", icon=":material/arrow_upward:", key=f"{k}:naik", help="Naikkan", disabled=i == 0,
                         on_click=_geser, args=(daftar, i, -1))
            baris.button("", icon=":material/arrow_downward:", key=f"{k}:turun", help="Turunkan",
                         disabled=i == len(daftar) - 1, on_click=_geser, args=(daftar, i, 1))
            baris.button("", icon=":material/delete:", key=f"{k}:hapus", help="Hapus aturan",
                         on_click=daftar.remove, args=(a,))
            for j, s in enumerate(a["jika"]):
                _isian_syarat(a, s, j, bagian)
            if not a["jika"]:
                st.caption("Tanpa syarat: selalu berlaku jika aturan di atasnya tidak dipakai.")
            st.button("Tambah syarat", key=f"{k}:syarat", type="tertiary", icon=":material/add:",
                      on_click=_tambah_syarat, args=(a, bagian))
            _isian_maka(a, bagian)
    if not daftar:
        st.info("Belum ada aturan di bagian ini.")


def _lihat_aturan(teks, pakai):
    for i, a in enumerate(teks):
        isi = f"**{i + 1}.** {a['jika']} → **{a['maka']}**"
        kali = "" if pakai is None else f" :gray-badge[{pakai[i]} kali]"
        st.markdown(isi + kali if a["aktif"] else f":gray[{isi} (tidak aktif)]")


def _bagian(bagian, judul, penjelasan, simpanan, berlaku, teks, pakai):
    diubah = bagian in simpanan
    baris = st.container(horizontal=True, vertical_alignment="center")
    baris.markdown(f"#### {judul}", width="stretch")
    if diubah:
        baris.button("Kembalikan ke bawaan", key=f"logika:{bagian}:bawaan", on_click=simpanan.pop, args=(bagian,))
    else:
        baris.button("Ubah aturan", key=f"logika:{bagian}:ubah", type="primary", on_click=_mulai_ubah,
                     args=(simpanan, bagian, berlaku.model_dump()[bagian]))
    st.caption(penjelasan + (" :orange[**Memakai aturan sendiri, bukan bawaan.**]" if diubah else ""))
    if bagian == "urutan_tugas":
        jumlah = pakai or Counter()
        if diubah:
            pilihan = [list(x) for x in permutations(TUGAS)]
            st.selectbox("Urutan", pilihan, index=pilihan.index(simpanan[bagian]), key="logika:urutan", label_visibility="collapsed",
                         format_func=lambda x: ", lalu ".join(TUGAS[n] for n in x).capitalize(),
                         on_change=_tulis, args=(simpanan, bagian, "logika:urutan"))
        for i, n in enumerate(berlaku.urutan_tugas, 1):
            st.markdown(f"**{i}.** {TUGAS[n].capitalize()}" + (f", {jumlah[n]} kali dimulai atau dilanjutkan" if pakai is not None else ""))
    elif diubah:
        _ubah_aturan(simpanan[bagian], bagian, pakai)
    else:
        _lihat_aturan(teks[bagian], pakai)


def tab_logika(dasar, mentah, s, rekam, hari, mode):
    """s bernilai None jika rancangan sekarang tidak sah, supaya aturannya tetap bisa diperbaiki."""
    simpanan = gudang(dasar, mentah)
    r = rekam(s.mentah) if s else None
    acuan = s or susun({**mentah, "logika": {}})
    berlaku = lengkap(acuan.parameter, acuan.kebijakan, acuan.logika)
    pakai, teks = pemakaian(r) if r else {}, kalimat(berlaku)
    if r and simpanan:
        lama, baru = ukur_sehari(rekam({**s.mentah, "logika": {}})), ukur_sehari(r)
        with st.container(border=True):
            st.markdown(f"**Pengaruh aturan yang diubah pada hari ke-{hari}**")
            wadah = st.container(horizontal=True)
            for n, v in baru.items():
                d, satuan = (1, "menit") if "tunggu" in n else (0, "unit")
                beda = round(v - lama[n], d)
                wadah.metric(n, f"{v:.{d}f} {satuan}".replace(".", ","), f"{beda:+.{d}f} {satuan}".replace(".", ",") if beda else "sama",
                             delta_color="inverse" if beda else "off", delta_arrow="auto" if beda else "off", width=160)
            st.caption("Dibandingkan dengan logika bawaan, satu hari dari satu ulangan. "
                       "Untuk menarik kesimpulan, pakai tab Bandingkan skenario.")
    agen = st.segmented_control("Agen", list(AGEN), default="Staf serbaguna", key="logika:agen", required=True,
                                format_func=lambda x: x + (" •" if any(b in simpanan for b, *_ in AGEN[x]) else ""))
    st.write(KETERANGAN[agen])
    if agen == "Pelanggan" and r:
        st.graphviz_chart(alur_pelanggan(r, WARNA[mode]), width="stretch")
    if r:
        st.caption(f"Jumlah pemakaian dihitung dari hari ke-{hari} yang diputar di tab Animasi.")
    for bagian, judul, penjelasan in AGEN[agen]:
        _bagian(bagian, judul, penjelasan, simpanan, berlaku, teks, pakai.get(bagian) if r else None)
