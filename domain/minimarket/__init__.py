from domain.minimarket.logika import Logika
from domain.minimarket.model import ModelMinimarket
from domain.minimarket.parameter import Kebijakan, Kejadian, Parameter
from inti.skenario import Domain

# kunci: (label, satuan, arah yang baik)
KPI = {
    "hilang_persen": ("Penjualan hilang", "% permintaan", "turun"),
    "hilang_per_hari": ("Penjualan hilang per hari", "unit", "turun"),
    "hilang_antrean_per_hari": ("Hilang karena antrean", "unit/hari", "turun"),
    "hilang_rak_per_hari": ("Hilang karena rak kosong", "unit/hari", "turun"),
    "tertunda_per_hari": ("Pembelian tertunda", "unit/hari", "turun"),
    "terjual_per_hari": ("Terjual", "unit/hari", "naik"),
    "tunggu_sibuk": ("Tunggu rata-rata, jam sibuk", "menit", "turun"),
    "tunggu_sibuk_p95": ("Tunggu persentil 95, jam sibuk", "menit", "turun"),
    "tunggu_normal": ("Tunggu rata-rata, jam normal", "menit", "turun"),
    "kosong_semu": ("Rak kosong semu (gudang berisi)", "% waktu buka", "turun"),
    "kosong_nyata": ("Rak kosong nyata (gudang kosong)", "% waktu buka", "turun"),
    "staf_kasir": ("Staf serbaguna di kasir", "menit/hari", "-"),
    "staf_rak": ("Staf serbaguna mengisi rak", "menit/hari", "-"),
    "staf_terima": ("Staf serbaguna menerima barang", "menit/hari", "-"),
    "staf_menganggur": ("Staf serbaguna menganggur", "menit/hari", "-"),
    "tetap_rak": ("Staf tetap membantu rak", "menit/hari", "-"),
    "pelanggan_per_hari": ("Pelanggan datang", "orang/hari", "-"),
    "pergi_per_hari": ("Pelanggan pergi karena antrean", "orang/hari", "turun"),
}

DOMAIN = Domain("minimarket", Parameter, Kebijakan, Kejadian, ModelMinimarket, KPI, Logika)
