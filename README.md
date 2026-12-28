# Simulasi berbasis agen

Model pertama: minimarket. Pertanyaannya, kapan staf serbaguna sebaiknya pindah dari mengisi rak ke kasir. Rancangan, asal angka, dan keterbatasannya ada di [DESAIN.md](DESAIN.md).

**Model belum dikalibrasi.** Hasilnya menunjukkan perilaku model, bukan rekomendasi untuk toko nyata.

## Menjalankan

Semua perintah dijalankan dari folder ini dan membutuhkan [uv](https://docs.astral.sh/uv/).

Panel interaktif:

```bash
uv run streamlit run tampilan/app.py
```

Tab **Animasi** memutar satu hari dari model yang sama dengan statistiknya: pelanggan, staf, isi rak, dan antrean. Tampilannya toko 3D dengan kamera yang bisa diputar, atau denah 2D. Dua skenario atau dua aturan bisa diputar berdampingan dengan pelanggan yang sama.

Tab **Logika agen** menampilkan keputusan pelanggan, staf, dan kepala toko sebagai aturan JIKA-MAKA, lengkap dengan berapa kali tiap aturan dipakai. Tekan **Ubah aturan** untuk mengganti syarat, aksi, dan urutannya. Aturan yang diubah ikut tersimpan bersama skenario. Panel **Keputusan agen** di bawah animasi menunjukkan aturan yang sedang dipakai dan alasannya.

Membandingkan skenario di terminal, yang pertama menjadi acuan:

```bash
uv run python jalankan.py S0_normal S1_ramai S3_staf_absen
```

Menguji beberapa nilai:

```bash
uv run python jalankan.py S1_ramai --rentang buka_kasir_kedua.ambang=2,3,4,6
```

Menjalankan uji:

```bash
uv run pytest -q
```

## Membuat skenario

Simpan dari panel, atau buat file baru di `skenario/`. Cukup tulis yang berbeda dari skenario dasarnya:

```yaml
versi_skema: 1
domain: minimarket
nama: Akhir pekan, rak kosong dulu
dasar: S0_normal
parameter:
  pengali_kedatangan: 1.6
  layanan_sibuk: {nilai: 1.1, sumber: data}
kebijakan:
  prioritas_staf: {aturan: rak_kritis_dulu}
kejadian:
  - {jenis: telat_kirim, hari: 10, mundur_hari: 2}
```

- Jam ditulis dalam tanda kutip, misalnya `"17:30"`.
- Daftar `kejadian` menggantikan seluruh kejadian di skenario dasar.
- `hari` dihitung dari hari pertama pengukuran, sesudah masa pemanasan.
- Nama parameter dan batas nilainya ada di `domain/minimarket/parameter.py`.

Hasil dari terminal tersimpan otomatis di `hasil/`, lengkap dengan skenario dan benih acaknya. Dari panel, tekan "Simpan hasil ke folder".

## Menambah domain

Buat folder di `domain/` yang berisi parameter, agen, dan model, lalu daftarkan di `domain/__init__.py`. Panel saat ini masih khusus minimarket.
