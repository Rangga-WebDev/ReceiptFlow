<!-- @format -->

# 🧾 ReceiptFlow

> Ubah foto struk belanja / invoice menjadi **spreadsheet otomatis** menggunakan OCR.

ReceiptFlow adalah aplikasi web berbasis Python (Streamlit) yang membaca foto struk
belanja, mengekstrak data penting (nama toko, tanggal, item, harga, pajak, diskon,
total), lalu menyimpannya ke **CSV**, **SQLite**, dan opsional **Google Sheets** —
lengkap dengan **dashboard analitik pengeluaran**.

---

## 📌 Problem Statement

Pencatatan pengeluaran masih banyak dilakukan **manual**: mengetik ulang setiap item
dari struk ke buku/Excel. Cara ini lambat, mudah salah, dan membosankan sehingga
sering tidak konsisten. Akibatnya, banyak orang dan UMKM tidak punya catatan
pengeluaran yang rapi.

## 💡 Solution

ReceiptFlow mengotomasi proses tersebut:

1. User **memfoto** struk belanja dengan HP.
2. Foto **di-upload** ke aplikasi.
3. Sistem **memperbaiki gambar** (preprocessing) lalu **membaca teks** dengan OCR.
4. Sistem **mengekstrak** item, harga, pajak, diskon, dan total secara otomatis.
5. User **mengecek & mengedit** hasil bila ada kesalahan OCR.
6. Data disimpan ke **CSV / SQLite / Google Sheet**.
7. **Dashboard** menampilkan grafik & ringkasan pengeluaran.

---

## 🛠️ Tech Stack

| Kategori        | Teknologi                                   |
| --------------- | ------------------------------------------- |
| Bahasa          | **Python 3.10+**                            |
| Web / Dashboard | **Streamlit**                               |
| Computer Vision | **OpenCV**                                  |
| OCR             | **Tesseract** via **pytesseract**           |
| Data Processing | **pandas**, **numpy**                       |
| Database        | **SQLite**                                  |
| Spreadsheet     | **CSV**, **Google Sheets** (gspread)        |
| Visualisasi     | **Plotly**, **Matplotlib**, Streamlit chart |
| Konfigurasi     | **python-dotenv**                           |
| Logging         | modul **logging** standar (file + console)  |
| Testing         | **pytest**                                  |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A[📷 Upload Foto Struk] --> B[ImagePreprocessor<br/>OpenCV]
    B --> C[OCREngine<br/>Tesseract]
    C --> D[ReceiptParser<br/>regex + rule-based]
    D --> E[ExpenseCategorizer]
    E --> F[ReceiptValidator]
    F --> G{🧑 Review & Edit User}
    G --> H[(CSV)]
    G --> I[(SQLite)]
    G --> J[(Google Sheet)]
    H --> K[ExpenseAnalytics]
    I --> K
    K --> L[📈 Streamlit Dashboard]
```

Seluruh alur dikoordinasikan oleh `ReceiptService` (service layer):

```
image preprocessing → OCR → parsing → categorization → validation → storage → analytics
```

---

## 📂 Folder Structure

```
receiptflow/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── pyproject.toml
├── app.py                      # Aplikasi Streamlit (UI utama)
│
├── data/
│   ├── raw/                    # Foto struk asli
│   ├── processed/              # Gambar hasil preprocessing
│   ├── exports/                # receipts.csv
│   └── database/               # receiptflow.db (SQLite)
│
├── credentials/                # google_service_account.json (tidak di-commit)
├── logs/                       # app.log
├── notebooks/                  # ocr_experiment.ipynb
│
├── src/receiptflow/
│   ├── config.py               # Konfigurasi dari .env
│   ├── schemas.py              # ReceiptItem & ReceiptData
│   ├── core/
│   │   ├── image_preprocessor.py
│   │   ├── ocr_engine.py
│   │   ├── receipt_parser.py
│   │   ├── categorizer.py
│   │   ├── validator.py
│   │   └── analytics.py
│   ├── storage/
│   │   ├── csv_storage.py
│   │   ├── sqlite_storage.py
│   │   └── google_sheet_storage.py
│   ├── services/
│   │   └── receipt_service.py
│   └── utils/
│       ├── file_utils.py
│       ├── money_utils.py
│       └── logger.py
│
└── tests/
    ├── test_parser.py
    ├── test_categorizer.py
    └── test_money_utils.py
```

---

## ✨ Features

**Scan & Proses**

- Upload foto struk (jpg, jpeg, png) + preview
- Tombol **Proses OCR** (preprocessing + OCR otomatis)
- Tampilan **hasil OCR mentah**
- Ekstraksi: nama toko, tanggal, item, harga, qty, kategori, subtotal, pajak, diskon, total
- **Tabel item yang bisa diedit** langsung oleh user
- Simpan ke **CSV**, **SQLite**, dan **Sync ke Google Sheet**

**Dashboard Analytics**

- Ringkasan: total pengeluaran, total item, rata-rata harga item, jumlah transaksi
- Grafik **pengeluaran bulanan**
- Grafik **pengeluaran per kategori**
- Tabel **Top 10 item** pengeluaran
- Ringkasan **pengeluaran per toko**
- **Filter** berdasarkan bulan & kategori
- **Download CSV**

**Riwayat Transaksi**

- Tabel seluruh transaksi (dari CSV atau SQLite)
- Download CSV

---

## ⚙️ Installation

### 1. Clone & masuk folder project

```bash
git clone <repo-url>
cd receiptflow
```

### 2. Buat virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Tesseract OCR

Tesseract adalah **program terpisah** (bukan paket pip) yang harus diinstal di sistem.

- **Windows:** unduh installer dari
  [UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki),
  lalu install (default: `C:\Program Files\Tesseract-OCR\`).
- **macOS:** `brew install tesseract`
- **Linux (Debian/Ubuntu):** `sudo apt install tesseract-ocr`
- (Opsional bahasa Indonesia) tambahkan paket `tesseract-ocr-ind`.

### 5. Pastikan Tesseract masuk PATH

Verifikasi:

```bash
tesseract --version
```

Jika perintah di atas tidak dikenali (umumnya di Windows), set path-nya pada `.env`:

```env
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

### 6. Siapkan file `.env`

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

---

## ▶️ How to Run

```bash
streamlit run app.py
```

Aplikasi terbuka otomatis di browser pada `http://localhost:8501`.

Menjalankan test:

```bash
pytest
```

---

## 🧑‍💻 How to Use

1. User **memfoto** struk belanja menggunakan HP.
2. Buka aplikasi **ReceiptFlow**.
3. **Upload** foto struk.
4. Klik **"Proses OCR"**.
5. Sistem **memperbaiki gambar** (grayscale, denoise, threshold, deskew).
6. Sistem **membaca teks** dengan OCR.
7. Sistem **mengekstrak** item dan harga.
8. User **mengecek** hasil ekstraksi.
9. User **mengedit** bila ada kesalahan.
10. User **menyimpan** data ke CSV / SQLite / Google Sheet.
11. User **melihat grafik** pengeluaran di dashboard.

---

## 🔗 Google Sheets Setup (Opsional)

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat **Project**.
2. Aktifkan **Google Sheets API** dan **Google Drive API**.
3. Buat **Service Account** → **Keys → Add Key → JSON**.
4. Simpan file JSON sebagai `credentials/google_service_account.json`.
5. Salin `client_email` dari file JSON.
6. Buat Google Spreadsheet (mis. "ReceiptFlow Data") lalu **share** ke `client_email`
   tersebut dengan akses **Editor**.
7. Set `GOOGLE_SHEET_NAME` di `.env` agar sesuai nama spreadsheet.

Detail lengkap ada di docstring `src/receiptflow/storage/google_sheet_storage.py`.

---

## 🖼️ Screenshots

> _Placeholder — tambahkan screenshot setelah menjalankan aplikasi._

| Scan & Proses              | Dashboard                       |
| -------------------------- | ------------------------------- |
| `docs/screenshot_scan.png` | `docs/screenshot_dashboard.png` |

---

## ⚠️ Catatan Kelemahan Sistem

- Akurasi **OCR menurun** bila foto **buram**, gelap, atau resolusi rendah.
- **Format struk berbeda-beda** antar toko sehingga rule parsing tidak selalu sempurna.
- **Struk miring** dapat menurunkan akurasi (sebagian dibantu fitur deskew).
- Item dan harga **tidak selalu berada di satu baris**, menyulitkan ekstraksi.
- Karena itu, **validasi manual** oleh user tetap diperlukan sebelum menyimpan.

---

## 🚀 Roadmap

- [ ] Upload **banyak struk** sekaligus (batch)
- [ ] Export laporan **PDF**
- [ ] Mode **vision model** (LLM multimodal) untuk ekstraksi JSON lebih akurat
- [ ] **Confidence score** OCR per kata
- [ ] Deteksi **nama toko** & **tanggal** multi-format lebih akurat
- [ ] **Deployment** ke Streamlit Cloud
- [ ] **Login** & multi-user expense tracking
- [ ] **Mobile-friendly** UI

---

## 💼 Business Potential

Project ini dapat dikembangkan menjadi:

- Aplikasi **pencatat pengeluaran pribadi**
- Sistem **arsip invoice UMKM**
- Tools **pembukuan warung**
- Aplikasi **laporan belanja organisasi**
- Sistem **digitalisasi nota toko**
- **Fitur tambahan** pada aplikasi finance tracker

---

## 🎯 Portfolio Value

Project ini menunjukkan kemampuan dalam:

- **Computer Vision** (OpenCV preprocessing)
- **OCR** (Tesseract / pytesseract)
- **Data Extraction** (regex + rule-based parsing)
- **Data Cleaning** (normalisasi nominal, kesalahan OCR)
- **Arsitektur Python modular** (core / storage / services / utils)
- **Dashboard Development** (Streamlit + Plotly)
- **API Integration** (Google Sheets API)
- **Spreadsheet Automation** (CSV + Sheets)
- **Data Visualization**
- **Practical Problem Solving**

---

## 📄 License

Dirilis di bawah lisensi **MIT**. Lihat berkas [LICENSE](LICENSE).
