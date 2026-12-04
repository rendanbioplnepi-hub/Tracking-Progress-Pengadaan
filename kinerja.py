"""Hitung hari terkontrak & % pencapaian per semester (seperti sheet "Count Hari Terkontrak").

Aturan (berlaku untuk tahun berapa pun, misal 2026, 2027, 2028):
- Hari terkontrak = Tanggal Terkontrak - Tanggal Nodin RKS (hari kalender).
- Semester I : terkontrak 1 Jan - 30 Jun, dan Nodin RKS paling lambat cut off Semester I.
- Semester II: terkontrak 1 Jul - 31 Des, dan Nodin RKS paling lambat cut off Semester II.
- Gabungan   : Semester I + Semester II.
- Pengadaan Langsung & Penunjukan Langsung dirata-rata bersama (target 30 hari).
- % Pencapaian = 100% - (rata-rata hari - target hari) / 7 x 1%   (rumus Excel lama).
- % Pencapaian total = rata-rata % dari 3 kelompok metode.
"""
from datetime import date

import pandas as pd

import olah

# Kelompok metode -> (metode yang masuk, target hari, cut off Nodin RKS (bulan, tanggal) S1, S2)
KELOMPOK = [
    ("Tender Terbuka", ["Tender Terbuka"], 90, (3, 31), (9, 30)),
    ("Tender Terbatas", ["Tender Terbatas"], 60, (4, 30), (10, 31)),
    ("Pengadaan & Penunjukan Langsung", ["Pengadaan Langsung", "Penunjukan Langsung"], 30, (5, 31), (11, 30)),
]
SEMESTER = {
    "Semester I": ((1, 1), (6, 30), 3),   # (awal kontrak, akhir kontrak, index cut off di KELOMPOK)
    "Semester II": ((7, 1), (12, 31), 4),
}


def persen_pencapaian(rata, target):
    if rata is None or pd.isna(rata):
        return None
    return 1 - (rata - target) / 7 * 0.01


def data_semester(df: pd.DataFrame, tahun: int, semester: str, hanya_molekul=True) -> pd.DataFrame:
    """Baris-baris pengadaan yang dihitung untuk satu semester (beserta kelompok & hari)."""
    d = df.copy()
    if hanya_molekul:
        d = d[d["kategori"] == "Molekul"]
    d["tgl_nodin"] = d["tanggal_nodin_rks"].map(olah.tanggal)
    d["tgl_kontrak"] = d["tanggal_kontrak"].map(olah.tanggal)
    d = d[(d["status"] == "Terkontrak") & d["tgl_nodin"].notna() & d["tgl_kontrak"].notna()]
    semesters = list(SEMESTER) if semester == "Gabungan" else [semester]
    bagian = []
    for sm in semesters:
        (bm0, bd0), (bm1, bd1), i_cut = SEMESTER[sm]
        awal, akhir = date(tahun, bm0, bd0), date(tahun, bm1, bd1)
        for nama, metode, target, *cut in KELOMPOK:
            cm, cd = cut[i_cut - 3]
            batas_nodin = date(tahun, cm, cd)
            x = d[d["metode"].isin(metode) & (d["tgl_kontrak"] >= awal) & (d["tgl_kontrak"] <= akhir)
                  & (d["tgl_nodin"] <= batas_nodin)].copy()
            x["Kelompok"] = nama
            x["Semester"] = sm
            x["Target"] = target
            x["Cut off Nodin RKS"] = batas_nodin
            x["Hari Terkontrak"] = [(k - n).days for k, n in zip(x["tgl_kontrak"], x["tgl_nodin"])]
            bagian.append(x[x["Hari Terkontrak"] >= 0])
    return pd.concat(bagian, ignore_index=True) if bagian else d.iloc[0:0]


def rekap(df: pd.DataFrame, tahun: int, semester: str) -> pd.DataFrame:
    """Tabel seperti Count Hari Terkontrak: per kelompok metode + baris total."""
    d = data_semester(df, tahun, semester)
    baris = []
    for nama, metode, target, *_ in KELOMPOK:
        x = d[d["Kelompok"] == nama]["Hari Terkontrak"]
        rata = x.mean() if len(x) else None
        baris.append({"Metode Pengadaan": nama, "Hari Target": target, "Jumlah Terkontrak": len(x),
                      "Hari Rata-rata Terkontrak": rata, "Tercepat": x.min() if len(x) else None,
                      "Terlama": x.max() if len(x) else None,
                      "Sesuai Target": (x <= target).mean() if len(x) else None,
                      "% Pencapaian": persen_pencapaian(rata, target)})
    t = pd.DataFrame(baris)
    ada = t["% Pencapaian"].dropna()
    t.loc[len(t)] = {"Metode Pengadaan": "TOTAL (rata-rata)", "Hari Target": None,
                     "Jumlah Terkontrak": int(t["Jumlah Terkontrak"].sum()),
                     "Hari Rata-rata Terkontrak": d["Hari Terkontrak"].mean() if len(d) else None,
                     "Tercepat": None, "Terlama": None,
                     "Sesuai Target": (d["Hari Terkontrak"] <= d["Target"]).mean() if len(d) else None,
                     "% Pencapaian": ada.mean() if len(ada) else None}
    return t


def belum_terkontrak(df: pd.DataFrame, tahun: int, semester: str) -> pd.DataFrame:
    """Pengadaan yang Nodin RKS-nya sudah lewat cut off tapi belum terkontrak (info saja, tidak masuk rata-rata)."""
    if semester == "Gabungan":
        semester = "Semester II"
    d = df[(df["kategori"] == "Molekul") & df["status"].isin(["Proses RKS", "Proses Pengadaan"])].copy()
    d["tgl_nodin"] = d["tanggal_nodin_rks"].map(olah.tanggal)
    i_cut = SEMESTER[semester][2]
    keluar = []
    for nama, metode, target, *cut in KELOMPOK:
        cm, cd = cut[i_cut - 3]
        x = d[d["metode"].isin(metode) & d["tgl_nodin"].notna()
              & (d["tgl_nodin"] <= date(tahun, cm, cd)) & (d["tgl_nodin"] >= date(tahun - 1, 7, 1))]
        keluar.append(x.assign(Kelompok=nama))
    return pd.concat(keluar) if keluar else d.iloc[0:0]
