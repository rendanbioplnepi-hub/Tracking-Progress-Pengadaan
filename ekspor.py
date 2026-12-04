"""Membuat file Excel dari data tracking (untuk download / template upload)."""
import io

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import konfigurasi as K
import olah

WARNA_GRUP = {
    "Rincian Pengadaan": "1F4E79",
    "Progress Rendan": "7030A0",
    "Progress Laksdan": "C55A11",
    "Kontrak": "375623",
    "Otomatis": "404040",
    "Sistem": "808080",
}
_tipis = Side(style="thin", color="BFBFBF")
BORDER = Border(left=_tipis, right=_tipis, top=_tipis, bottom=_tipis)


def rekap_pic(df: pd.DataFrame, kolom_pic: str) -> pd.DataFrame:
    """Jumlah pengadaan per PIC per status. PIC ganda ('A/B') dihitung untuk masing-masing."""
    baris = []
    for r in df.to_dict("records"):
        for p in olah.pecah_pic(r.get(kolom_pic)) or [olah.label_pic_kosong(r, kolom_pic)]:
            baris.append({"PIC": p, "status": r["status"], "hari": r.get("hari"), "tahap_rks": olah.tahap_rks(r),
                          "vol": olah.angka(r.get("volume_kontrak")) or 0})
    if not baris:
        return pd.DataFrame(columns=["PIC", "Total"])
    b = pd.DataFrame(baris)
    t = pd.crosstab(b["PIC"], b["status"])
    for s in K.STATUS_URUT:
        if s not in t.columns:
            t[s] = 0
    t = t[K.STATUS_URUT]
    t.insert(0, "Total", t.sum(axis=1))
    if kolom_pic == "pic_rks":
        # posisi RKS (Rendan): sudah selesai (Sent to Laksdan) atau masih di Rendan
        rks = pd.crosstab(b["PIC"], b["tahap_rks"])
        for i, k in enumerate(["RKS Selesai", "Masih di Rendan"], start=1):
            t.insert(i, k, rks[k] if k in rks.columns else 0)
    t["Volume Terkontrak (MT)"] = b.groupby("PIC")["vol"].sum()
    ter = b[b["status"] == "Terkontrak"].copy()
    ter["hari"] = pd.to_numeric(ter["hari"], errors="coerce")
    t["Rata-rata Hari s.d. Terkontrak"] = ter.groupby("PIC")["hari"].mean().round(1)
    t = t.sort_values("Total", ascending=False).reset_index()
    return t


def _tulis_tabel(ws, df: pd.DataFrame, kolom: list[str], mulai_baris=1, grup=True):
    r0 = mulai_baris
    if grup:
        # baris judul kelompok (seperti Excel tracking)
        col = 1
        i = 0
        while i < len(kolom):
            g = K.GRUP.get(kolom[i], "Otomatis" if kolom[i] in dict(K.KOLOM_HITUNG) else "Sistem")
            j = i
            while j + 1 < len(kolom) and K.GRUP.get(kolom[j + 1], "Otomatis" if kolom[j + 1] in dict(K.KOLOM_HITUNG) else "Sistem") == g:
                j += 1
            ws.cell(r0, col + i, g if g != "Sistem" else "")
            if j > i:
                ws.merge_cells(start_row=r0, start_column=col + i, end_row=r0, end_column=col + j)
            for c in range(i, j + 1):
                cell = ws.cell(r0, col + c)
                cell.fill = PatternFill("solid", fgColor=WARNA_GRUP.get(g, "404040"))
                cell.font = Font(bold=True, color="FFFFFF")
                cell.alignment = Alignment(horizontal="center")
            i = j + 1
        r0 += 1
    for c, k in enumerate(kolom, start=1):
        cell = ws.cell(r0, c, K.LABEL.get(k, k))
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="D9E1F2")
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        cell.border = BORDER
    for ri, rec in enumerate(df[kolom].itertuples(index=False), start=r0 + 1):
        for c, v in enumerate(rec, start=1):
            k = kolom[c - 1]
            if not olah.kosong(v) or (isinstance(v, (int, float)) and not pd.isna(v)):
                if K.TIPE.get(k) == "date":
                    v = olah.tanggal(v)
                cell = ws.cell(ri, c, v)
                if K.TIPE.get(k) == "date":
                    cell.number_format = "DD-MMM-YYYY"
                elif k == "persen":
                    cell.number_format = "0%"
                elif K.TIPE.get(k) == "num":
                    cell.number_format = "#,##0"
            ws.cell(ri, c).border = BORDER
            ws.cell(ri, c).alignment = Alignment(vertical="top", wrap_text=k in ("nomor_kontrak", "mitra_pemasok"))
    for c, k in enumerate(kolom, start=1):
        lebar = 12
        if k in ("pltu", "calon_penyedia", "mitra_pemasok", "nomor_kontrak", "nomor_rks", "nomor_nodin_tor",
                 "nomor_nodin_rks", "pekerjaan", "keterangan_rks", "keterangan_pengadaan", "tahapan"):
            lebar = 28
        ws.column_dimensions[get_column_letter(c)].width = lebar
    ws.row_dimensions[r0].height = 32
    ws.freeze_panes = ws.cell(r0 + 1, 3)


def buat_excel(df: pd.DataFrame, judul="Tracking Progress Pengadaan") -> bytes:
    df = olah.lengkapi(df)
    if "id" not in df.columns:
        df["id"] = None
    for k, *_ in K.KOLOM_SISTEM:
        if k not in df.columns:
            df[k] = None
    wb = Workbook()

    # --- Ringkasan
    ws = wb.active
    ws.title = "Ringkasan"
    ws["A1"] = judul
    ws["A1"].font = Font(bold=True, size=14)
    baris = 3
    ws.cell(baris, 1, "Jumlah pengadaan per Metode & Status").font = Font(bold=True)
    baris += 1
    ring = pd.crosstab([df["tahun"].fillna(0).astype(int), df["kategori"].fillna("-"), df["metode"].fillna("-")],
                       df["status"]) if not df.empty else pd.DataFrame()
    for s in K.STATUS_URUT:
        if s not in ring.columns:
            ring[s] = 0
    if not ring.empty:
        ring = ring[K.STATUS_URUT]
        ring.insert(0, "Total", ring.sum(axis=1))
        ring = ring.reset_index().rename(columns={"tahun": "Tahun", "kategori": "Kategori", "metode": "Metode"})
        for c, name in enumerate(ring.columns, start=1):
            cell = ws.cell(baris, c, name)
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="D9E1F2")
        for row in ring.itertuples(index=False):
            baris += 1
            for c, v in enumerate(row, start=1):
                ws.cell(baris, c, v)
    for c in range(1, 14):
        ws.column_dimensions[get_column_letter(c)].width = 18

    # --- Rekap per PIC
    for nama, kol in (("Rekap PIC Pengadaan", "pic_pengadaan"), ("Rekap PIC RKS", "pic_rks")):
        w = wb.create_sheet(nama)
        t = rekap_pic(df, kol)
        for c, name in enumerate(t.columns, start=1):
            cell = w.cell(1, c, name)
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="D9E1F2")
            w.column_dimensions[get_column_letter(c)].width = 16
        for ri, row in enumerate(t.itertuples(index=False), start=2):
            for c, v in enumerate(row, start=1):
                w.cell(ri, c, None if pd.isna(v) else v)

    # --- Sheet per metode (tampilan seperti Excel tracking)
    kolom_tampil = [k for k, *_ in K.KOLOM if k != "tahun"]
    kolom_tampil = ["id", "tahun"] + kolom_tampil[:kolom_tampil.index("tahapan") + 1] + ["persen"] + \
        kolom_tampil[kolom_tampil.index("tahapan") + 1:] + ["hari", "status"]
    for nama, saring in K.TAB:
        bagian = df[saring(df)]
        if bagian.empty:
            continue
        w = wb.create_sheet(nama[:31])
        _tulis_tabel(w, bagian.sort_values(["tahun", "tanggal_tor"], na_position="last"), kolom_tampil)

    # --- Sheet Data (untuk upload kembali)
    w = wb.create_sheet("Data")
    kolom_data = ["id"] + [k for k, *_ in K.KOLOM] + ["diubah_oleh", "diubah_pada"]
    _tulis_tabel(w, df, kolom_data, grup=False)
    w.cell(1, 1).comment = None

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
