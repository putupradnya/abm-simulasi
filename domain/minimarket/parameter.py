from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator

from inti.skenario import Ketat

JUMLAH_KATEGORI = 12


def _jam(x):
    if isinstance(x, str):
        try:
            jam, menit = x.split(":")
            if not 0 <= int(menit) < 60:
                raise ValueError
            return int(jam) + int(menit) / 60
        except ValueError:
            raise ValueError('tulis jam seperti "17:30"') from None
    if isinstance(x, (int, float)) and x > 24:
        raise ValueError('jam melebihi 24, tulis dalam tanda kutip seperti "17:30"')
    return x


Jam = Annotated[float, BeforeValidator(_jam), Field(ge=0, le=24)]


def P(judul: str, satuan: str, kelompok: str, **batas):
    return Field(title=judul, json_schema_extra={"satuan": satuan, "kelompok": kelompok}, **batas)


class Parameter(Ketat):
    pengali_kedatangan: float = P("Pengali kedatangan", "x", "Pelanggan", ge=0, le=5)
    jarak_kedatangan_normal: float = P("Jarak kedatangan, jam normal", "menit", "Pelanggan", ge=0.3, le=10)
    jarak_kedatangan_sibuk: float = P("Jarak kedatangan, jam sibuk", "menit", "Pelanggan", ge=0.3, le=10)
    kategori_per_pelanggan: float = P("Kategori per pelanggan", "rata-rata", "Pelanggan", ge=1, le=12)
    waktu_belanja_per_kategori: float = P("Waktu belanja per kategori", "menit", "Pelanggan", ge=0, le=15)
    ambang_antrean_pergi: int = P("Antrean saat pelanggan mulai pergi", "orang", "Pelanggan", ge=1, le=30)
    kenaikan_peluang_pergi: float = P("Kenaikan peluang pergi per orang di atas ambang", "0-1", "Pelanggan", ge=0, le=1)
    respons_ganti: float = P("Rak kosong: ganti barang", "%", "Pelanggan", ge=0, le=100)
    respons_pindah: float = P("Rak kosong: beli di toko lain", "%", "Pelanggan", ge=0, le=100)
    respons_tunda: float = P("Rak kosong: tunda", "%", "Pelanggan", ge=0, le=100)
    respons_batal: float = P("Rak kosong: batal", "%", "Pelanggan", ge=0, le=100)

    staf_tetap: int = P("Staf tetap di kasir", "orang", "Staf", ge=1, le=4)
    staf_serbaguna: int = P("Staf serbaguna", "orang", "Staf", ge=0, le=4)
    layanan_normal: float = P("Waktu layanan kasir, jam normal", "menit", "Staf", ge=0.2, le=10)
    layanan_sibuk: float = P("Waktu layanan kasir, jam sibuk", "menit", "Staf", ge=0.2, le=10)
    waktu_pindah: float = P("Waktu pindah tugas", "menit", "Staf", ge=0, le=5)
    waktu_isi_rak: float = P("Waktu isi ulang satu kategori", "menit", "Staf", ge=1, le=60)
    waktu_terima: float = P("Waktu terima satu kiriman", "menit", "Staf", ge=0, le=240)

    hitung_stok: bool = P("Hitung stok (matikan untuk uji antrean saja)", "", "Stok")
    kapasitas_rak: int = P("Kapasitas rak per kategori", "unit", "Stok", ge=5, le=500)
    ambang_isi_rak: float = P("Rak diisi ulang saat tersisa", "bagian kapasitas", "Stok", ge=0, le=0.95)
    titik_pesan: int = P("Titik pesan per kategori", "unit", "Stok", ge=0, le=5000)
    jumlah_pesan: int = P("Jumlah pesan per kategori", "unit", "Stok", ge=0, le=5000)
    lama_kirim: int = P("Lama kirim", "hari", "Stok", ge=1, le=14)
    jam_kirim: Jam = P("Jam kiriman datang", "jam", "Stok")

    jam_buka: Jam = P("Jam buka", "jam", "Waktu")
    jam_tutup: Jam = P("Jam tutup", "jam", "Waktu")
    jam_sibuk_mulai: Jam = P("Jam sibuk mulai", "jam", "Waktu")
    jam_sibuk_selesai: Jam = P("Jam sibuk selesai", "jam", "Waktu")

    @model_validator(mode="after")
    def _selaras(self):
        total = self.respons_ganti + self.respons_pindah + self.respons_tunda + self.respons_batal
        if abs(total - 100) > 0.01:
            raise ValueError(f"total empat respons rak kosong harus 100%, sekarang {total:g}%")
        if self.jam_buka >= self.jam_tutup:
            raise ValueError("jam_buka harus sebelum jam_tutup")
        if not self.jam_buka <= self.jam_sibuk_mulai <= self.jam_sibuk_selesai <= self.jam_tutup:
            raise ValueError("jam sibuk harus berada di dalam jam buka")
        if not self.jam_buka <= self.jam_kirim < self.jam_tutup:
            raise ValueError("jam_kirim harus berada di dalam jam buka")
        return self


class TidakPernah(Ketat):
    aturan: Literal["tidak_pernah"]


class PanjangAntrean(Ketat):
    aturan: Literal["panjang_antrean"]
    ambang: int = Field(ge=1, le=30)


class JadwalJam(Ketat):
    aturan: Literal["jadwal_jam"]
    mulai: Jam
    selesai: Jam
    jumlah: int = Field(1, ge=1, le=4)


class PesanUlang(Ketat):
    aturan: Literal["titik_pesan", "rutin_harian"]


class PrioritasStaf(Ketat):
    aturan: Literal["kasir_dulu", "rak_dulu", "rak_kritis_dulu"]


class BantuanStafTetap(Ketat):
    aturan: Literal["tidak_pernah", "saat_rak_kosong", "saat_sepi"]


class Kebijakan(Ketat):
    buka_kasir_kedua: Annotated[TidakPernah | PanjangAntrean | JadwalJam, Field(discriminator="aturan")]
    pesan_ulang: PesanUlang
    prioritas_staf: PrioritasStaf
    bantuan_staf_tetap: BantuanStafTetap


class LonjakanPelanggan(Ketat):
    """hari kosong berarti setiap hari."""
    jenis: Literal["lonjakan_pelanggan"]
    hari: int | None = Field(None, ge=1)
    mulai: Jam
    selesai: Jam
    faktor: float = Field(ge=0, le=10)


class TelatKirim(Ketat):
    """Kiriman yang jatuh tempo pada hari itu mundur."""
    jenis: Literal["telat_kirim"]
    hari: int = Field(ge=1)
    mundur_hari: int = Field(ge=1, le=14)


class StafAbsen(Ketat):
    jenis: Literal["staf_absen"]
    hari: int = Field(ge=1)
    lama_hari: int = Field(1, ge=1, le=30)
    jumlah: int = Field(1, ge=1, le=4)


Kejadian = list[Annotated[LonjakanPelanggan | TelatKirim | StafAbsen, Field(discriminator="jenis")]]
