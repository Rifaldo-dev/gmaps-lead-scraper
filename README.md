# Google Maps Lead Scraper (Python CLI)

Tool CLI sederhana untuk mengambil data prospek bisnis (leads) langsung dari Google Maps:
- **Nama Bisnis**
- **Kategori**
- **Rating & Jumlah Ulasan**
- **Nomor Telepon**
- **Alamat Lengkap**
- **Website**
- **Email** (opsional, diekstrak otomatis dari website bisnis)
- **URL Google Maps**

Hasil otomatis disimpan ke format **Excel (`.xlsx`)** atau **CSV (`.csv`)**.

---

## Persiapan & Instalasi

1. Pastikan **Python 3.10+** sudah terinstal di komputer Anda.
2. Buka terminal di folder ini (`scrap`), lalu instal library yang dibutuhkan:

```bash
pip install -r requirements.txt
```

3. Instal browser Chromium untuk Playwright (cukup sekali saja):

```bash
playwright install chromium
```

---

## Cara Penggunaan

### 1. Scraping dasar (simpan ke Excel)
```bash
python scraper.py -q "Klinik Gigi Jakarta Selatan" -n 20 -o output/klinik_gigi.xlsx
```

### 2. Scraping + ekstrak Email dari website bisnis
Tambahkan flag `--email`:
```bash
python scraper.py -q "Digital Agency Bandung" -n 30 --email -o output/agency_bandung.xlsx
```

### 3. Simpan ke CSV & lihat proses browser
```bash
python scraper.py -q "Cafe Surabaya" -n 15 -o output/cafe.csv --show-browser
```

---

## Daftar Argumen

| Argumen | Keterangan | Default |
| :--- | :--- | :--- |
| `-q`, `--query` | Kata kunci pencarian Google Maps *(wajib)* | - |
| `-n`, `--max-results` | Jumlah maksimal bisnis yang diambil | `20` |
| `-o`, `--output` | Lokasi & format file hasil (`.xlsx` / `.csv`) | `output/leads.xlsx` |
| `--email` | Ekstrak email dari website bisnis | `False` |
| `--show-browser` | Tampilkan jendela browser saat berjalan | `False` (headless) |

---

## Lokasi Penyimpanan Data

- Secara default, hasil scraping akan disimpan di folder `output/leads.xlsx` (folder `output/` akan dibuat otomatis).
- Anda dapat mengganti nama, lokasi, maupun format file (`.xlsx` atau `.csv`) menggunakan parameter `-o` / `--output`.

---

## Contoh Hasil Output

![Preview Terminal](assets/preview.webp)

Berikut contoh tampilan data hasil scraping yang tersimpan (sebagian data disamarkan):

| name | category | rating | reviews | phone | website | email | address |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| TANAM Gigi Pakubuwono | Klinik Gigi | 4,6 | 128 | 0852-1007-XXXX | https://tanam\*\*\*.com | info@tanam\*\*\*.com | Jl. Pakubuwono VI No. XX, Jakarta Selatan |
| Shan Dental Care Condet | Dokter Gigi | 5,0 | 84 | 0819-3231-XXXX | https://shandental\*\*\*.id | cs@shandental\*\*\*.id | Jl. Raya Condet No. XX, Jakarta Timur |
| FDC Dental Clinic Fatmawati | Klinik Gigi | 4,9 | 310 | 0811-1220-XXXX | https://fdcdental\*\*\*.co.id | hello@fdcdental\*\*\*.co.id | Jl. RS. Fatmawati Raya No. XX, Jakarta Selatan |

