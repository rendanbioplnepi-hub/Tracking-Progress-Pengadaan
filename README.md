# Website Tracking Progress Pengadaan Biomassa

Website (Streamlit) untuk memantau progress pengadaan dari TOR → RKS → proses pengadaan → kontrak.
Bisa dibuka dari banyak laptop sekaligus (pakai password), data tersimpan di database bersama
(Supabase, gratis), dan bisa diupdate **manual** (tabel/form) maupun dengan **upload Excel**.

## Isi folder

| File | Gunanya |
|---|---|
| `app.py` | Tampilan website (menu Ringkasan, Tracking, Per PIC, Hari Terkontrak, DRP vs Realisasi, Tambah/Ubah, Upload & Download, Riwayat) |
| `konfigurasi.py` | Daftar kolom, pilihan dropdown (PIC, metode, genco), tahapan pengadaan & target hari. **Ubah di sini kalau ada PIC baru.** |
| `db.py` | Simpan/baca data ke database |
| `sumber_excel.py` | Membaca Excel Monitoring RKS, Rencana Pengadaan, Rekap Kontrak, dan file hasil download |
| `olah.py` | Hitung status, % progress, hari pengerjaan |
| `kinerja.py` | Hitung hari terkontrak & % pencapaian per semester. **Ubah di sini kalau cut off / target berubah.** |
| `drp.py` | Membaca DRP (PDF/Excel) & membandingkan DRP dengan yang terkontrak / masih proses |
| `ekspor.py` | Membuat file Excel untuk download |
| `tampilan.py` | Warna, banner, kartu angka, badge status (ubah di sini kalau mau ganti warna) |
| `.streamlit/config.toml` | Warna tema dasar (hijau) |
| `requirements.txt` | Daftar library Python |

**Jangan upload file Excel data atau `secrets.toml` ke GitHub.**

---

## Langkah 1 — Buat database gratis di Supabase (±10 menit, sekali saja)

1. Buka **https://supabase.com** → klik **Start your project** → masuk pakai akun GitHub
   (atau email kantor).
2. Kalau diminta membuat *Organization*: isi nama (misal `Rendan Bio`), pilih plan **Free**.
3. Klik **New project**, isi:
   - **Project name**: `tracking-pengadaan`
   - **Database Password**: buat password **hanya huruf dan angka** (tanpa simbol seperti `@ # / ?`),
     misal `TrackingBio2026xyz`. **Catat password ini.**
   - **Region**: *Southeast Asia (Singapore)*
   - Klik **Create new project**, tunggu ±2 menit sampai selesai.
4. Di halaman project, klik tombol **Connect** (di bagian atas).
   - Pilih tab **Connection String**, tipe **URI**.
   - Pada **Method** pilih **Session pooler** (penting! yang "Direct connection" tidak bisa dipakai di Streamlit Cloud).
   - Salin alamatnya, bentuknya seperti:
     `postgresql://postgres.abcdefgh:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`
   - Ganti `[YOUR-PASSWORD]` (termasuk kurung sikunya) dengan password database dari langkah 3.

Tabel tidak perlu dibuat manual — website akan membuatnya otomatis saat pertama kali dibuka.

## Langkah 2 — Upload kode ke GitHub

1. Buka GitHub → **New repository** → nama `Tracking-Pengadaan-Biomassa` → pilih **Private** → **Create repository**.
2. Klik **uploading an existing file** → tarik (drag) semua file dari folder ini:
   `app.py`, `db.py`, `ekspor.py`, `konfigurasi.py`, `olah.py`, `sumber_excel.py`, `tampilan.py`,
   `requirements.txt`, `README.md`, `.gitignore` → **Commit changes**.
3. File tema: klik **Add file → Create new file**, ketik nama `.streamlit/config.toml`
   (garis miring otomatis membuat folder), lalu salin isi file `config.toml` dari folder `.streamlit` di zip → **Commit changes**.

## Langkah 3 — Pasang di Streamlit Community Cloud

1. Buka **https://share.streamlit.io** → **Create app** → *Deploy a public app from GitHub*.
2. Pilih repository `Tracking-Pengadaan-Biomassa`, branch `main`, main file `app.py`.
3. Klik **Advanced settings** → di kotak **Secrets** tempel (ganti isinya):

   ```toml
   password = "password-untuk-tim"
   password_view = "password-lihat-saja"

   [database]
   url = "postgresql://postgres.abcdefgh:PasswordDatabase@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
   ```
   - **Penting:** baris `password` dan `password_view` harus di **atas** baris `[database]`. Kalau password belum diatur,
     website otomatis **dikunci** (tidak bisa dibuka siapa pun) sampai password diisi.
   - `password` = untuk tim yang boleh **mengubah** data (editor).
   - `password_view` = untuk akun **lihat saja** (view only): bisa melihat semua halaman & download Excel,
     tapi tidak bisa menambah/mengubah/menghapus data atau upload. Boleh dihapus kalau tidak perlu.
4. Klik **Deploy**. Tunggu ±2–3 menit.

## Langkah 4 — Isi data awal

1. Buka website → isi **Nama** & **Password** → Masuk.
2. Menu **📤 Upload & Download** → tab **Upload Excel** → pilih file `Data_Awal_Tracking_Pengadaan.xlsx`.
3. Cek angka "Baris baru" → klik **💾 Simpan ke database**.
4. Menu **🎯 DRP vs Realisasi** → tab **⬆️ Update DRP** → upload file DRP terbaru (PDF *Pembaruan DRP* atau
   `DRP_2026.xlsx`) → klik **✅ Ganti DRP 2026**. Selesai!
5. Bagikan link website + password ke tim (password lihat saja untuk yang cukup melihat).

---

## Cara pakai sehari-hari

- **📋 Tracking**: tabel seperti Excel, dibagi per tab metode (Tender Terbuka, Tender Terbatas, Penunjukan Langsung,
  Pengadaan Langsung, Non Molekul, Beyond kWh). Klik sel → ubah → **💾 Simpan perubahan**.
  Baris baru bisa ditambah di bagian paling bawah tabel.
- **✏️ Tambah / Ubah**: form satu per satu, pilihan tahapan menyesuaikan metode pengadaan.
- **🕘 Riwayat Update**: semua perubahan tercatat otomatis — siapa (nama saat login), kapan (WIB), lewat apa
  (tabel/form/upload Excel), kolom apa, nilai sebelum → sesudah. Bisa difilter per nama/tanggal dan di-download.
  Riwayat satu data juga bisa dilihat di menu Tambah / Ubah. Tabel riwayat dibuat otomatis, tidak perlu setting di Supabase.
- **⏱️ Hari Terkontrak**: seperti sheet *Count Hari Terkontrak*. Pilih tahun (2026, 2027, dst) lalu tab
  **Semester I**, **Semester II**, **Gabungan**, atau **Antar tahun**. Hari = Tanggal Terkontrak − Tanggal Nodin RKS.
  - Semester I: terkontrak s.d. 30 Juni; cut off Nodin RKS 31 Maret (Tender Terbuka), 30 April (Tender Terbatas),
    31 Mei (Pengadaan & Penunjukan Langsung).
  - Semester II: terkontrak 1 Juli–31 Desember; cut off 30 September, 31 Oktober, 30 November.
  - Pengadaan & Penunjukan Langsung dirata-rata bersama. % Pencapaian = 100% − (rata-rata − target) ÷ 7 × 1%.
  - Hanya pengadaan **Molekul** yang **Terkontrak**. Cut off & target bisa diubah di `kinerja.py`.
- **🎯 DRP vs Realisasi**: volume DRP vs volume terkontrak & masih proses, per metode, per genco, dan per lokasi.
  Realisasi = data tracking dengan **Tahun** yang sama dengan DRP. Kalau DRP dimutakhirkan, upload DRP terbaru di
  tab **⬆️ Update DRP** (PDF atau Excel): DRP tahun itu diganti, tahun lain tetap. DRP juga bisa diedit di tab
  **📄 Data DRP**. DRP 2027, 2028, dst cukup di-upload dengan cara yang sama.
- **👥 Per PIC**: jumlah pengadaan per PIC Pengadaan (Laksdan) atau PIC RKS (Rendan), per status.
- **Filter Tahun** di samping kiri: pilih satu/beberapa tahun, atau kosongkan untuk semua tahun.
  Tahun = tahun rencana pengadaan (DRP). Bisa diubah di kolom *Tahun*.
- **📤 Upload**:
  - Upload **Monitoring RKS Rendan / Rencana Pengadaan / Rekap Kontrak** versi terbaru → website mencocokkan
    otomatis: menambah pengadaan baru, melengkapi kolom kosong, memperbarui status/PIC/kontrak. Aman di-upload berulang.
  - Atau **Download** Excel dari website → edit sheet **Data** di Excel → upload lagi
    (baris ber-ID = diubah, baris tanpa ID = ditambah).

### Kolom otomatis
- **Status**: Proses RKS → Proses Pengadaan → Terkontrak / Gagal / Hold / Batal / Perlu Dicek.
  "Perlu Dicek" = sudah dikirim ke Laksdan > 120 hari (atau tahun lalu) tapi belum ada progress.
- **% Progress**: dari urutan tahapan (sama seperti sheet "Tahapan Pengadaan").
- **Hari Pengerjaan**: Tanggal Terkontrak − Tanggal Nodin RKS (yang masih proses: dihitung sampai hari ini).
- **Due Date**: kalau kosong diisi Tanggal Nodin RKS + target (Tender Terbuka 90, Tender Terbatas 60,
  Penunjukan & Pengadaan Langsung 30 hari) — ubah di `konfigurasi.py`.

## Catatan penting
- **Setelah mengganti file di GitHub**, cek tulisan *Versi kode* di bawah nama Anda (menu kiri). Kalau belum berubah,
  buka share.streamlit.io → app Anda → titik tiga (⋮) → **Reboot app**, tunggu 1–2 menit.
- Upload ulang **Monitoring RKS Rendan** terbaru akan menimpa Status RKS, PIC RKS, Nomor/Tanggal Nodin RKS, dan
  Keterangan RKS di website sesuai Excel (Excel Monitoring RKS = sumber utama data RKS).
- Supabase gratis akan **"tidur" kalau 7 hari tidak ada yang membuka website**. Kalau website error
  "gagal terhubung ke database", buka supabase.com → project → klik **Restore project**, tunggu beberapa menit.
- Website Streamlit juga tidur kalau lama tidak dibuka; klik **"Yes, get this app back up"**.
- Tabel baru (`drp`) dibuat otomatis oleh website, tidak perlu setting apa pun di Supabase.
- Rutin **Download semua data** sebagai cadangan (misal seminggu sekali).
- Coba di laptop sendiri (opsional): `pip install -r requirements.txt` lalu `streamlit run app.py`.
  Tanpa `[database] url`, data disimpan di file lokal `data_lokal.db`.
