# Desain Model Simulasi Berbasis Agen

Versi 0.3, 20 Desember 2026. Status: tahap 1-4 sudah dibuat, belum dikalibrasi. Cara menjalankan ada di README.md.
Domain pertama: minimarket. Port dan manufaktur menyusul dengan struktur yang sama.

## 1. Pertanyaan yang dijawab

> Kapan staf serbaguna sebaiknya pindah dari mengisi rak ke kasir, supaya total penjualan yang hilang paling kecil?

Penjualan bisa hilang lewat dua jalur yang berebut staf yang sama:

1. **Antrean panjang:** pelanggan batal membeli.
2. **Rak kosong:** barang ada di gudang, tetapi belum sempat dipindahkan ke rak.

Menambah orang di kasir memperbaiki jalur 1 dan memperburuk jalur 2. Tarik-menarik ini adalah inti model.

**Di luar cakupan versi 1:** gerak 2D rinci, persaingan antar toko, pencurian, harga dinamis, agen berbasis LLM.

## 2. Agen dan objek

| Agen | Keadaan | Keputusan |
|---|---|---|
| Pelanggan | Daftar belanja, batas antrean, posisi zona | Ganti, tunda, atau batal saat barang kosong; ikut antre atau pergi |
| Staf tetap | Tugas saat ini, lokasi | Membantu rak saat kasir sepi, kembali begitu ada yang antre |
| Staf serbaguna | Tugas saat ini, lokasi | Mengerjakan tugas sesuai prioritas |
| Kepala toko | Melihat antrean dan stok | Membuka kasir kedua, memesan barang |

| Objek | Isi |
|---|---|
| Kategori barang | 12 kategori (bukan per SKU), masing-masing punya stok rak dan stok gudang |
| Toko | Urutan zona rak, lalu kasir. Versi 1 memakai waktu per zona, bukan denah |
| Kiriman | Jadwal datang, isi pesanan |

## 3. Alur proses

Waktu berjalan berdasarkan kejadian, dalam satuan menit. Toko buka 07.00-22.00.

1. Pelanggan datang. Laju kedatangan berubah per jam.
2. Pelanggan mengunjungi zona sesuai daftar belanja dan mengambil barang dari **stok rak**.
3. Jika rak kosong, pelanggan memilih satu respons (lihat bagian 5).
4. Di kasir, pelanggan melihat panjang antrean, lalu ikut antre atau pergi.
5. Kepala toko memeriksa aturan kasir setiap kali antrean berubah.
6. Staf serbaguna mengerjakan tugas: kasir, isi rak, atau terima barang. Staf tetap ikut membantu saat kasir sepi, sesuai K4.
7. Saat tutup, kepala toko memeriksa stok dan memesan. Kiriman datang sesuai jadwal.

Lama simulasi: 7 hari pemanasan (tidak dihitung), lalu 28 hari pengukuran. Ini nilai awal dan perlu diuji setelah model jadi.

## 4. Aturan keputusan (bisa diganti pengguna)

| Kebijakan | Pilihan | Default |
|---|---|---|
| K1. Buka kasir kedua | `tidak_pernah`, `panjang_antrean`, `jadwal_jam` | `panjang_antrean`, ambang 4 |
| K2. Pesan ulang | `titik_pesan`, `rutin_harian` | `titik_pesan` |
| K3. Prioritas staf serbaguna | `kasir_dulu`, `rak_dulu`, `rak_kritis_dulu` | `kasir_dulu` |
| K4. Bantuan staf tetap | `tidak_pernah`, `saat_rak_kosong`, `saat_sepi` | `saat_sepi` |

Kasir kedua ditutup saat antrean kosong. `rutin_harian` memesan setiap malam sampai stok kembali ke titik pesan. `rak_kritis_dulu` berarti staf menolak pindah jika ada rak yang sudah kosong.

### Logika agen sebagai aturan

Setiap keputusan agen ditulis sebagai daftar aturan JIKA-MAKA (`domain/minimarket/logika.py`), bukan di dalam kode agen. Aturan diperiksa dari atas. Yang pertama cocok dan bisa dilakukan akan dipakai. Kebijakan K1-K4 dan parameter respons pelanggan diterjemahkan menjadi aturan bawaan.

| Bagian `logika` | Keputusan | Menggantikan |
|---|---|---|
| `pelanggan_rak` | Respons saat rak kosong | `respons_*` |
| `pelanggan_antrean` | Pergi atau ikut mengantre | `ambang_antrean_pergi`, `kenaikan_peluang_pergi` |
| `staf_tetap` | Pilihan kerja staf tetap | K4 |
| `staf_serbaguna` | Pilihan kerja staf serbaguna | K1 dan K3 |
| `urutan_tugas` | Tugas rak yang didahulukan | urutan tetap sebelumnya |
| `pesanan` | Pesanan saat toko tutup | K2 dan `titik_pesan` |

Contoh di file skenario, hanya bagian yang diubah yang ditulis:

```yaml
logika:
  staf_serbaguna:
  - {jika: [{ukuran: antrean, banding: ">=", nilai: 1}], maka: layani}
  - {jika: [{ukuran: antrean, banding: ">=", nilai: 2}], maka: ke_kasir}
  - {jika: [], maka: ke_rak}
  - {jika: [{ukuran: tugas, banding: ">=", nilai: 1}], maka: kerjakan}
```

Batas fisik tetap berada di kode: melayani dan berjalan tidak bisa dipotong, dan tiap aksi staf hanya bisa dilakukan di tempatnya. Staf meninjau aturannya saat ada kejadian (pelanggan mulai antre, selesai melayani, selesai bertugas, tiba di tempat, rak perlu diisi, kiriman datang, toko buka) dan pada jam yang disebut di aturan.

Aturan bawaan diuji terhadap 54 gabungan kebijakan yang dihitung dengan kode sebelum perubahan ini (`uji/acuan.json`). Hasilnya sama persis.

## 5. Parameter

Label sumber: **L** literatur, **A** asumsi, **D** data toko (belum ada).

| # | Parameter | Nilai awal | Batas | Sumber |
|---|---|---|---|---|
| P1 | Jarak kedatangan, normal / sibuk (menit) | 1,827 / 1,207 | 0,3-10 | L [1] |
| P2 | Waktu layanan kasir, normal / sibuk (menit) | 0,752 / 0,871 | 0,2-10 | L [1] |
| P3 | Jam sibuk | 17.00-20.00 | dalam jam buka | A, [1] mengamati sekitar 18.00 |
| P4 | Staf tetap / serbaguna | 1 / 1 | 1-4 / 0-4 | A |
| P5 | Jumlah kategori per pelanggan | rata-rata 3 | 1-12 | A |
| P6 | Waktu pindah tugas (menit) | 0,5 | 0-5 | A |
| P7 | Waktu isi ulang satu kategori (menit) | 8 | 1-60 | A |
| P8 | Kapasitas rak per kategori (unit) | 40 | 5-500 | A |
| P9 | Respons rak kosong: ganti / pindah toko / tunda / batal | 45 / 31 / 15 / 9 % | total 100% | L [2] |
| P10 | Antrean saat pelanggan mulai pergi (orang) / kenaikan peluang pergi per orang | 7 / 0,0125 | 1-30 / 0-1 | L [3], konteks berbeda |
| P11 | Titik pesan / jumlah pesan per kategori (unit) | 300 / 300 | 0-5000 | A, sekitar 2 hari permintaan |
| P12 | Lama kirim (hari) / jam datang | 1 / 10.00 | 1-14 / dalam jam buka | A |
| P13 | Pengali kedatangan | 1,0 | 0-5 | A, dipakai skenario ramai |
| P14 | Waktu belanja per kategori (menit) | 1 | 0-15 | A |
| P15 | Rak diisi ulang saat tersisa (bagian kapasitas) | 0,25 | 0-0,95 | A |
| P16 | Waktu terima satu kiriman (menit) | 30 | 0-240 | A |

Catatan penting:

- **P2 sangat berbeda antar toko.** Studi lain di Indomaret Darmo Surabaya [4] mencatat rata-rata 4,788 menit, sekitar 5,5-6,4 kali lipat studi [1]. Dengan jarak kedatangan 1,33 menit, beban di sana setara 3,6 kasir penuh. P2 wajib diukur di toko sasaran.
- **P9:** tabel rangkuman di [2] untuk Gruen dkk. (2002) memberi 45 / 31 / 15 / 6, total 97%. Sisa 3% saya masukkan ke "batal". Angkanya global, bukan Indonesia.
- **P10, kenaikan peluang:** 0,0125 membuat sekitar 10% pelanggan pergi pada antrean 15 orang, setara penurunan pembelian di [3].
- **P10, ambang:** di [3], efek antrean pada pembelian kecil saat antrean pendek dan baru menurun tajam di atas sekitar 7 orang. Datanya dari konter deli supermarket, bukan kasir. Pelanggan menilai **panjang antrean**, bukan perkiraan waktu tunggu, jadi aturan model memakai panjang antrean.

## 6. Skenario

Skenario dasar memuat semua nilai. Skenario lain hanya menulis perbedaannya.

| Kode | Skenario | Yang berubah |
|---|---|---|
| S0 | Normal | - |
| S1 | Ramai gajian | Kedatangan x1,4 |
| S2 | Telat kirim | Kiriman mundur 1 hari |
| S3 | Staf absen | Staf serbaguna 0 selama 1 hari |
| S4 | Ramai + telat kirim | S1 + S2 |

```yaml
versi_skema: 1
domain: minimarket
nama: Ramai gajian, rak kritis diutamakan
dasar: S0_normal
parameter:
  pengali_kedatangan: {nilai: 1.4, sumber: asumsi}
kebijakan:
  buka_kasir_kedua: {aturan: panjang_antrean, ambang: 4}
  prioritas_staf: {aturan: rak_kritis_dulu}
kejadian:
  - {jenis: telat_kirim, hari: 10, mundur_hari: 1}
eksperimen:
  ulangan: 50
  benih: 2026
  uji_rentang: {buka_kasir_kedua.ambang: [2, 3, 4, 6]}
```

Aturan sistem:

- Nilai di luar batas ditolak dengan pesan yang menyebut parameternya.
- Nama parameter yang tidak dikenal juga ditolak, supaya salah ketik tidak lolos diam-diam.
- Setiap hasil menyimpan salinan skenario, benih acak, dan versi model.
- Parameter hasil kalibrasi terkunci. Membukanya memunculkan tanda "di luar kondisi tervalidasi".

## 7. Keluaran

| KPI | Definisi |
|---|---|
| **Penjualan hilang (utama)** | Unit batal karena antrean + unit batal karena rak kosong |
| Waktu tunggu | Rata-rata dan persentil 95, dipisah jam sibuk dan normal |
| Rak kosong semu | Persen waktu rak kosong padahal gudang berisi |
| Rak kosong nyata | Persen waktu rak dan gudang sama-sama kosong |
| Beban staf | Menit di kasir, mengisi rak, menganggur |

Semua KPI ditampilkan dengan selang kepercayaan 95%.

Animasi memutar rekaman kejadian satu hari dari model yang sama. Waktu setiap kejadian berasal dari model. Letak rak, jalur berjalan, jenis barang, dan rupa orang hanya untuk tampilan dan tidak memengaruhi hasil. Tampilan 3D memakai WebGL2 bawaan browser (`tampilan/toko3d.js`), tanpa pustaka luar. Jika WebGL2 tidak tersedia, panel memakai denah 2D.

## 8. Uji kewajaran awal

Hitungan kecil untuk bagian **antrean saja** (tanpa stok dan tanpa pelanggan pergi), 200 ulangan, memakai P1, P2, P6 dan distribusi eksponensial. Angka adalah rata-rata tunggu di jam sibuk dalam menit; dalam kurung, menit staf serbaguna yang tersita dari rak per hari.

| Ambang buka kasir kedua | Normal | Ramai x1,4 | Ramai x1,8 |
|---|---|---|---|
| Tidak pernah | 2,26 (0) | 9,58 (0) | 31,62 (0) |
| 2 orang | 0,44 (107) | 0,61 (207) | 0,97 (319) |
| 3 orang | 0,63 (59) | 0,81 (139) | 1,15 (242) |
| 4 orang | 0,81 (36) | 1,02 (100) | 1,38 (194) |
| 6 orang | 1,17 (16) | 1,51 (60) | 1,86 (141) |

Artinya untuk desain:

- **Tarik-menariknya nyata.** Pada kondisi normal, ambang 2 menghemat sekitar 0,4 menit tunggu dibanding ambang 4, tetapi menyita waktu rak tiga kali lipat.
- **Titik kritis ada di sekitar x1,4.** Di situ satu kasir sudah terbebani penuh, jadi rentang uji sebaiknya x1,0 sampai x1,8.
- **Hitungannya cocok dengan teori.** Tanpa kasir kedua, hasil 2,26 menit sama dengan rumus M/M/1 untuk beban 72%.
- **50 ulangan cukup untuk awal.** Selang kepercayaan sekitar 5% dari rata-rata. Memakai pola acak yang sama antar skenario mempersempit selang selisih sekitar 2,6 kali.

- **Beban rak ikut masuk akal.** Dengan P5, P7, dan P8, permintaan sekitar 136 unit per kategori per hari. Selama 3 jam sibuk, isi ulang butuh kira-kira 90 menit pada kondisi normal dan 125 menit pada x1,4, dari 180 menit yang tersedia. Ditambah tugas kasir, staf mulai kewalahan di sekitar x1,4. Ini hitungan kasar, bukan hasil simulasi.

Ambang terbaik belum bisa disimpulkan, karena kerugian akibat rak kosong belum dihitung.

### Hasil model lengkap

Versi model 0.2.0, ambang kasir kedua 4, 20 ulangan, 28 hari, staf tetap membantu saat sepi:

| Prioritas staf serbaguna | Penjualan hilang x1,4 | Tunggu x1,4 | Penjualan hilang x1,8 | Tunggu x1,8 |
|---|---|---|---|---|
| Kasir dulu | 1,0% | 1,2 menit | 6,3% | 1,4 menit |
| Rak yang sudah kosong dulu | 0,5% | 2,0 menit | 3,2% | 7,0 menit |
| Rak dulu | 0,7% | 4,6 menit | 3,7% | 11,4 menit |

- "Rak yang sudah kosong dulu" paling sedikit kehilangan penjualan, dengan tunggu lebih lama daripada "kasir dulu".
- Urutan pertama itu bertahan saat kenaikan peluang pergi (P10) diuji pada 0,0125, 0,1, dan 0,3. Posisi kedua dan ketiga bisa bertukar.
- Pada kondisi normal (x1,0) hampir tidak ada penjualan hilang, jadi pilihan kebijakan belum penting.

Pengaruh bantuan staf tetap (K4), prioritas "kasir dulu":

| Bantuan staf tetap | Hilang di hari staf serbaguna absen | Hilang x1,4 | Tunggu x1,4, jam sibuk / normal |
|---|---|---|---|
| Tidak pernah | 68% | 1,1% | 1,0 / 0,6 menit |
| Hanya jika ada rak kosong | 15% | 1,1% | 1,1 / 0,6 menit |
| Setiap kali kasir sepi | 13% | 1,0% | 1,2 / 0,7 menit |

Bantuan ini sangat berarti saat staf serbaguna tidak ada. Di hari biasa pengaruhnya kecil.

**Keterbatasan yang memengaruhi hasil:**

- Pelanggan yang menunggu lama tetap datang seperti biasa di hari berikutnya, jadi kerugian akibat antrean mungkin terlalu kecil.
- Semua kategori punya permintaan yang sama.
- S2 (telat kirim 1 hari) tidak berdampak karena stok awal cukup untuk sekitar dua hari.

## 9. Validasi

| Tahap | Cara | Lolos jika |
|---|---|---|
| Verifikasi | Matikan stok dan kasir kedua, bandingkan dengan rumus M/M/1 | Selisih di bawah 5%. **Lolos:** 2,28 ±0,02 terhadap 2,26 menit |
| Konservasi | Barang masuk = terjual + sisa; pelanggan masuk = keluar | Selisih nol. **Lolos** |
| Uji ekstrem | Tanpa pelanggan, tanpa stok, staf berlebih | Hasil sesuai logika. **Lolos** |
| Penilaian ahli | Kepala toko meninjau animasi dan aturan | Tidak ada keberatan mendasar |
| Data lapangan | Kalibrasi pada sebagian hari, uji pada hari lain | Tunggu dan transaksi per jam dalam 15% |
| Sensitivitas | Ubah P1-P16, urutkan pengaruhnya | Parameter asumsi yang dominan wajib diukur |

Batas 5% dan 15% adalah usulan. Sepakati sebelum melihat hasil.

**Data minimum dari satu toko:** jam masuk dan jam transaksi pelanggan, mulai dan selesai layanan kasir, panjang antrean tiap 5 menit, kondisi 12 rak tiap jam, dan jadwal kiriman. Ambil minimal 3 hari: hari kerja, akhir pekan, dan masa gajian.

## 10. Struktur teknis

```
abm-simulasi/
  inti/         waktu, antrean, angka acak, pembaca skenario, eksperimen, statistik
  domain/
    minimarket/ agen, logika (aturan JIKA-MAKA), batas parameter
  skenario/     file YAML
  tampilan/     panel, grafik, dan animasi denah toko
  uji/          verifikasi M/M/1, konservasi, uji ekstrem
```

Alat: Python dan Mesa 3.5.4 (perlu Python 3.12 ke atas). Mesa sudah punya penjadwalan kejadian dan kelas `Scenario`, jadi **SimPy tidak diperlukan**. Dokumentasi Mesa menyebut parameter `Scenario` tidak bisa diubah saat model berjalan, sehingga gangguan di tengah simulasi dibuat sebagai kejadian terjadwal.

Yang dipakai ulang oleh domain lain:

| Inti | Minimarket | Port | Manufaktur |
|---|---|---|---|
| Antrean + sumber daya | Kasir | Gate, crane | Mesin |
| Tugas + staf serbaguna | Rak atau kasir | Crane untuk kapal atau truk | Operator multi-skill |
| Persediaan dua tahap | Gudang ke rak | Yard ke truk | Buffer antar mesin |
| Aturan kebijakan | K1-K4 | Inspeksi, slot truk | Urutan order |

## 11. Tahap pengerjaan

1. Inti, antrean, dan uji M/M/1. **Selesai.**
2. Stok dua tahap, respons rak kosong, aturan K1-K4. **Selesai.**
3. Skenario YAML, S0-S4, ulangan, dan perbandingan. **Selesai.**
4. Panel interaktif dan animasi. **Selesai.**
5. Kalibrasi dengan data toko.
6. Domain port.

Sebelum tahap 5 selesai, hasil hanya menunjukkan perilaku model dan **tidak boleh dipakai sebagai rekomendasi untuk toko nyata**.

## 12. Keputusan yang masih terbuka

1. **Tujuan:** publikasi, alat konsultasi, atau produk? Default: alat konsultasi.
2. **Data:** adakah toko yang bisa diamati 3 hari? Default: pakai angka literatur dan asumsi.
3. **Satuan penjualan hilang:** unit atau rupiah? Default: unit, karena margin per kategori belum ada.

## Rujukan

1. Purba dkk. (2026), [Analisis Sistem Antrian di Indomaret Fresh Bitung](https://ojs.uph.edu/index.php/FaSTJST/article/view/10892), FaST JST. 107 pengamatan, satu toko.
2. Sampaio & Sampaio (2016), [Managerial response to stockouts: the effect of remedies on consumer behavior](https://www.redalyc.org/pdf/3967/396745201006.pdf), Production 26(1), Tabel 1.
3. Lu, Musalem, Olivares, Schilkrut (2013), [Measuring the Effect of Queues on Customer Purchases](https://pubsonline.informs.org/doi/10.1287/mnsc.1120.1686), Management Science 59(8). Angka dari [versi naskah 2011](https://business.columbia.edu/sites/default/files-efs/pubfiles/4642/deli_paper%200523_2011-%20post.pdf).
4. [Studi antrean Indomaret Darmo Surabaya](https://prosiding-senada.upnjatim.ac.id/index.php/senada/article/download/128/70) (2023), Prosiding SENADA. 104 pengunjung, satu hari.
5. Grimm dkk. (2020), [Protokol ODD](https://jasss.soc.surrey.ac.uk/23/2/7.html), JASSS 23(2). Acuan dokumentasi lengkap saat model jadi.
6. [Dokumentasi Mesa](https://mesa.readthedocs.io/stable/).
