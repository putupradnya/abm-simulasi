import numpy as np
from mesa import Model
from scipy.stats import binom

from domain.minimarket.agen import KepalaToko, Pelanggan, StafSerbaguna, StafTetap
from domain.minimarket.logika import kalimat, lengkap
from domain.minimarket.parameter import JUMLAH_KATEGORI
from inti.acak import Acak, waktu_kedatangan
from inti.antrean import Antrean
from inti.waktu import MENIT_PER_HARI, JamBuka

CACAH = ("pelanggan", "transaksi", "pelanggan_pergi", "pulang_kosong", "unit_diminta",
         "unit_terjual", "unit_diganti", "unit_tertunda", "hilang_antrean", "hilang_rak")


class Kiriman:
    def __init__(self, isi, sisa):
        self.isi = isi
        self.sisa = sisa


class ModelMinimarket(Model):
    def __init__(self, skenario, ulangan: int = 0, rekam_hari: int | None = None):
        e = skenario.eksperimen
        super().__init__(rng=e.benih)
        self.p = skenario.parameter
        self.logika = lengkap(self.p, skenario.kebijakan, skenario.logika)
        self.kejadian = skenario.kejadian
        self.acak = Acak(e.benih, ulangan)
        self.hari_pemanasan, self.hari_ukur = e.hari_pemanasan, e.hari_ukur
        self.mulai_ukur = e.hari_pemanasan * MENIT_PER_HARI
        self.akhir = (e.hari_pemanasan + e.hari_ukur) * MENIT_PER_HARI
        self.jam_toko = JamBuka(self.p.jam_buka, self.p.jam_tutup)
        self.hari = 0
        self.buka_sekarang = False
        self.rekam_hari = rekam_hari  # hari pengukuran yang direkam untuk animasi
        self.rekaman = None
        self._merekam = False

        n = JUMLAH_KATEGORI
        self.antrean = Antrean()
        self.rak = [self.p.kapasitas_rak] * n
        self.gudang = [self.p.jumlah_pesan] * n
        self.dipesan = [0] * n
        self.sisa_isi = {}            # kategori -> menit kerja yang tersisa
        self.rak_dikerjakan = set()
        self.kiriman_menunggu = []
        self._dijalan = []
        self.stok_awal = sum(self.rak) + sum(self.gudang)

        # Penghitung seluruh simulasi, untuk pemeriksaan konservasi.
        self.diterima = self.terjual = 0
        self.pelanggan_masuk = self.pelanggan_keluar = 0

        # Penghitung masa pengukuran.
        self.cacah = dict.fromkeys(CACAH, 0)
        self.harian = {c: np.zeros(e.hari_ukur) for c in ("unit_diminta", "hilang_antrean", "hilang_rak")}
        self.tunggu_sibuk, self.tunggu_normal = [], []
        self.jam_tunggu, self.jam_layan, self.jam_datang = np.zeros(24), np.zeros(24), np.zeros(24)
        self.jam_antrean = np.zeros(24)
        self.menit_staf = {kelompok: dict.fromkeys(
            ("melayani", "siaga", "pindah", "rak", "terima", "menganggur", "absen"), 0.0)
            for kelompok in ("tetap", "serbaguna")}
        self.keadaan_rak = ["isi"] * n
        self.rak_sejak = [0.0] * n
        self.menit_kosong = {"semu": 0.0, "nyata": 0.0}

        self.kepala = KepalaToko(self)
        self.tetap = [StafTetap(self, i) for i in range(self.p.staf_tetap)]
        self.serbaguna = [StafSerbaguna(self, i) for i in range(self.p.staf_serbaguna)]
        self.semua_staf = [*self.serbaguna, *self.tetap]
        self._sebaran_jumlah = binom.cdf(
            np.arange(n), n - 1, (self.p.kategori_per_pelanggan - 1) / (n - 1))
        self.schedule_event(self.buka, at=self.p.jam_buka * 60)

    # ---------- waktu ----------
    @property
    def jam(self) -> float:
        return JamBuka.jam(self.time)

    @property
    def sedang_diukur(self) -> bool:
        return self.time >= self.mulai_ukur

    @property
    def jam_sibuk(self) -> bool:
        return self.p.jam_sibuk_mulai <= self.jam < self.p.jam_sibuk_selesai

    def jalankan(self):
        self.run_until(self.akhir)
        for s in self.semua_staf:
            s.ganti_status(s.status)
        for k in range(len(self.rak)):
            self._catat_rak(k)

    def step(self):
        """Mesa memanggil ini tiap menit. Dipakai untuk memotret panjang antrean."""
        if self.sedang_diukur and self.buka_sekarang:
            self.jam_antrean[int(self.jam)] += len(self.antrean)

    # ---------- buka dan tutup ----------
    def buka(self):
        self.hari = JamBuka.hari(self.time)
        self.buka_sekarang = True
        self._merekam = self.hari_ke == self.rekam_hari
        if self._merekam:
            self._mulai_rekaman()
        absen = sum(k.jumlah for k in self.kejadian if k.jenis == "staf_absen"
                    and k.hari <= self.hari_ke < k.hari + k.lama_hari)
        for s in self.serbaguna:
            s.hadir = s.nomor >= absen
            if not s.hadir:
                s.hentikan_tugas()
            if s.status in ("absen", "menganggur", "rak", "terima"):
                s.ganti_status(s.status if s.tugas else "menganggur" if s.hadir else "absen")
            s.tinjau()
        for s in self.tetap:
            s.tinjau()
        # Aturan yang menyebut jam perlu ditinjau tepat pada jam itu.
        jam_aturan = {x.nilai for s in self.semua_staf for a in s.aturan if a.aktif for x in a.jika if x.ukuran == "jam"}
        for jam in sorted(jam_aturan):
            if self.time % MENIT_PER_HARI < jam * 60 <= self.p.jam_tutup * 60:
                self.schedule_event(self.tinjau_semua, at=self.hari * MENIT_PER_HARI + jam * 60)
        self._siapkan_pelanggan()
        self.schedule_event(self.tutup, at=self.hari * MENIT_PER_HARI + self.p.jam_tutup * 60)

    def tutup(self):
        self.buka_sekarang = False
        pesanan = self.kepala.pesan() if self.p.hitung_stok else {}
        if pesanan:
            for k, jumlah in pesanan.items():
                self.dipesan[k] += jumlah
            tiba = self.hari + self.p.lama_kirim
            tiba += sum(k.mundur_hari for k in self.kejadian if k.jenis == "telat_kirim"
                        and k.hari == tiba - self.hari_pemanasan + 1)
            self._dijalan.append((tiba, Kiriman(pesanan, self.p.waktu_terima)))
            self.schedule_event(self.kiriman_tiba, at=tiba * MENIT_PER_HARI + self.p.jam_kirim * 60)
        self.schedule_event(self.buka, at=(self.hari + 1) * MENIT_PER_HARI + self.p.jam_buka * 60)

    @property
    def hari_ke(self) -> int:
        """Hari pengukuran, mulai dari 1. Masa pemanasan bernilai 0 atau kurang."""
        return self.hari - self.hari_pemanasan + 1

    # ---------- kedatangan ----------
    def _laju(self, jam: float) -> float:
        p = self.p
        sibuk = p.jam_sibuk_mulai <= jam < p.jam_sibuk_selesai
        laju = p.pengali_kedatangan / (p.jarak_kedatangan_sibuk if sibuk else p.jarak_kedatangan_normal)
        for k in self.kejadian:
            if (k.jenis == "lonjakan_pelanggan" and k.hari in (None, self.hari_ke)
                    and k.mulai <= jam < k.selesai):
                laju *= k.faktor
        return laju

    def _siapkan_pelanggan(self):
        p, n = self.p, JUMLAH_KATEGORI
        batas = {p.jam_buka, p.jam_tutup, p.jam_sibuk_mulai, p.jam_sibuk_selesai}
        for k in self.kejadian:
            if k.jenis == "lonjakan_pelanggan":
                batas |= {min(max(j, p.jam_buka), p.jam_tutup) for j in (k.mulai, k.selesai)}
        batas = sorted(batas)
        laju = [self._laju((a + b) / 2) for a, b in zip(batas, batas[1:])]
        waktu = waktu_kedatangan(self.acak.aliran("kedatangan", self.hari), [b * 60 for b in batas], laju)
        m = len(waktu)
        self._waktu = waktu + self.hari * MENIT_PER_HARI
        u = self.acak.aliran("jumlah", self.hari).random(m)
        self._jumlah = np.minimum(np.searchsorted(self._sebaran_jumlah, u) + 1, n)
        self._urutan = np.argsort(self.acak.aliran("pilihan", self.hari).random((m, n)), axis=1)
        self._lama = (self.acak.aliran("belanja", self.hari).standard_exponential((m, n))
                      * p.waktu_belanja_per_kategori)
        self._u_respons = self.acak.aliran("respons", self.hari).random((m, n))
        self._u_pergi = self.acak.aliran("pergi", self.hari).random(m)
        self._layanan = self.acak.aliran("layanan", self.hari).standard_exponential(m)
        self._ke = 0
        if m:
            self.schedule_event(self.pelanggan_datang, at=self._waktu[0])

    def pelanggan_datang(self):
        i = self._ke
        self._ke += 1
        if self._ke < len(self._waktu):
            self.schedule_event(self.pelanggan_datang, at=self._waktu[self._ke])
        self.pelanggan_masuk += 1
        if self.sedang_diukur:
            self.cacah["pelanggan"] += 1
            self.jam_datang[int(self.jam)] += 1
        Pelanggan(self, sorted(self._urutan[i, :self._jumlah[i]].tolist()), self._lama[i].tolist(),
                  self._u_respons[i].tolist(), float(self._u_pergi[i]), float(self._layanan[i]))

    # ---------- kasir ----------
    def antre(self, pelanggan):
        self.antrean.masuk(pelanggan, self.time)
        self.rekam("antre", pelanggan.unique_id)
        # Yang sudah di kasir didahulukan, baru staf tetap yang sedang di rak.
        for s in sorted(self.tetap, key=lambda s: s.lokasi != "kasir"):
            s.tinjau()
        for s in self.serbaguna:
            if not len(self.antrean):
                break
            s.tinjau()

    def panggil_berikutnya(self, staf):
        pelanggan, sejak = self.antrean.berikutnya()
        self.rekam("layan", pelanggan.unique_id, self.semua_staf.index(staf), round(self.time - sejak, 3))
        if pelanggan.diukur:
            tunggu = self.time - sejak
            jam = JamBuka.jam(sejak)
            sibuk = self.p.jam_sibuk_mulai <= jam < self.p.jam_sibuk_selesai
            (self.tunggu_sibuk if sibuk else self.tunggu_normal).append(tunggu)
            self.jam_tunggu[int(jam)] += tunggu
            self.jam_layan[int(jam)] += 1
        rata = self.p.layanan_sibuk if self.jam_sibuk else self.p.layanan_normal
        self.schedule_event(staf.selesai_melayani, after=rata * pelanggan.layanan)
        return pelanggan

    def transaksi_selesai(self, pelanggan):
        self.terjual += len(pelanggan.keranjang)
        self.rekam("bayar", pelanggan.unique_id, len(pelanggan.keranjang))
        self.catat(pelanggan, "transaksi")
        self.catat(pelanggan, "unit_terjual", len(pelanggan.keranjang))
        pelanggan.keluar()

    def tinjau_semua(self):
        for s in self.semua_staf:
            s.tinjau()

    # ---------- stok ----------
    def rak_kosong_bagi(self, staf) -> int:
        """Rak kosong yang barangnya ada di gudang dan tidak sedang diisi rekan."""
        if not self.buka_sekarang:
            return 0
        rekan = {s.tugas[1] for s in self.semua_staf if s is not staf and s.tugas and s.tugas[0] == "rak"}
        return sum(self.rak[k] == 0 and self.gudang[k] > 0 and k not in rekan for k in range(len(self.rak)))

    def ambil_dari_rak(self, k) -> bool:
        if not self.p.hitung_stok:
            return True
        if self.rak[k] == 0:
            return False
        self.rak[k] -= 1
        self.rekam("rak", k, self.rak[k], self.gudang[k])
        if self.rak[k] == 0:
            self._catat_rak(k)
        if self.perlu_isi(k):
            self._bangunkan_staf()
        return True

    def kembalikan(self, keranjang):
        if self.p.hitung_stok:
            for k in keranjang:
                self.rak[k] += 1
                self.rekam("rak", k, self.rak[k], self.gudang[k])
                self._catat_rak(k)

    def perlu_isi(self, k) -> bool:
        return (self.gudang[k] > 0 and k not in self.rak_dikerjakan
                and self.rak[k] <= self.p.ambang_isi_rak * self.p.kapasitas_rak)

    def kiriman_tiba(self):
        tiba = next(x for x in self._dijalan if x[0] == JamBuka.hari(self.time))
        self._dijalan.remove(tiba)
        self.kiriman_menunggu.append(tiba[1])
        self._bangunkan_staf()

    def _bangunkan_staf(self):
        for s in self.semua_staf:
            if s.status in ("menganggur", "siaga"):
                s.tinjau()

    def _catat_rak(self, k):
        """Tutup catatan keadaan rak sebelumnya dan mulai yang baru."""
        t1 = max(self.rak_sejak[k], self.mulai_ukur)
        if self.keadaan_rak[k] != "isi" and self.time > t1:
            self.menit_kosong[self.keadaan_rak[k]] += self.jam_toko.menit_buka(t1, self.time)
        self.rak_sejak[k] = self.time
        self.keadaan_rak[k] = "isi" if self.rak[k] else "semu" if self.gudang[k] else "nyata"

    # ---------- tugas rak dan kiriman ----------
    def tugas_berikutnya(self):
        """Tugas pertama yang tersedia menurut urutan dari kepala toko."""
        perlu = [k for k in range(len(self.rak)) if self.perlu_isi(k)]
        kritis = [k for k in perlu if self.rak[k] == 0]
        for jenis in self.logika.urutan_tugas:
            if jenis == "rak_kosong" and kritis:
                return "rak", kritis[0]
            if jenis == "kiriman" and self.kiriman_menunggu:
                return "terima", self.kiriman_menunggu[0]
            if jenis == "rak_menipis" and perlu:
                return "rak", min(perlu, key=lambda k: self.rak[k])
        return None

    def jumlah_tugas(self) -> int:
        if not self.buka_sekarang:
            return 0
        return len(self.kiriman_menunggu) + sum(self.perlu_isi(k) for k in range(len(self.rak)))

    def mulai_tugas(self, tugas) -> float:
        jenis, isi = tugas
        if jenis == "terima":
            self.kiriman_menunggu.remove(isi)
            return isi.sisa
        self.rak_dikerjakan.add(isi)
        return self.sisa_isi.pop(isi, self.p.waktu_isi_rak)

    def tunda_tugas(self, tugas, sisa):
        jenis, isi = tugas
        if jenis == "terima":
            isi.sisa = sisa
            self.kiriman_menunggu.insert(0, isi)
        else:
            self.rak_dikerjakan.discard(isi)
            self.sisa_isi[isi] = sisa

    def tuntaskan(self, tugas):
        jenis, isi = tugas
        if jenis == "terima":
            for k, jumlah in isi.isi.items():
                self.gudang[k] += jumlah
                self.dipesan[k] -= jumlah
                self.diterima += jumlah
                self.rekam("rak", k, self.rak[k], self.gudang[k])
                self._catat_rak(k)
            self._bangunkan_staf()
        else:
            self.rak_dikerjakan.discard(isi)
            pindah = max(min(self.p.kapasitas_rak - self.rak[isi], self.gudang[isi]), 0)
            self.rak[isi] += pindah
            self.gudang[isi] -= pindah
            self.rekam("rak", isi, self.rak[isi], self.gudang[isi])
            self._catat_rak(isi)

    # ---------- rekaman untuk animasi ----------
    def _mulai_rekaman(self):
        self.rekaman = {
            "kapasitas": self.p.kapasitas_rak,
            "menipis": self.p.ambang_isi_rak * self.p.kapasitas_rak,
            "waktu_pindah": self.p.waktu_pindah,
            "buka": self.p.jam_buka * 60, "tutup": self.p.jam_tutup * 60,
            "sibuk": self.p.jam_sibuk_mulai * 60,
            "rak": list(self.rak), "gudang": list(self.gudang),
            "staf": [[s.kelompok, s.nomor + 1, *s.potret()[1:]] for s in self.semua_staf],
            "logika": kalimat(self.logika),
            "peristiwa": []}

    def rekam(self, jenis, *isi):
        if self._merekam:
            menit = round(self.time - self.hari * MENIT_PER_HARI, 3)
            self.rekaman["peristiwa"].append([menit, jenis, *isi])

    # ---------- pencatatan ----------
    def catat(self, pelanggan, apa, jumlah=1):
        if pelanggan.diukur:
            self.cacah[apa] += jumlah
            if apa in self.harian:
                self.harian[apa][pelanggan.hari - self.hari_pemanasan] += jumlah

    def catat_staf(self, kelompok, status, sejak):
        t1 = max(sejak, self.mulai_ukur)
        if self.time > t1:
            diam = status in ("menganggur", "siaga", "absen")
            self.menit_staf[kelompok][status] += (self.jam_toko.menit_buka(t1, self.time) if diam
                                                  else self.time - t1)

    def hasil(self) -> dict:
        c, n_hari = self.cacah, self.hari_ukur
        diminta = c["unit_diminta"] or np.nan
        rak_buka = self.jam_toko.lama * n_hari * len(self.rak)
        hilang = c["hilang_antrean"] + c["hilang_rak"]

        def rata(x):
            return float(np.mean(x)) if len(x) else np.nan

        def p95(x):
            return float(np.percentile(x, 95)) if len(x) else np.nan

        staf = {s: v / n_hari for s, v in self.menit_staf["serbaguna"].items()}
        tetap = self.menit_staf["tetap"]
        kpi = {
            "hilang_persen": 100 * hilang / diminta,
            "hilang_per_hari": hilang / n_hari,
            "hilang_antrean_per_hari": c["hilang_antrean"] / n_hari,
            "hilang_rak_per_hari": c["hilang_rak"] / n_hari,
            "tertunda_per_hari": c["unit_tertunda"] / n_hari,
            "terjual_per_hari": c["unit_terjual"] / n_hari,
            "tunggu_sibuk": rata(self.tunggu_sibuk),
            "tunggu_sibuk_p95": p95(self.tunggu_sibuk),
            "tunggu_normal": rata(self.tunggu_normal),
            "kosong_semu": 100 * self.menit_kosong["semu"] / rak_buka,
            "kosong_nyata": 100 * self.menit_kosong["nyata"] / rak_buka,
            "staf_kasir": staf["melayani"] + staf["siaga"] + staf["pindah"],
            "staf_rak": staf["rak"],
            "staf_terima": staf["terima"],
            "staf_menganggur": staf["menganggur"],
            "tetap_rak": (tetap["rak"] + tetap["terima"]) / n_hari,
            "pelanggan_per_hari": c["pelanggan"] / n_hari,
            "pergi_per_hari": c["pelanggan_pergi"] / n_hari,
        }
        per_jam = [{"jam": j, "kedatangan": self.jam_datang[j] / n_hari,
                    "tunggu": self.jam_tunggu[j] / self.jam_layan[j] if self.jam_layan[j] else np.nan,
                    "antrean": self.jam_antrean[j] / (60 * n_hari)}
                   for j in range(int(self.p.jam_buka), int(np.ceil(self.p.jam_tutup)))]
        per_hari = [{"hari": h + 1, "diminta": self.harian["unit_diminta"][h],
                     "hilang_antrean": self.harian["hilang_antrean"][h],
                     "hilang_rak": self.harian["hilang_rak"][h]} for h in range(n_hari)]
        return {"kpi": kpi, "per_jam": per_jam, "per_hari": per_hari}
