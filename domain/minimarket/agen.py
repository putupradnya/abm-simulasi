"""Agen minimarket: pelanggan, staf tetap, staf serbaguna, dan kepala toko."""

from mesa import Agent

from domain.minimarket.logika import UKURAN_PELANGGAN, UKURAN_PESAN, UKURAN_STAF
from inti.skenario import KesalahanSkenario

BATAS_BOLAK_BALIK = 50  # pindah sebanyak ini pada menit yang sama berarti aturannya saling bertentangan


class Pelanggan(Agent):
    def __init__(self, model, daftar, lama, u_respons, u_pergi, layanan):
        super().__init__(model)
        self.daftar = daftar          # kategori yang dicari, urut sesuai letak rak
        self.lama = lama              # menit di tiap zona
        self.u_respons = u_respons
        self.u_pergi = u_pergi
        self.layanan = layanan        # pengali waktu layanan, rata-rata 1
        self.keranjang = []
        self.gagal = 0                # barang yang dicari tetapi tidak didapat
        self.posisi = 0
        self.diukur = model.sedang_diukur
        self.hari = model.hari
        model.rekam("datang", self.unique_id)
        self.berjalan()

    def berjalan(self):
        if self.posisi < len(self.daftar):
            lama = self.lama[self.posisi]
            self.model.rekam("zona", self.unique_id, self.daftar[self.posisi], round(lama, 3))
            self.model.schedule_event(self.ambil, after=lama)
        else:
            self.ke_kasir()

    def ambil(self):
        m = self.model
        k = self.daftar[self.posisi]
        m.catat(self, "unit_diminta")
        if m.ambil_dari_rak(k):
            self.keranjang.append(k)
            m.rekam("ambil", self.unique_id, k, "ada", -1)
        else:
            m.rekam("ambil", self.unique_id, k, *self.hadapi_rak_kosong(k))
        self.posisi += 1
        self.berjalan()

    def kasus(self, daftar):
        """Nomor dan isi kasus pertama yang cocok dengan keadaan pelanggan."""
        return next(((i, a) for i, a in enumerate(daftar)
                     if a.cocok(UKURAN_PELANGGAN, self.model, self)), (-1, None))

    def hadapi_rak_kosong(self, k) -> tuple[str, int]:
        m = self.model
        nomor, a = self.kasus(m.logika.pelanggan_rak)
        u = self.u_respons[k] * 100
        if a and u < a.ganti:
            for geser in range(1, len(m.rak)):
                lain = (k + geser) % len(m.rak)
                if m.ambil_dari_rak(lain):
                    self.keranjang.append(lain)
                    m.catat(self, "unit_diganti")
                    return "ganti", nomor
        self.gagal += 1
        if a and a.ganti + a.pindah <= u < 100 - a.batal:
            m.catat(self, "unit_tertunda")
            return "tunda", nomor
        m.catat(self, "hilang_rak")
        return "hilang", nomor

    def ke_kasir(self):
        m = self.model
        if not self.keranjang:
            m.catat(self, "pulang_kosong")
            m.rekam("kosong", self.unique_id)
            self.keluar()
            return
        nomor, a = self.kasus(m.logika.pelanggan_antrean)
        peluang = a.peluang_pergi(len(m.antrean)) if a else 0
        pergi = self.u_pergi * 100 < peluang
        if a:
            m.rekam("timbang", self.unique_id, nomor, len(m.antrean), round(peluang, 2), pergi)
        if pergi:
            m.catat(self, "pelanggan_pergi")
            m.catat(self, "hilang_antrean", len(self.keranjang))
            m.rekam("pergi", self.unique_id, len(self.keranjang))
            m.kembalikan(self.keranjang)
            self.keluar()
            return
        m.antre(self)

    def keluar(self):
        self.model.pelanggan_keluar += 1
        self.remove()


class Staf(Agent):
    """Staf menjalankan daftar aturannya dari atas. Yang diatur di sini hanya batas fisiknya."""

    kelompok = ""
    lokasi_awal = "rak"

    def __init__(self, model, nomor):
        super().__init__(model)
        self.nomor = nomor
        self.aturan = getattr(model.logika, f"staf_{self.kelompok}")
        self.hadir = True
        self.lokasi = self.lokasi_awal
        self.status = "siaga"
        self.sejak = model.time
        self.tugas = None             # ("rak", kategori) atau ("terima", kiriman)
        self.peristiwa = None
        self.pelanggan = None
        self._pindah = (-1.0, 0)      # waktu pindah terakhir dan banyaknya pada waktu itu

    def tinjau(self):
        """Putuskan langkah berikutnya. Layanan dan perpindahan tidak bisa dipotong."""
        if self.status not in ("melayani", "pindah"):
            self.putuskan()

    def putuskan(self):
        if not self.hadir:
            self.pindah("rak") if self.lokasi == "kasir" else self.diam()
            return
        for i, a in enumerate(self.aturan):
            if self.bisa(a.maka) and a.cocok(UKURAN_STAF, self.model, self):
                if not (a.maka == "siaga" and self.status == "siaga"):
                    self.model.rekam("putusan", self.model.semua_staf.index(self), i, a.maka,
                                     a.terlihat(UKURAN_STAF, self.model, self))
                self.lakukan(a.maka)
                return
        self.diam()

    def bisa(self, aksi) -> bool:
        if self.lokasi == "kasir":
            return aksi in ("siaga", "ke_rak") or (aksi == "layani" and len(self.model.antrean) > 0)
        return aksi == "ke_kasir" or (aksi == "kerjakan" and self.tugas is None
                                      and self.model.jumlah_tugas() > 0)

    def lakukan(self, aksi):
        if aksi == "layani":
            self.layani()
        elif aksi == "siaga":
            self.siaga()
        elif aksi == "kerjakan":
            self.mulai_tugas()
        else:
            self.hentikan_tugas()
            self.pindah("kasir" if aksi == "ke_kasir" else "rak")

    def diam(self):
        """Tidak ada aturan yang cocok: jaga kasir, atau lanjutkan yang sedang dikerjakan di rak."""
        if self.lokasi == "kasir":
            self.siaga()
        elif self.tugas is None:
            baru = "menganggur" if self.hadir else "absen"
            if self.status != baru:
                self.ganti_status(baru)

    def rekan_menuju_kasir(self) -> int:
        rekan = getattr(self.model, self.kelompok)
        return sum(s.status == "pindah" and s.lokasi == "kasir" for s in rekan)

    def ganti_status(self, baru):
        self.model.catat_staf(self.kelompok, self.status, self.sejak)
        self.status, self.sejak = baru, self.model.time
        self.model.rekam("staf", *self.potret())

    def potret(self) -> tuple:
        """Nomor urut, status, lokasi, dan rak yang dikerjakan (-1 jika tidak ada)."""
        rak = self.tugas[1] if self.tugas and self.tugas[0] == "rak" else -1
        return self.model.semua_staf.index(self), self.status, self.lokasi, rak

    def siaga(self):
        if self.status != "siaga":
            self.ganti_status("siaga")

    def layani(self):
        self.ganti_status("melayani")
        self.pelanggan = self.model.panggil_berikutnya(self)

    def selesai_melayani(self):
        self.model.transaksi_selesai(self.pelanggan)
        self.pelanggan = None
        self.ganti_status("menganggur")
        self.tinjau()

    def pindah(self, tujuan):
        waktu, kali = self._pindah
        self._pindah = (self.model.time, kali + 1 if waktu == self.model.time else 1)
        if self._pindah[1] > BATAS_BOLAK_BALIK:
            raise KesalahanSkenario(f"Staf {self.kelompok} {self.nomor + 1} bolak-balik tanpa henti. "
                                    "Aturan pindah ke rak dan ke kasir saling bertentangan.")
        self.lokasi = tujuan
        self.ganti_status("pindah")
        self.model.schedule_event(self.sampai, after=self.model.p.waktu_pindah)

    def sampai(self):
        self.ganti_status("menganggur" if self.hadir else "absen")
        self.tinjau()

    def mulai_tugas(self):
        m = self.model
        self.tugas = m.tugas_berikutnya()
        self.ganti_status(self.tugas[0])
        self.peristiwa = m.schedule_event(self.selesai_tugas, after=m.mulai_tugas(self.tugas))

    def selesai_tugas(self):
        tugas, self.tugas, self.peristiwa = self.tugas, None, None
        self.model.tuntaskan(tugas)
        self.tinjau()

    def hentikan_tugas(self):
        """Tugas ditinggal. Sisa waktunya disimpan untuk dilanjutkan."""
        if self.tugas is not None:
            self.model.tunda_tugas(self.tugas, self.peristiwa.time - self.model.time)
            self.peristiwa.cancel()
            self.tugas = self.peristiwa = None


class StafTetap(Staf):
    """Berangkat dari kasir. Selalu hadir."""

    kelompok = "tetap"
    lokasi_awal = "kasir"


class StafSerbaguna(Staf):
    """Berangkat dari rak. Bisa absen."""

    kelompok = "serbaguna"

    def __init__(self, model, nomor):
        super().__init__(model, nomor)
        self.hadir = False
        self.status = "absen"


class KepalaToko(Agent):
    """Memesan barang setiap toko tutup."""

    def pesan(self) -> dict[int, int]:
        m, pesanan = self.model, {}
        for k in range(len(m.rak)):
            for i, a in enumerate(m.logika.pesanan):
                if not a.cocok(UKURAN_PESAN, m, k):
                    continue
                posisi = m.rak[k] + m.gudang[k] + m.dipesan[k]
                jumlah = a.jumlah if a.maka == "pesan" else max(a.jumlah - posisi, 0)
                if jumlah:
                    pesanan[k] = jumlah
                    m.rekam("pesan", k, i, jumlah, posisi)
                break
        return pesanan
