"""DRP (Dokumen Rencana Pengadaan): baca file PDF/Excel & bandingkan dengan realisasi.

DRP disimpan di tabel `drp` per tahun. Upload DRP baru untuk tahun yang sama akan
MENGGANTI DRP lama tahun itu (pemutakhiran DRP), tahun lain tidak tersentuh.
"""
import io
import re

import pandas as pd

import olah
from olah import angka, kosong, teks

# kolom DRP: (key, label)
KOLOM_DRP = [
    ("tahun", "Tahun"),
    ("no", "No"),
    ("kategori", "Kategori"),
    ("jenis", "Jenis Paket Pekerjaan"),
    ("lokasi", "Lokasi"),
    ("genco", "Genco / Pengguna"),
    ("gcv", "GCV (kkal/kg)"),
    ("sumber", "Sumber Pasokan"),
    ("moda", "Moda Transportasi"),
    ("volume", "Volume (MT)"),
    ("jangka_bulan", "Jangka Waktu (Bulan)"),
    ("waktu_kebutuhan", "Waktu Kebutuhan"),
    ("metode", "Metode Pengadaan"),
    ("pagu", "Pagu Anggaran (Rp)"),
]
LABEL_DRP = dict(KOLOM_DRP)
TIPE_DRP = {"tahun": "int", "no": "int", "gcv": "num", "volume": "num", "jangka_bulan": "num",
            "pagu": "num", "waktu_kebutuhan": "date"}


def grup_genco(g):
    g = (teks(g) or "").upper()
    if g in ("PIP", "PNP"):
        return g
    if "NON PLN" in g:
        return "Non PLN"
    if not g:
        return "(Kosong)"
    return "PLN/UIW/UIK"


# ---------------------------------------------------------------------------
# Baca PDF DRP (hasil export dari Excel)
# ---------------------------------------------------------------------------
def _bersih(v):
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v


def baca_pdf(isi: bytes) -> list[dict]:
    import pdfplumber

    hasil = []
    with pdfplumber.open(io.BytesIO(isi)) as pdf:
        teks_awal = pdf.pages[0].extract_text() or ""
        m = re.search(r"Tahun\s+(20\d\d)", teks_awal)
        tahun = int(m.group(1)) if m else None
        for page in pdf.pages:
            for tabel in page.extract_tables():
                hasil += _baca_tabel(tabel, tahun)
    return hasil


def _baca_tabel(tabel, tahun):
    if not tabel or not tabel[0] or (tabel[0][0] or "").strip() != "No":
        return []
    head = [" ".join(_bersih(r[i]) or "" for r in tabel[:3] if i < len(r)) for i in range(len(tabel[0]))]

    def cari(*kata):
        for k in kata:
            for i, h in enumerate(head):
                if k.lower() in h.lower():
                    return i
        return None

    non_molekul = cari("Pengguna") is not None
    i_jenis, i_lokasi = cari("Jenis Paket"), cari("Lokasi")
    i_genco = cari("Pengguna") if non_molekul else cari("Genco")
    i_vol, i_jw, i_butuh = cari("Volume"), cari("Jangka"), cari("Waktu Kebutuhan")
    i_gcv, i_sumber, i_moda = cari("Gross Calorific"), cari("Sumber Pasokan"), cari("Moda")
    i_pagu = cari("Pagu")
    i_tl, i_ts = cari("Penunjukan"), cari("Terbatas")
    i_tt = cari("Tender Terbuka", "Pra", "PQ")
    metode_kol = [(i_tl, "Penunjukan Langsung"), (i_ts, "Tender Terbatas")]
    if i_tt is not None:
        metode_kol += [(i_tt, "Tender Terbuka"), (i_tt + 1, "Tender Terbuka")]
    out = []
    for r in tabel[3:]:
        no = (r[0] or "").strip()
        if not no.isdigit():
            continue
        g = lambda i: _bersih(r[i]) if i is not None and i < len(r) else None  # noqa: E731
        metode = next((nama for i, nama in metode_kol if i is not None and (g(i) or "").upper() == "V"), None)
        vol_txt = (g(i_vol) or "").replace(" ", "")
        lokasi = g(i_lokasi)
        genco = g(i_genco)
        kategori = "Non Molekul" if non_molekul else (
            "Beyond kWh" if "non pln" in f"{lokasi} {genco}".lower() else "Molekul")
        out.append({
            "tahun": tahun, "no": int(no), "kategori": kategori, "jenis": g(i_jenis), "lokasi": lokasi,
            "genco": genco, "gcv": angka(g(i_gcv)) if not non_molekul else None,
            "sumber": g(i_sumber), "moda": g(i_moda),
            "volume": angka(vol_txt) if not non_molekul else None,
            "jangka_bulan": angka(g(i_jw)), "waktu_kebutuhan": olah.tanggal(g(i_butuh)),
            "metode": metode, "pagu": angka((g(i_pagu) or "").replace("Rp", "").replace(" ", "")),
        })
    return out


# ---------------------------------------------------------------------------
# Baca Excel DRP (format template website)
# ---------------------------------------------------------------------------
def baca_excel(isi: bytes) -> list[dict]:
    xl = pd.ExcelFile(io.BytesIO(isi))
    sheet = "DRP" if "DRP" in xl.sheet_names else xl.sheet_names[0]
    raw = pd.read_excel(xl, sheet_name=sheet, header=None)
    h = 0
    for i in range(min(8, len(raw))):
        if any(str(v).strip() in ("Lokasi", "Volume (MT)") for v in raw.iloc[i].tolist()):
            h = i
            break
    df = pd.read_excel(xl, sheet_name=sheet, header=h)
    balik = {lab: k for k, lab in KOLOM_DRP}
    df = df.rename(columns=lambda c: balik.get(str(c).strip(), None))
    df = df[[c for c in df.columns if c is not None]]
    out = []
    for r in df.to_dict("records"):
        if all(kosong(r.get(k)) for k in ("jenis", "lokasi", "volume")):
            continue
        out.append(rapikan(r))
    return out


def rapikan(r: dict) -> dict:
    out = {}
    for k, _ in KOLOM_DRP:
        v = r.get(k)
        t = TIPE_DRP.get(k)
        if t == "int":
            out[k] = olah.bilangan_bulat(v)
        elif t == "num":
            out[k] = angka(v)
        elif t == "date":
            out[k] = olah.tanggal(v)
        elif k == "metode":
            out[k] = olah.rapikan_metode(v)
        else:
            out[k] = teks(v)
    if not out.get("kategori"):
        out["kategori"] = "Molekul"
    return out


def buat_excel(df: pd.DataFrame) -> bytes:
    d = df[[k for k, _ in KOLOM_DRP]].rename(columns=LABEL_DRP)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        d.to_excel(xw, index=False, sheet_name="DRP")
        ws = xw.sheets["DRP"]
        for i, (k, _) in enumerate(KOLOM_DRP, start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 26 if k in ("jenis", "lokasi") else 15
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Perbandingan DRP vs realisasi
# ---------------------------------------------------------------------------
def _vol_realisasi(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["vol_kontrak"] = pd.to_numeric(d["volume_kontrak"], errors="coerce").fillna(0)
    d["vol_pengadaan"] = pd.to_numeric(d["volume_pengadaan"], errors="coerce").fillna(0)
    d["v_terkontrak"] = d["vol_kontrak"].where(d["status"] == "Terkontrak", 0)
    proses = d["status"].isin(["Proses RKS", "Proses Pengadaan"])
    d["v_proses"] = d["vol_pengadaan"].where(proses, 0)
    d["n_terkontrak"] = (d["status"] == "Terkontrak").astype(int)
    d["n_proses"] = proses.astype(int)
    return d


def isi_genco(real: pd.DataFrame, drp_df: pd.DataFrame) -> pd.Series:
    """Genco kosong diisi dari PLTU yang sama (di data tracking lain atau di DRP)."""
    peta = {}
    for lok, g in zip(drp_df["lokasi"], drp_df["genco"]):
        if teks(g):
            peta.setdefault(olah.kunci_pltu(lok), g)
    for lok, g in zip(real["pltu"], real["genco"]):
        if teks(g):
            peta[olah.kunci_pltu(lok)] = g

    def cari(lok, g):
        if teks(g):
            return g
        k = olah.kunci_pltu(lok)
        if k in peta:
            return peta[k]
        return next((v for kk, v in peta.items() if kk and k and (kk.startswith(k) or k.startswith(kk))), None)
    return pd.Series([cari(lk, g) for lk, g in zip(real["pltu"], real["genco"])], index=real.index)


def ringkasan_metode(drp_th: pd.DataFrame, real_th: pd.DataFrame) -> pd.DataFrame:
    """Per metode x genco (seperti sheet Summary): Vol DRP, Vol Proses, Vol Terkontrak, %."""
    a = drp_th[drp_th["kategori"].isin(["Molekul", "Beyond kWh"])].copy()
    a["Metode"] = a["metode"].fillna("(Belum diisi)")
    a["Genco"] = a["genco"].map(grup_genco)
    a["volume"] = pd.to_numeric(a["volume"], errors="coerce").fillna(0)
    g1 = a.groupby(["Metode", "Genco"]).agg(**{"Paket DRP": ("no", "count"), "Vol DRP (MT)": ("volume", "sum")})

    b = _vol_realisasi(real_th[real_th["kategori"].isin(["Molekul", "Beyond kWh"])])
    b["Metode"] = b["metode"].fillna("(Belum diisi)")
    b["genco"] = isi_genco(b, drp_th)
    b["Genco"] = b.apply(lambda r: "Non PLN" if r["kategori"] == "Beyond kWh" else grup_genco(r["genco"]), axis=1)
    g2 = b.groupby(["Metode", "Genco"]).agg(**{"Vol Proses (MT)": ("v_proses", "sum"),
                                                "Vol Terkontrak (MT)": ("v_terkontrak", "sum")})
    t = g1.join(g2, how="outer").fillna(0).reset_index()
    t = _tambah_persen(t)
    return t


def _tambah_persen(t: pd.DataFrame) -> pd.DataFrame:
    t["Sisa DRP (MT)"] = (t["Vol DRP (MT)"] - t["Vol Terkontrak (MT)"] - t["Vol Proses (MT)"]).clip(lower=0)
    drp = t["Vol DRP (MT)"].where(t["Vol DRP (MT)"] > 0)
    t["% Terkontrak"] = t["Vol Terkontrak (MT)"] / drp
    t["% Terkontrak + Proses"] = (t["Vol Terkontrak (MT)"] + t["Vol Proses (MT)"]) / drp
    return t


def detail_lokasi(drp_th: pd.DataFrame, real_th: pd.DataFrame) -> pd.DataFrame:
    """Per lokasi PLTU x jenis biomassa. Realisasi yang tidak ada di DRP masuk baris 'Di luar DRP'."""
    a = drp_th[drp_th["kategori"].isin(["Molekul", "Beyond kWh"])].copy()
    a["kp"] = a["lokasi"].map(olah.kunci_pltu)
    a["kj"] = a["jenis"].map(olah.kunci_jenis)
    a["volume"] = pd.to_numeric(a["volume"], errors="coerce").fillna(0)
    grup = a.groupby(["kp", "kj"]).agg(Lokasi=("lokasi", "first"), Jenis=("jenis", lambda x: " / ".join(sorted(set(x)))),
                                        Genco=("genco", "first"), Metode=("metode", lambda x: " / ".join(sorted(set(x.dropna())))),
                                        **{"Paket DRP": ("no", "count"), "Vol DRP (MT)": ("volume", "sum")}).reset_index()
    b = _vol_realisasi(real_th[real_th["kategori"].isin(["Molekul", "Beyond kWh"])])
    hasil_p, hasil_t, n_p, n_t = [0.0] * len(grup), [0.0] * len(grup), [0] * len(grup), [0] * len(grup)
    luar = {"Vol Proses (MT)": 0.0, "Vol Terkontrak (MT)": 0.0, "Jml Proses": 0, "Jml Terkontrak": 0}
    kunci = list(zip(grup["kp"], grup["kj"]))
    for r in b.to_dict("records"):
        if r["v_proses"] == 0 and r["v_terkontrak"] == 0 and not r["n_proses"] and not r["n_terkontrak"]:
            continue
        kp = olah.kunci_pltu(r.get("pltu")) if r["kategori"] != "Beyond kWh" else olah.kunci_pltu("Non PLN Group")
        kj = olah.kunci_jenis(r.get("jenis_biomassa"))
        idx = next((i for i, (p, j) in enumerate(kunci) if (p == kp or (p and kp and (p.startswith(kp) or kp.startswith(p))))
                    and (j == kj)), None)
        if idx is None:
            luar["Vol Proses (MT)"] += r["v_proses"]
            luar["Vol Terkontrak (MT)"] += r["v_terkontrak"]
            luar["Jml Proses"] += r["n_proses"]
            luar["Jml Terkontrak"] += r["n_terkontrak"]
        else:
            hasil_p[idx] += r["v_proses"]
            hasil_t[idx] += r["v_terkontrak"]
            n_p[idx] += r["n_proses"]
            n_t[idx] += r["n_terkontrak"]
    grup["Vol Proses (MT)"] = hasil_p
    grup["Vol Terkontrak (MT)"] = hasil_t
    grup["Jml Proses"] = n_p
    grup["Jml Terkontrak"] = n_t
    grup = grup.drop(columns=["kp", "kj"])
    if any(luar.values()):
        grup = pd.concat([grup, pd.DataFrame([{"Lokasi": "Di luar DRP (termasuk Pengadaan Langsung)", "Jenis": "-",
                                               "Genco": "-", "Metode": "-", "Paket DRP": 0, "Vol DRP (MT)": 0.0, **luar}])],
                         ignore_index=True)
    grup = _tambah_persen(grup)
    return grup.sort_values(["Vol DRP (MT)"], ascending=False).reset_index(drop=True)


def ringkasan_non_molekul(drp_th: pd.DataFrame, real_th: pd.DataFrame) -> dict:
    a = drp_th[drp_th["kategori"] == "Non Molekul"]
    b = real_th[real_th["kategori"] == "Non Molekul"]
    return {"Paket DRP": len(a), "Pagu DRP (Rp)": pd.to_numeric(a["pagu"], errors="coerce").sum(),
            "Terkontrak": int((b["status"] == "Terkontrak").sum()),
            "Proses": int(b["status"].isin(["Proses RKS", "Proses Pengadaan"]).sum())}
