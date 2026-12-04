"""Fungsi bantu: merapikan nilai & menghitung kolom otomatis (status, %, hari)."""
import re
from datetime import date, datetime

import pandas as pd

import konfigurasi as K


# ---------------------------------------------------------------------------
# Perapian nilai
# ---------------------------------------------------------------------------
def kosong(v) -> bool:
    if v is None:
        return True
    try:
        if pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(v, str) and v.strip() in ("", "-", "#N/A", "0", "N/A", "nan", "NaT")


def teks(v):
    if kosong(v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).replace("_x000D_", "").strip()
    return s or None


def angka(v):
    if kosong(v):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    # format Indonesia 192.000 atau 1.234,5
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    m = re.match(r"-?\d+(\.\d+)?", s)
    return float(m.group(0)) if m else None


_BULAN = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6,
    "juli": 7, "agustus": 8, "september": 9, "oktober": 10, "november": 11, "desember": 12,
}


def tanggal(v):
    """Ubah berbagai bentuk tanggal menjadi datetime.date (atau None)."""
    if kosong(v):
        return None
    if isinstance(v, datetime):
        d = v.date()
    elif isinstance(v, date):
        d = v
    elif isinstance(v, pd.Timestamp):
        d = v.date()
    elif isinstance(v, (int, float)):
        if v < 20000 or v > 80000:  # bukan serial tanggal Excel yang masuk akal
            return None
        d = (pd.Timestamp("1899-12-30") + pd.Timedelta(days=float(v))).date()
    else:
        s = str(v).strip().split("\n")[0]
        s = re.sub(r"^\d+\.\s*", "", s)  # "1. 24 November 2025"
        m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s)
        if m and m.group(2).lower() in _BULAN:
            d = date(int(m.group(3)), _BULAN[m.group(2).lower()], int(m.group(1)))
        else:
            try:
                d = pd.to_datetime(s, dayfirst=True).date()
            except Exception:
                return None
    if d.year < 2000 or d.year > 2100:
        return None
    return d


def bilangan_bulat(v):
    a = angka(v)
    return int(a) if a is not None else None


_PIC_ALIAS = {
    "aida": "Aidah", "aidah aja lah": "Aidah", "febi": "Febri", "dobel": None,
}


def rapikan_pic(v):
    s = teks(v)
    if not s:
        return None
    bagian = re.split(r"\s*[/,&]\s*|\s+dan\s+", s)
    hasil = []
    for b in bagian:
        b = re.sub(r"^(mas|mbak|bu|pak)\s+", "", b.strip(), flags=re.I).strip()
        if not b:
            continue
        b = _PIC_ALIAS.get(b.lower(), b.title() if b.islower() else b)
        if b and b not in hasil:
            hasil.append(b)
    return "/".join(hasil) if hasil else None


def pecah_pic(v):
    """'Febri/Tutuko' -> ['Febri', 'Tutuko'] (untuk hitung per PIC)."""
    s = teks(v)
    return [p for p in s.split("/") if p] if s else []


def rapikan_metode(v):
    s = (teks(v) or "").lower()
    if not s:
        return None
    if "terbuka" in s:
        return "Tender Terbuka"
    if "terbatas" in s or "seleksi" in s:
        return "Tender Terbatas"
    if "penunjukan" in s or "tunjuk" in s:
        return "Penunjukan Langsung"
    if "pengadaa" in s or s == "pl":
        return "Pengadaan Langsung"
    return teks(v)


def rapikan_genco(v):
    s = (teks(v) or "").upper()
    if not s:
        return None
    if s in ("IP", "PIP") or "INDONESIA POWER" in s:
        return "PIP"
    if s in ("NP", "PNP") or "NUSANTARA POWER" in s:
        return "PNP"
    if s.startswith("UIW"):
        return "UIW"
    if s.startswith("UIK"):
        return "UIK"
    if "PLN" in s:
        return "PLN"
    return teks(v)


# ---------------------------------------------------------------------------
# Kunci pencocokan antar file
# ---------------------------------------------------------------------------
_PLTU_ALIAS = {
    "labuanbanten": "labuan",
    "belitungsuge": "suge",
    "sugebelitung": "suge",
    "bengkayangpltu3kalbar": "bengkayang",
    "pltu3kalbar": "bengkayang",
    "tanjungjatib": "tanjungjati",
    "tjb": "tanjungjati",
    "sulselbarru2": "barru",
    "kalselteng": "asamasam",
    "telukberau": "berau",
    "nonplngroup": "nonpln",
}


def kunci_pltu(v):
    s = (teks(v) or "").lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = s.replace("pltu", "")
    s = re.sub(r"unit.*$", "", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return _PLTU_ALIAS.get(s, s)


def pltu_cocok(a, b):
    a, b = kunci_pltu(a), kunci_pltu(b)
    if not a or not b:
        return False
    return a == b or a.startswith(b) or b.startswith(a)


def kunci_mitra(v):
    s = (teks(v) or "").lower()
    s = re.sub(r"^\s*\d+\.\s*", "", s)
    s = re.sub(r"\b(pt|cv|tbk|ud|koperasi|persero)\b\.?", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def mitra_mirip(a, b, batas=0.85) -> bool:
    """Nama mitra sama walau beda ejaan sedikit (Energy/Energi, Anugrah/Anugerah)."""
    from difflib import SequenceMatcher
    a, b = kunci_mitra(a), kunci_mitra(b)
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) >= 8 and (a.startswith(b) or b.startswith(a)):
        return True
    return SequenceMatcher(None, a, b).ratio() >= batas


def kunci_nodin(v):
    """'15986/DAN.00.01/VP LDK BIO/2025' -> '15986/2025'."""
    s = teks(v)
    if not s:
        return None
    m = re.match(r"\s*0*(\d+)\s*[/.]", s)
    y = re.search(r"(20\d\d)\s*$", s)
    if not m:
        return None
    return f"{int(m.group(1))}/{y.group(1) if y else ''}"


def kunci_jenis(v):
    s = (teks(v) or "").lower()
    for k in ["cangkang", "woodchip", "sawdust", "sekam", "pellet", "bonggol", "bbjp", "tankos", "kemiri"]:
        if k in s:
            return k
    return s.split(" ")[0] if s else ""


# ---------------------------------------------------------------------------
# Kolom hitung
# ---------------------------------------------------------------------------
def hitung_status(r) -> str:
    t = teks(r.get("tahapan"))
    if t in ("Terkontrak", "Gagal", "Hold", "Batal", "Perlu Dicek"):
        return t
    s = teks(r.get("status_rks"))
    if s == "Batal":
        return "Batal"
    if s == "Hold":
        return "Hold"
    if t or s == "Sent to Laksdan" or teks(r.get("pic_pengadaan")):
        return "Proses Pengadaan"
    if s == "Lainnya":  # "Others" di Monitoring RKS: ditunda / menunggu, bukan On Progress
        return "Hold"
    if belum_ada_rks(r):
        return "Perlu Dicek"
    return "Proses RKS"  # On Progress / Need Revision di Monitoring RKS Rendan


def belum_ada_rks(r) -> bool:
    """Data (biasanya dari Rencana Pengadaan) yang tidak ada di Monitoring RKS Rendan:
    belum ada Nomor Nodin TOR/RKS dan belum ada PIC RKS."""
    s = teks(r.get("status_rks"))
    return (s in (None, "On Progress") and not teks(r.get("nomor_nodin_tor")) and not teks(r.get("nomor_nodin_rks"))
            and not teks(r.get("pic_rks")) and not teks(r.get("nomor_rks")))


def tahap_rks(r) -> str:
    """Posisi RKS (berdasarkan Monitoring RKS Rendan).

    - Status RKS 'Sent to Laksdan' / sudah ada Nomor Nodin RKS -> RKS Selesai (walau PIC RKS kosong)
    - Status RKS 'Batal' / 'Hold'                              -> RKS Batal/Hold
    - Pengadaannya sudah jalan (Proses Pengadaan, Terkontrak, dst) -> RKS Selesai
    - Selain itu ('On Progress', 'Need Revision', ...)          -> Masih di Rendan
    """
    s = teks(r.get("status_rks"))
    if s == "Sent to Laksdan" or teks(r.get("nomor_nodin_rks")):
        return "RKS Selesai"
    if s in ("Batal", "Hold", "Lainnya"):
        return "RKS Batal/Hold"
    if belum_ada_rks(r) and not teks(r.get("tahapan")) and not teks(r.get("pic_pengadaan")):
        return "Belum ada di Monitoring RKS"
    if hitung_status(r) != "Proses RKS":
        return "RKS Selesai"
    return "Masih di Rendan"


def label_pic_kosong(r, kolom_pic: str) -> str:
    """Nama pengganti kalau PIC belum diisi."""
    if kolom_pic == "pic_rks":
        tahap = tahap_rks(r)
        if tahap == "RKS Selesai":
            return "(Tanpa PIC · RKS sudah selesai)"
        if tahap == "Masih di Rendan":
            return "(Tanpa PIC · masih di Rendan)"
        if tahap == "Belum ada di Monitoring RKS":
            return "(Tanpa PIC · belum ada di Monitoring RKS)"
        return "(Tanpa PIC · RKS batal/hold/others)"
    return "(Belum ada PIC)"


def hitung_persen(r):
    t = teks(r.get("tahapan"))
    if not t:
        return 0.0
    if t in K.TAHAPAN_AKHIR:
        return 0.0
    lst = K.TAHAPAN.get(teks(r.get("metode")) or "", K.TAHAPAN["Penunjukan Langsung"])
    if t in lst:
        return round((lst.index(t) + 1) / len(lst), 4)
    for lst2 in K.TAHAPAN.values():
        if t in lst2:
            return round((lst2.index(t) + 1) / len(lst2), 4)
    return 0.0


def lengkapi(df: pd.DataFrame) -> pd.DataFrame:
    """Tambahkan kolom status, %, hari pengerjaan, target, & isi due date kosong."""
    df = df.copy()
    for k, _, _, _ in K.KOLOM:
        if k not in df.columns:
            df[k] = None
    if df.empty:
        for k, _ in K.KOLOM_HITUNG:
            df[k] = None
        return df
    hari_ini = date.today()
    recs = df.to_dict("records")
    status, persen, hari, target = [], [], [], []
    for r in recs:
        st_ = hitung_status(r)
        status.append(st_)
        persen.append(hitung_persen(r) if st_ != "Terkontrak" else 1.0)
        mulai = tanggal(r.get("tanggal_nodin_rks"))
        selesai = tanggal(r.get("tanggal_kontrak"))
        if mulai and selesai:
            hari.append((selesai - mulai).days)
        elif mulai and st_ == "Proses Pengadaan":
            hari.append((hari_ini - mulai).days)
        else:
            hari.append(None)
        target.append(K.TARGET_HARI.get(teks(r.get("metode")) or ""))
    df["status"] = status
    df["persen"] = persen
    df["hari"] = pd.array(hari, dtype="Int64")
    df["target_hari"] = pd.array(target, dtype="Int64")
    return df


def due_date_otomatis(r):
    """Due date = Tanggal Nodin RKS + target hari (kalau due date belum diisi)."""
    d = tanggal(r.get("due_date"))
    if d:
        return d
    mulai = tanggal(r.get("tanggal_nodin_rks"))
    tgt = K.TARGET_HARI.get(teks(r.get("metode")) or "")
    if mulai and tgt:
        return mulai + pd.Timedelta(days=tgt).to_pytimedelta()
    return None


def tahun_otomatis(r):
    for k in ("tanggal_tor", "tanggal_rks", "tanggal_nodin_rks", "tanggal_kontrak"):
        d = tanggal(r.get(k))
        if d:
            return d.year
    return None


def rapikan_baris(r: dict) -> dict:
    """Pastikan setiap nilai sesuai tipenya sebelum disimpan."""
    out = {}
    for k, _, tipe, _ in K.KOLOM:
        if k not in r:
            continue
        v = r[k]
        if tipe == "date":
            out[k] = tanggal(v)
        elif tipe == "num":
            out[k] = angka(v)
        elif tipe == "int":
            out[k] = bilangan_bulat(v)
        elif k in ("pic_rks", "pic_pengadaan"):
            out[k] = rapikan_pic(v)
        elif k == "metode":
            out[k] = rapikan_metode(v)
        elif k == "genco":
            out[k] = rapikan_genco(v)
        else:
            out[k] = teks(v)
    return out
