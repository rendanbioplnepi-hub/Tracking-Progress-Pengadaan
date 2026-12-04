"""Pengaturan dasar: daftar kolom, pilihan dropdown, tahapan pengadaan.

Kalau mau menambah pilihan (misalnya nama PIC baru atau PLTU baru),
cukup ubah daftar di file ini lalu upload ulang ke GitHub.
"""

# ---------------------------------------------------------------------------
# Kolom data. Urutan di sini = urutan kolom di tabel & di file Excel.
# tipe: text / num / date / int / pilih
# grup: dipakai untuk judul kelompok kolom (seperti di Excel tracking)
# ---------------------------------------------------------------------------
KOLOM = [
    # key                    label                         tipe     grup
    ("tahun",               "Tahun",                       "int",   "Rincian Pengadaan"),
    ("kategori",            "Kategori",                    "pilih", "Rincian Pengadaan"),
    ("metode",              "Metode Pengadaan",            "pilih", "Rincian Pengadaan"),
    ("pltu",                "PLTU / Lokasi",               "text",  "Rincian Pengadaan"),
    ("genco",               "Genco",                       "pilih", "Rincian Pengadaan"),
    ("pekerjaan",           "Nama Pekerjaan (Non Molekul)", "text", "Rincian Pengadaan"),
    ("jenis_biomassa",      "Jenis Biomassa",              "text",  "Rincian Pengadaan"),
    ("gcv",                 "Kalori / GCV",                "num",   "Rincian Pengadaan"),
    ("sumber_biomassa",     "Sumber Biomassa",             "text",  "Rincian Pengadaan"),
    ("moda_transportasi",   "Moda Transportasi",           "text",  "Rincian Pengadaan"),
    ("volume_drp",          "Volume DRP (MT)",             "num",   "Rincian Pengadaan"),
    ("volume_pengadaan",    "Volume Pengadaan (MT)",       "num",   "Rincian Pengadaan"),
    ("jangka_waktu",        "Jangka Waktu",                "text",  "Rincian Pengadaan"),
    ("calon_penyedia",      "Calon Penyedia",              "text",  "Rincian Pengadaan"),
    ("tanggal_tor",         "Tanggal Nodin TOR",           "date",  "Progress Rendan"),
    ("nomor_nodin_tor",     "Nomor Nodin TOR",             "text",  "Progress Rendan"),
    ("pic_rks",             "PIC RKS",                     "pilih", "Progress Rendan"),
    ("nomor_rks",           "Nomor RKS",                   "text",  "Progress Rendan"),
    ("tanggal_rks",         "Tanggal RKS",                 "date",  "Progress Rendan"),
    ("tanggal_nodin_rks",   "Tanggal Nodin RKS",           "date",  "Progress Rendan"),
    ("nomor_nodin_rks",     "Nomor Nodin RKS",             "text",  "Progress Rendan"),
    ("status_rks",          "Status RKS",                  "pilih", "Progress Rendan"),
    ("keterangan_rks",      "Keterangan RKS",              "text",  "Progress Rendan"),
    ("pic_pengadaan",       "PIC Pengadaan",               "pilih", "Progress Laksdan"),
    ("due_date",            "Due Date Pengadaan",          "date",  "Progress Laksdan"),
    ("tahapan",             "Progress Pengadaan",          "pilih", "Progress Laksdan"),
    ("keterangan_pengadaan", "Keterangan Pengadaan",       "text",  "Progress Laksdan"),
    ("nomor_kontrak",       "Nomor Kontrak",               "text",  "Kontrak"),
    ("mitra_pemasok",       "Mitra Pemasok",               "text",  "Kontrak"),
    ("volume_kontrak",      "Volume Kontrak (MT)",         "num",   "Kontrak"),
    ("tanggal_kontrak",     "Tanggal Terkontrak",          "date",  "Kontrak"),
]

KOLOM_SISTEM = [
    ("diubah_oleh", "Diubah Oleh", "text", "Sistem"),
    ("diubah_pada", "Diubah Pada", "text", "Sistem"),
]

# Kolom hitungan otomatis (tidak disimpan, dihitung setiap kali tampil)
KOLOM_HITUNG = [
    ("status", "Status"),
    ("persen", "% Progress"),
    ("hari", "Hari Pengerjaan"),
    ("target_hari", "Target Hari"),
]

LABEL = {k: lab for k, lab, _, _ in KOLOM + KOLOM_SISTEM}
LABEL.update(dict(KOLOM_HITUNG))
LABEL["id"] = "ID"
TIPE = {k: t for k, _, t, _ in KOLOM + KOLOM_SISTEM}
GRUP = {k: g for k, _, _, g in KOLOM}

# ---------------------------------------------------------------------------
# Pilihan dropdown
# ---------------------------------------------------------------------------
METODE = ["Tender Terbuka", "Tender Terbatas", "Penunjukan Langsung", "Pengadaan Langsung"]
KATEGORI = ["Molekul", "Non Molekul", "Beyond kWh"]
GENCO = ["PIP", "PNP", "UIW", "UIK", "PLN", "Lainnya"]
STATUS_RKS = ["On Progress", "Sent to Laksdan", "Need Revision", "Hold", "Batal", "Lainnya"]
PIC_RKS = ["Aidah", "Yoga", "Kunio", "Tutuko", "Febri", "Ricky"]
PIC_PENGADAAN = ["Ardan", "Dhiki", "Febri", "Fikri", "Habib", "Pandu", "Ridho", "Wilson"]

# Tahapan pengadaan per metode (sama seperti sheet "Tahapan Pengadaan").
# Persentase dihitung otomatis dari urutan tahapan.
_TAHAPAN_TENDER = [
    "Pengumuman",
    "Undangan",
    "Aanwijzing",
    "Pemasukan Dokumen Penawaran (Sampul 1 & 2)",
    "Pembukaan Sampul 1 (Dokumen Persyaratan Kualifikasi & Teknis)",
    "Evaluasi Sampul 1 (Dokumen Persyaratan Kualifikasi & Teknis)",
    "Klarifikasi",
    "Due Dilligence (Apabila ada)",
    "Pengumuman Evaluasi Sampul 1",
    "Pembukaan Sampul 2 (Dokumen Penawaran Harga)",
    "Evaluasi Sampul 2 (Dokumen Penawaran Harga)",
    "Negosiasi",
    "Persetujuan Harga (Untuk Entitas PNP)",
    "Pengumuman Pemenang",
    "Sanggah & Sanggah Banding",
    "LoI",
    "Draft Kontrak",
    "Terkontrak",
]
_TAHAPAN_PENUNJUKAN = [
    "Undangan",
    "Aanwijzing",
    "Pemasukan Dokumen Penawaran",
    "Evaluasi Dokumen Penawaran",
    "Klarifikasi",
    "Due Dilligence (Apabila ada)",
    "Negosiasi",
    "LoI",
    "Draft Kontrak",
    "Terkontrak",
]
_TAHAPAN_PL = [
    "Undangan",
    "Aanwijzing (Apabila ada)",
    "Pemasukan Dokumen Penawaran",
    "Negosiasi",
    "Terkontrak",
]
TAHAPAN = {
    "Tender Terbuka": _TAHAPAN_TENDER,
    "Tender Terbatas": _TAHAPAN_TENDER,
    "Penunjukan Langsung": _TAHAPAN_PENUNJUKAN,
    "Pengadaan Langsung": _TAHAPAN_PL,
}
# Tahapan akhir yang bukan "proses"
TAHAPAN_AKHIR = ["Gagal", "Hold", "Batal", "Perlu Dicek"]

SEMUA_TAHAPAN = []
for _lst in TAHAPAN.values():
    for _t in _lst:
        if _t not in SEMUA_TAHAPAN:
            SEMUA_TAHAPAN.append(_t)
SEMUA_TAHAPAN += TAHAPAN_AKHIR

# Target jumlah hari (dari Nodin RKS sampai terkontrak) per metode
TARGET_HARI = {
    "Tender Terbuka": 90,
    "Tender Terbatas": 60,
    "Penunjukan Langsung": 30,
    "Pengadaan Langsung": 30,
}

# Urutan & warna status (dipakai di ringkasan)
STATUS_URUT = [
    "Proses RKS",
    "Proses Pengadaan",
    "Terkontrak",
    "Gagal",
    "Hold",
    "Batal",
    "Perlu Dicek",
]
STATUS_WARNA = {
    "Proses RKS": "#8B5CF6",
    "Proses Pengadaan": "#3B82F6",
    "Terkontrak": "#16A34A",
    "Gagal": "#DC2626",
    "Hold": "#F59E0B",
    "Batal": "#6B7280",
    "Perlu Dicek": "#EC4899",
}

# Tab tampilan (mirip sheet di Excel tracking)
TAB = [
    ("Tender Terbuka", lambda d: (d["kategori"] == "Molekul") & (d["metode"] == "Tender Terbuka")),
    ("Tender Terbatas", lambda d: (d["kategori"] == "Molekul") & (d["metode"] == "Tender Terbatas")),
    ("Penunjukan Langsung", lambda d: (d["kategori"] == "Molekul") & (d["metode"] == "Penunjukan Langsung")),
    ("Pengadaan Langsung", lambda d: (d["kategori"] == "Molekul") & (d["metode"] == "Pengadaan Langsung")),
    ("Non Molekul", lambda d: d["kategori"] == "Non Molekul"),
    ("Beyond kWh", lambda d: d["kategori"] == "Beyond kWh"),
    ("Lainnya", lambda d: ~d["kategori"].isin(["Non Molekul", "Beyond kWh"]) & ~d["metode"].isin(METODE)),
]
