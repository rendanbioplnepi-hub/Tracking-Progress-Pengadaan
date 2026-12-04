"""Membaca file Excel sumber & menggabungkannya ke data tracking.

File yang dikenali:
1. Monitoring RKS Rendan     (sheet "1.Rekap-Rendan")       -> data TOR & RKS
2. Rencana Pengadaan Biomassa (sheet TS/TT/TL/PL/Beyond/Non Biomassa) -> PIC pengadaan & status
3. Rekap Kontrak Biomassa     (sheet "Terkontrak YYYY" & "Kontrak Non Molekul ...") -> data kontrak
4. File hasil download dari website ini (sheet "Data") -> tambah/ubah langsung

Aturan penggabungan (aman untuk diulang berkali-kali):
- Baris yang sudah ada TIDAK dihapus.
- Kolom yang sudah terisi tidak ditimpa, KECUALI kolom status yang memang
  lebih baru di file sumber (Status RKS dari Monitoring RKS, PIC & status
  pengadaan dari Rencana Pengadaan, dan data kontrak dari Rekap Kontrak).
- Baris yang belum ada akan ditambahkan.
"""
import io
import re
from datetime import date

import pandas as pd
from openpyxl import load_workbook

import konfigurasi as K
import olah
from olah import teks, angka, tanggal, kosong


# ---------------------------------------------------------------------------
# Deteksi jenis file
# ---------------------------------------------------------------------------
def jenis_file(isi: bytes) -> str:
    wb = load_workbook(io.BytesIO(isi), read_only=True)
    nama = [s.strip() for s in wb.sheetnames]
    wb.close()
    low = [n.lower() for n in nama]
    if "data" in low and any(n.startswith("ringkasan") for n in low):
        return "template"
    if any("rekap-rendan" in n for n in low):
        return "rks"
    if any(re.match(r"terkontrak \d{4}", n) for n in low):
        return "kontrak"
    if any(re.match(r"(ts|tt|tl|pl) \d{4}", n) for n in low):
        return "rencana"
    if "data" in low:
        return "template"
    return "tidak dikenal"


def _cari_header(df_raw: pd.DataFrame, kata: str, maks=8) -> int:
    for i in range(min(maks, len(df_raw))):
        if any(isinstance(v, str) and kata.lower() in v.lower() for v in df_raw.iloc[i].tolist()):
            return i
    return 0


def _baca_sheet(isi: bytes, sheet: str, kata_header: str, maks_kolom=60) -> pd.DataFrame:
    wb = load_workbook(io.BytesIO(isi), read_only=True, data_only=True)
    ws = wb[sheet]
    rows = []
    kosong_beruntun = 0
    for row in ws.iter_rows(max_col=maks_kolom, values_only=True):
        if all(v is None or (isinstance(v, str) and not v.strip()) for v in row):
            kosong_beruntun += 1
            if kosong_beruntun > 50:
                break
            continue
        kosong_beruntun = 0
        rows.append(list(row))
    wb.close()
    if not rows:
        return pd.DataFrame()
    raw = pd.DataFrame(rows)
    h = _cari_header(raw, kata_header)
    cols = []
    for i, c in enumerate(raw.iloc[h].tolist()):
        c = re.sub(r"\s+", " ", str(c)).strip() if c is not None else f"_kol{i}"
        while c in cols:
            c += "_"
        cols.append(c)
    df = raw.iloc[h + 1:].copy()
    df.columns = cols
    return df.reset_index(drop=True)


def _kol(df: pd.DataFrame, *kandidat):
    """Cari nama kolom yang mengandung salah satu kata kandidat."""
    for k in kandidat:
        for c in df.columns:
            if c.lower().strip() == k.lower():
                return c
    for k in kandidat:
        for c in df.columns:
            if k.lower() in c.lower():
                return c
    return None


def _ambil(row, col):
    return row[col] if col is not None and col in row else None


# ---------------------------------------------------------------------------
# 1. Monitoring RKS Rendan
# ---------------------------------------------------------------------------
_STATUS_RKS = {
    "sent to laksdan": "Sent to Laksdan",
    "batal": "Batal",
    "on hold": "Hold",
    "hold": "Hold",
    "on progress": "On Progress",
    "need to revision": "Need Revision",
    "need revision": "Need Revision",
    "others": "Lainnya",
}


def baca_rks(isi: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(isi), read_only=True)
    sheet = next(s for s in wb.sheetnames if "rekap-rendan" in s.lower())
    wb.close()
    df = _baca_sheet(isi, sheet, "Nomor Nodin Masuk")
    c = {
        "nodin": _kol(df, "Nomor Nodin Masuk"),
        "tgl": _kol(df, "Tanggal Nodin"),
        "pic": _kol(df, "PIC RKS"),
        "mol": _kol(df, "Molekul/Non Molekul"),
        "jenis": _kol(df, "Jenis Biomassa"),
        "kerja": _kol(df, "Jenis Pekerjaan Lainnya"),
        "gcv": _kol(df, "Setting GCV RKS"),
        "vol": _kol(df, "Volume RKS"),
        "ring": _kol(df, "Ring PLTU"),
        "pltu": _kol(df, "K. PLTU", "PLTU"),
        "durasi": _kol(df, "Durasi Pengiriman"),
        "metode": _kol(df, "Jenis RKS"),
        "mitra": _kol(df, "Potential Mitra"),
        "status": _kol(df, "Latest Status"),
        "tgl_status": _kol(df, "Tanggal Latest Status"),
        "nodin_out": _kol(df, "Nomor Nodin Keluar"),
        "ket": _kol(df, "Keterangan"),
    }
    hasil = []
    for _, r in df.iterrows():
        nodin = teks(_ambil(r, c["nodin"]))
        if not nodin:
            continue
        mol = teks(_ambil(r, c["mol"])) or "Molekul"
        status = _STATUS_RKS.get((teks(_ambil(r, c["status"])) or "").lower(), teks(_ambil(r, c["status"])))
        jenis = teks(_ambil(r, c["jenis"]))
        durasi = olah.bilangan_bulat(_ambil(r, c["durasi"]))
        rec = {
            "kategori": "Non Molekul" if "non" in mol.lower() else "Molekul",
            "metode": olah.rapikan_metode(_ambil(r, c["metode"])),
            "pltu": teks(_ambil(r, c["pltu"])),
            "pekerjaan": teks(_ambil(r, c["kerja"])),
            "jenis_biomassa": None if (jenis or "").lower() == "lainnya" else jenis,
            "gcv": angka(_ambil(r, c["gcv"])),
            "moda_transportasi": teks(_ambil(r, c["ring"])),
            "volume_pengadaan": angka(_ambil(r, c["vol"])),
            "jangka_waktu": f"{durasi} hari" if durasi else None,
            "calon_penyedia": teks(_ambil(r, c["mitra"])),
            "tanggal_tor": tanggal(_ambil(r, c["tgl"])),
            "nomor_nodin_tor": nodin,
            "pic_rks": olah.rapikan_pic(_ambil(r, c["pic"])),
            "status_rks": status or "On Progress",
            "keterangan_rks": teks(_ambil(r, c["ket"])),
        }
        if status == "Sent to Laksdan":
            rec["tanggal_nodin_rks"] = tanggal(_ambil(r, c["tgl_status"]))
            rec["nomor_nodin_rks"] = teks(_ambil(r, c["nodin_out"]))
        if rec["calon_penyedia"] and rec["metode"] == "Tender Terbuka":
            rec["calon_penyedia"] = None
        hasil.append(rec)
    return hasil


# ---------------------------------------------------------------------------
# 2. Rencana Pengadaan Biomassa
# ---------------------------------------------------------------------------
_SHEET_RENCANA = [
    (r"^ts\b", "Molekul", "Tender Terbatas"),
    (r"^tt\b", "Molekul", "Tender Terbuka"),
    (r"^tl\b", "Molekul", "Penunjukan Langsung"),
    (r"^pl\b", "Molekul", "Pengadaan Langsung"),
    (r"^beyond", "Beyond kWh", None),
    (r"^non biomassa", "Non Molekul", None),
]
_STATUS_RENCANA = {
    "terkontrak": "Terkontrak",
    "gagal": "Gagal",
    "hold": "Hold",
    "cancel": "Batal",
    "batal": "Batal",
}


def baca_rencana(isi: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(isi), read_only=True)
    sheets = wb.sheetnames
    wb.close()
    hasil = []
    for s in sheets:
        cocok = [(kat, met) for pola, kat, met in _SHEET_RENCANA if re.search(pola, s.strip().lower())]
        if not cocok:
            continue
        kat, met = cocok[0]
        th = re.search(r"(20\d\d)", s)
        th = int(th.group(1)) if th else None
        df = _baca_sheet(isi, s, "Status", maks_kolom=40)
        c = {
            "no": _kol(df, "No."),
            "pltu": _kol(df, "Lokasi PLTU", "Lokasi Penerimaan"),
            "kerja": _kol(df, "Pekerjaan"),
            "genco": _kol(df, "Genco"),
            "jenis": _kol(df, "Jenis Pengadaan", "Jenis"),
            "vol": _kol(df, "Volume"),
            "gcv": _kol(df, "GCV"),
            "jw": _kol(df, "Jangka Waktu"),
            "moda": _kol(df, "Transportasi"),
            "sumber": _kol(df, "Limbah/Fasprod"),
            "tgl_rks": _kol(df, "Tgl RKS"),
            "no_rks": _kol(df, "No. RKS"),
            "tgl_nodin": _kol(df, "Tgl Nodin"),
            "nodin": _kol(df, "Nomor Nodin"),
            "due": _kol(df, "Due Date Terkontrak", "Due Date Kontrak"),
            "status": _kol(df, "Status"),
            "ket": _kol(df, "Keterangan"),
            "pic": _kol(df, "PIC"),
            "tgl_kontrak": _kol(df, "Tgl Kontrak"),
            "no_kontrak": _kol(df, "No. Kontrak"),
            "vol_kontrak": _kol(df, "Volume terkontrak"),
            "penyedia": _kol(df, "Calon Pemasok", "Calon Penyedia", "Mitra Pemasok", "Mitra"),
        }
        for _, r in df.iterrows():
            no = _ambil(r, c["no"])
            pltu = teks(_ambil(r, c["pltu"]))
            kerja = teks(_ambil(r, c["kerja"])) if kat == "Non Molekul" else None
            if not isinstance(no, (int, float)) or kosong(no):
                continue
            if not (pltu or kerja):
                continue
            genco = teks(_ambil(r, c["genco"]))
            if genco and (genco.lower() == "total" or re.fullmatch(r"\d+", genco)):
                continue
            st_raw = (teks(_ambil(r, c["status"])) or "").lower()
            rec = {
                "tahun": th,
                "kategori": kat,
                "metode": met,
                "pltu": pltu if kat != "Non Molekul" else None,
                "pekerjaan": kerja,
                "genco": olah.rapikan_genco(genco),
                "jenis_biomassa": teks(_ambil(r, c["jenis"])) if kat != "Non Molekul" else None,
                "volume_pengadaan": angka(_ambil(r, c["vol"])),
                "gcv": angka(_ambil(r, c["gcv"])),
                "jangka_waktu": teks(_ambil(r, c["jw"])),
                "moda_transportasi": teks(_ambil(r, c["moda"])),
                "sumber_biomassa": {"limbah": "Limbah", "fasprod": "Fasilitas Produksi"}.get(
                    (teks(_ambil(r, c["sumber"])) or "").lower(), teks(_ambil(r, c["sumber"]))),
                "calon_penyedia": teks(_ambil(r, c["penyedia"])),
                "tanggal_rks": tanggal(_ambil(r, c["tgl_rks"])),
                "nomor_rks": teks(_ambil(r, c["no_rks"])),
                "tanggal_nodin_rks": tanggal(_ambil(r, c["tgl_nodin"])),
                "nomor_nodin_rks": teks(_ambil(r, c["nodin"])),
                "due_date": tanggal(_ambil(r, c["due"])),
                "pic_pengadaan": olah.rapikan_pic(_ambil(r, c["pic"])),
                "keterangan_pengadaan": teks(_ambil(r, c["ket"])),
                "_status": _STATUS_RENCANA.get(st_raw),
                "_proses": st_raw == "proses",
                "_rencana": st_raw == "rencana",
            }
            if rec["_status"] == "Terkontrak":
                rec["tanggal_kontrak"] = tanggal(_ambil(r, c["tgl_kontrak"]))
                rec["nomor_kontrak"] = teks(_ambil(r, c["no_kontrak"]))
                rec["volume_kontrak"] = angka(_ambil(r, c["vol_kontrak"]))
                if met in ("Pengadaan Langsung", "Penunjukan Langsung") or kat != "Molekul":
                    rec["mitra_pemasok"] = rec["calon_penyedia"]
            if rec["nomor_nodin_rks"] or rec["nomor_rks"]:
                rec["status_rks"] = "Sent to Laksdan"
            hasil.append(rec)
    return hasil


# ---------------------------------------------------------------------------
# 3. Rekap Kontrak Biomassa
# ---------------------------------------------------------------------------
def baca_kontrak(isi: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(isi), read_only=True)
    sheets = wb.sheetnames
    wb.close()
    hasil, sudah = [], set()
    for s in sheets:
        sl = s.strip().lower()
        if re.fullmatch(r"terkontrak \d{4}", sl):
            kat = "Molekul"
        elif sl.startswith("kontrak non molekul"):
            kat = "Non Molekul"
        else:
            continue
        df = _baca_sheet(isi, s, "No Kontrak", maks_kolom=32)
        c = {
            "pltu": _kol(df, "Unit PLTU"),
            "genco": _kol(df, "Genco"),
            "mitra": _kol(df, "Mitra Pemasok", "Penyedia Barang/Jasa"),
            "kerja": _kol(df, "Pekerjaan"),
            "jenis_kerja": _kol(df, "Jenis Pekerjaan"),
            "spk": _kol(df, "SPK/Pj/ KHS", "SPK/Pj"),
            "nomor": _kol(df, "No Kontrak"),
            "tgl": _kol(df, "Tgl Kontrak"),
            "jw": _kol(df, "Jangka Waktu"),
            "jenis": _kol(df, "Jenis Biomassa"),
            "gcv": _kol(df, "GCV"),
            "vol": _kol(df, "Volume"),
            "moda": _kol(df, "Moda Transportasi"),
            "metode": _kol(df, "Metode Pengadaan"),
            "pic": _kol(df, "Draft"),
        }
        for _, r in df.iterrows():
            nomor = teks(_ambil(r, c["nomor"]))
            mitra = teks(_ambil(r, c["mitra"]))
            if not nomor or not mitra:
                continue
            kunci = re.sub(r"\s", "", nomor).lower()
            if kunci in sudah:
                continue
            sudah.add(kunci)
            spk = (teks(_ambil(r, c["spk"])) or "").upper()
            metode = olah.rapikan_metode(_ambil(r, c["metode"]))
            if not metode and kat == "Molekul" and (spk == "SPK" or ".SPK/" in nomor.upper()):
                metode = "Pengadaan Langsung"
            jw = _ambil(r, c["jw"])
            jw_txt = teks(jw)
            if isinstance(jw, (int, float)) and not kosong(jw):
                jw_txt = f"{int(jw)} hari" if jw > 12 else f"{int(jw)} tahun"
            hasil.append({
                "kategori": kat,
                "metode": metode,
                "pltu": teks(_ambil(r, c["pltu"])) if kat == "Molekul" else None,
                "pekerjaan": teks(_ambil(r, c["kerja"])) if kat == "Non Molekul" else None,
                "genco": olah.rapikan_genco(_ambil(r, c["genco"])),
                "jenis_biomassa": teks(_ambil(r, c["jenis"])),
                "gcv": angka(_ambil(r, c["gcv"])),
                "jangka_waktu": jw_txt,
                "moda_transportasi": teks(_ambil(r, c["moda"])),
                "mitra_pemasok": mitra,
                "nomor_kontrak": nomor,
                "volume_kontrak": angka(_ambil(r, c["vol"])),
                "tanggal_kontrak": tanggal(_ambil(r, c["tgl"])),
                "pic_pengadaan": olah.rapikan_pic(_ambil(r, c["pic"])),
            })
    return hasil


# ---------------------------------------------------------------------------
# Penggabungan
# ---------------------------------------------------------------------------
KOLOM_DATA = [k for k, _, _, _ in K.KOLOM]


class Penggabung:
    """Menggabungkan baris dari file sumber ke data yang sudah ada."""

    def __init__(self, data_lama: pd.DataFrame):
        self.recs = []
        self.asli = {}
        for r in data_lama.to_dict("records"):
            r = {k: (None if kosong(r.get(k)) and K.TIPE.get(k) != "num" else r.get(k)) for k in ["id"] + KOLOM_DATA}
            for k in KOLOM_DATA:
                if K.TIPE[k] == "date":
                    r[k] = tanggal(r[k])
                elif K.TIPE[k] == "num":
                    r[k] = angka(r[k])
            self.recs.append(r)
            self.asli[r["id"]] = dict(r)
        self.log = {"rks_baru": 0, "rks_cocok": 0, "rencana_baru": 0, "rencana_cocok": 0,
                    "kontrak_baru": 0, "kontrak_cocok": 0, "kontrak_sudah_ada": 0}

    # -- util ---------------------------------------------------------------
    @staticmethod
    def _isi(rec, data, timpa=()):
        for k, v in data.items():
            if k.startswith("_") or kosong(v):
                continue
            if k in timpa or kosong(rec.get(k)):
                rec[k] = v

    def _baru(self, data, sumber):
        rec = {k: None for k in ["id"] + KOLOM_DATA}
        self._isi(rec, data)
        rec["_sumber"] = sumber
        self.recs.append(rec)
        return rec

    # -- RKS ----------------------------------------------------------------
    def gabung_rks(self, baris):
        terpakai = set()
        idx = {}
        for r in self.recs:
            idx.setdefault(olah.kunci_nodin(r.get("nomor_nodin_tor")), []).append(r)
        for b in baris:
            k = olah.kunci_nodin(b.get("nomor_nodin_tor"))
            ada = [r for r in idx.get(k, []) if self._sama_rks(r, b)]
            # satu nodin bisa punya beberapa baris RKS: pasangkan ke data yang belum dipakai baris lain
            # satu Nodin TOR bisa punya beberapa baris RKS: pasangkan ke data yang belum dipakai baris lain,
            # utamakan yang Nomor Nodin RKS / volumenya sama
            ada = [r for r in ada if id(r) not in terpakai]
            ada.sort(key=lambda r: (olah.kunci_nodin(r.get("nomor_nodin_rks")) != olah.kunci_nodin(b.get("nomor_nodin_rks")),
                                    not _sama(r.get("volume_pengadaan"), b.get("volume_pengadaan"))))
            if ada:
                terpakai.add(id(ada[0]))
                # Monitoring RKS Rendan = sumber utama kolom RKS: nilai terbaru di Excel menimpa yang lama
                self._isi(ada[0], b, timpa=("status_rks", "pic_rks", "keterangan_rks", "tanggal_nodin_rks",
                                            "nomor_nodin_rks"))
                self.log["rks_cocok"] += 1
            else:
                rec = self._baru(b, "RKS")
                terpakai.add(id(rec))
                idx.setdefault(k, []).append(rec)
                self.log["rks_baru"] += 1

    @staticmethod
    def _sama_rks(r, b):
        if olah.kunci_pltu(r.get("pltu")) != olah.kunci_pltu(b.get("pltu")):
            return False
        if olah.kunci_jenis(r.get("jenis_biomassa")) != olah.kunci_jenis(b.get("jenis_biomassa")) and \
                r.get("jenis_biomassa") and b.get("jenis_biomassa"):
            return False
        if olah.kunci_mitra(r.get("pekerjaan"))[:20] != olah.kunci_mitra(b.get("pekerjaan"))[:20]:
            return False
        if b.get("calon_penyedia") and r.get("calon_penyedia"):
            return olah.mitra_mirip(r["calon_penyedia"], b["calon_penyedia"])
        return not b.get("calon_penyedia") or not r.get("calon_penyedia")

    # -- Rencana ------------------------------------------------------------
    def gabung_rencana(self, baris):
        self._dipakai = set()
        for b in baris:
            cands = self._cari_rencana(b) or self._cari_rencana_identik(b)
            st_ = b.get("_status")
            if cands:
                self.log["rencana_cocok"] += 1
                for rec in cands:
                    self._dipakai.add(id(rec))
                    self._isi(rec, b, timpa=("tahun", "pic_pengadaan", "due_date", "status_rks"))
                    if st_ and rec.get("tahapan") != "Terkontrak":
                        rec["tahapan"] = st_
                    if b.get("metode"):
                        rec["metode"] = b["metode"]
            else:
                self.log["rencana_baru"] += 1
                rec = self._baru(b, "Rencana")
                self._dipakai.add(id(rec))
                if st_:
                    rec["tahapan"] = st_

    def _cari_rencana(self, b):
        n = olah.kunci_nodin(b.get("nomor_nodin_rks"))
        rks = re.sub(r"\s", "", (b.get("nomor_rks") or "")).lower()
        langsung = b.get("metode") in ("Pengadaan Langsung", "Penunjukan Langsung") or b["kategori"] != "Molekul"

        def objek_cocok(r):
            if b["kategori"] == "Non Molekul":
                return r["kategori"] == "Non Molekul" and (
                    olah.mitra_mirip(r.get("calon_penyedia"), b.get("calon_penyedia"))
                    or olah.kunci_mitra(r.get("pekerjaan"))[:15] == olah.kunci_mitra(b.get("pekerjaan"))[:15] != "")
            if r["kategori"] == "Non Molekul":
                return False
            if not olah.pltu_cocok(r.get("pltu"), b.get("pltu")):
                return False
            if langsung and olah.mitra_mirip(r.get("calon_penyedia"), b.get("calon_penyedia")):
                return True  # mitra sama -> jenis boleh beda penulisan
            j1, j2 = olah.kunci_jenis(r.get("jenis_biomassa")), olah.kunci_jenis(b.get("jenis_biomassa"))
            return not (j1 and j2 and j1 != j2)

        def saring_mitra(cands):
            if langsung and b.get("calon_penyedia") and cands:
                pas = [r for r in cands if olah.mitra_mirip(r.get("calon_penyedia"), b["calon_penyedia"])]
                if pas:
                    return pas[:1]
                return [r for r in cands if not r.get("calon_penyedia")][:1]
            return cands[:1] if langsung else cands

        # (1) nomor nodin RKS / nomor RKS sama
        cands = []
        for r in self.recs:
            sama_nodin = n and olah.kunci_nodin(r.get("nomor_nodin_rks")) == n
            sama_rks = rks and re.sub(r"\s", "", (r.get("nomor_rks") or "")).lower() == rks
            if (sama_nodin or sama_rks) and objek_cocok(r):
                cands.append(r)
        cands = saring_mitra(cands)
        if cands:
            return cands
        # (2) cadangan: PLTU + jenis (+ mitra) sama & tanggal TOR sebelum Nodin RKS (maks 150 hari)
        acuan = b.get("tanggal_nodin_rks") or b.get("tanggal_rks")
        if not acuan:
            return []
        cands = []
        for r in self.recs:
            if id(r) in self._dipakai or not objek_cocok(r):
                continue
            if r.get("metode") and b.get("metode") and r["metode"] != b["metode"] and not (
                    r["metode"].startswith("Tender") and b["metode"].startswith("Tender")):
                continue
            if r.get("nomor_nodin_rks") and n and olah.kunci_nodin(r["nomor_nodin_rks"]) != n:
                # sudah punya nodin RKS lain -> hanya boleh kalau tanggalnya dekat
                t = tanggal(r.get("tanggal_nodin_rks"))
                batas = 45 if (langsung and olah.mitra_mirip(r.get("calon_penyedia"), b.get("calon_penyedia"))) else 10
                if not t or abs((t - acuan).days) > batas:
                    continue
            t0 = tanggal(r.get("tanggal_tor"))
            if not t0 or not (-5 <= (acuan - t0).days <= 150):
                continue
            cands.append(r)
        if cands:
            cands.sort(key=lambda r: (acuan - tanggal(r["tanggal_tor"])).days)
            return saring_mitra(cands)[:1]
        return []

    def _cari_rencana_identik(self, b):
        """Untuk upload ulang: baris Rencana yang dulu ditambahkan apa adanya."""
        for r in self.recs:
            if id(r) in getattr(self, "_dipakai", set()):
                continue
            if r.get("kategori") != b["kategori"] or r.get("metode") != b.get("metode"):
                continue
            if b["kategori"] == "Non Molekul":
                if olah.kunci_mitra(r.get("pekerjaan")) != olah.kunci_mitra(b.get("pekerjaan")):
                    continue
            elif olah.kunci_pltu(r.get("pltu")) != olah.kunci_pltu(b.get("pltu")) or \
                    olah.kunci_jenis(r.get("jenis_biomassa")) != olah.kunci_jenis(b.get("jenis_biomassa")):
                continue
            if olah.kunci_mitra(r.get("calon_penyedia")) != olah.kunci_mitra(b.get("calon_penyedia")):
                continue
            if not S_sama_angka(r.get("volume_pengadaan"), b.get("volume_pengadaan")):
                continue
            if r.get("tahun") and b.get("tahun") and r["tahun"] != b["tahun"]:
                continue
            t0, t1 = tanggal(r.get("tanggal_tor")), b.get("tanggal_nodin_rks") or b.get("tanggal_rks")
            if t0 and t1 and not (-5 <= (t1 - t0).days <= 200):
                continue
            if t0 and b.get("tahun") and t0.year < b["tahun"] - 1:
                continue
            return [r]
        return []

    # -- Kontrak ------------------------------------------------------------
    def gabung_kontrak(self, baris):
        for b in baris:
            nomor = re.sub(r"\s", "", b["nomor_kontrak"]).lower()
            if any(nomor in re.sub(r"\s", "", (r.get("nomor_kontrak") or "")).lower() for r in self.recs):
                self.log["kontrak_sudah_ada"] += 1
                continue
            rec = self._cari_kontrak(b)
            if rec is None:
                self.log["kontrak_baru"] += 1
                rec = self._baru({**b, "status_rks": "Sent to Laksdan",
                                  "volume_pengadaan": b.get("volume_kontrak"),
                                  "calon_penyedia": b.get("mitra_pemasok"),
                                  "keterangan_pengadaan": "Ditambahkan otomatis dari Rekap Kontrak"},
                                 "Kontrak")
                rec["tahapan"] = "Terkontrak"
                continue
            self.log["kontrak_cocok"] += 1
            self._tambah_kontrak(rec, b)

    @staticmethod
    def _tambah_kontrak(rec, b):
        if kosong(rec.get("nomor_kontrak")):
            rec["nomor_kontrak"] = b["nomor_kontrak"]
            rec["mitra_pemasok"] = b["mitra_pemasok"]
            rec["volume_kontrak"] = b.get("volume_kontrak")
        else:
            rec["nomor_kontrak"] = f"{rec['nomor_kontrak']}\n{b['nomor_kontrak']}"
            m = rec.get("mitra_pemasok") or ""
            if olah.kunci_mitra(b["mitra_pemasok"]) not in [olah.kunci_mitra(x) for x in m.split("\n")]:
                rec["mitra_pemasok"] = f"{m}\n{b['mitra_pemasok']}".strip()
            rec["volume_kontrak"] = (angka(rec.get("volume_kontrak")) or 0) + (b.get("volume_kontrak") or 0)
        tk = tanggal(rec.get("tanggal_kontrak"))
        if b.get("tanggal_kontrak") and (not tk or b["tanggal_kontrak"] < tk):
            rec["tanggal_kontrak"] = b["tanggal_kontrak"]
        rec["tahapan"] = "Terkontrak"
        for k in ("pic_pengadaan", "genco", "metode", "jangka_waktu", "gcv", "moda_transportasi"):
            if kosong(rec.get(k)) and not kosong(b.get(k)):
                rec[k] = b[k]
        if kosong(rec.get("status_rks")) or rec.get("status_rks") == "On Progress":
            rec["status_rks"] = "Sent to Laksdan"

    def _cari_kontrak(self, b):
        tk = b.get("tanggal_kontrak")

        def mulai(r):
            return tanggal(r.get("tanggal_nodin_rks")) or tanggal(r.get("tanggal_rks")) or tanggal(r.get("tanggal_tor"))

        def waktu_ok(r, maks):
            m = mulai(r)
            if not tk or not m:
                return False
            return -7 <= (tk - m).days <= maks

        if b["kategori"] == "Non Molekul":
            for r in self.recs:
                if r["kategori"] == "Non Molekul" and olah.mitra_mirip(r.get("calon_penyedia"), b["mitra_pemasok"]):
                    return r
            return None

        pltu_ok = [r for r in self.recs if r["kategori"] != "Non Molekul" and olah.pltu_cocok(r.get("pltu"), b.get("pltu"))
                   and r.get("status_rks") != "Batal" and r.get("tahapan") not in ("Gagal", "Batal")]
        # (a) Pengadaan/Penunjukan langsung: cocokkan nama mitra
        pas = [r for r in pltu_ok if olah.mitra_mirip(r.get("calon_penyedia"), b["mitra_pemasok"]) and waktu_ok(r, 240)]
        if pas:
            belum = [r for r in pas if kosong(r.get("nomor_kontrak"))]
            pilih = belum or []
            if pilih:
                return max(pilih, key=lambda r: mulai(r))
        # (b) Tender: PLTU + jenis biomassa sama, RKS sebelum tanggal kontrak
        kj = olah.kunci_jenis(b.get("jenis_biomassa"))
        tender = [r for r in pltu_ok if r.get("metode") in ("Tender Terbuka", "Tender Terbatas")
                  and (not kj or not olah.kunci_jenis(r.get("jenis_biomassa")) or olah.kunci_jenis(r.get("jenis_biomassa")) == kj)
                  and waktu_ok(r, 365)]
        if b.get("metode") in ("Pengadaan Langsung",):
            tender = []
        if tender:
            return max(tender, key=lambda r: mulai(r))
        return None

    # -- akhir --------------------------------------------------------------
    def tandai_perlu_dicek(self):
        th_ini = date.today().year
        for r in self.recs:
            if not r.get("tahun"):
                r["tahun"] = olah.tahun_otomatis(r)
            if r.get("status_rks") != "Sent to Laksdan" or not kosong(r.get("tahapan")):
                continue
            mulai = tanggal(r.get("tanggal_nodin_rks")) or tanggal(r.get("tanggal_tor"))
            basi = mulai is not None and (date.today() - mulai).days > 120
            if basi or (r.get("tahun") or th_ini) < th_ini:
                r["tahapan"] = "Perlu Dicek"

    def hasil(self):
        """-> (baris_baru: list[dict], perubahan: {id: {kolom: nilai}})"""
        baru, ubah = [], {}
        for r in self.recs:
            if not r.get("tahun"):
                r["tahun"] = olah.tahun_otomatis(r)
            if kosong(r.get("due_date")) and r.get("tahapan") != "Terkontrak":
                r["due_date"] = olah.due_date_otomatis(r)
            bersih = {k: r.get(k) for k in KOLOM_DATA}
            if r.get("id") is None:
                baru.append(bersih)
            else:
                lama = self.asli[r["id"]]
                beda = {k: v for k, v in bersih.items() if not _sama(v, lama.get(k))}
                if beda:
                    ubah[r["id"]] = beda
        return baru, ubah


def S_sama_angka(a, b):
    a, b = angka(a), angka(b)
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) < 0.5


def _sama(a, b):
    if kosong(a) and kosong(b):
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return str(a) == str(b)


def gabungkan(data_lama: pd.DataFrame, file_rks=None, file_rencana=None, file_kontrak=None):
    """Urutan penting: RKS dulu, lalu Rencana, lalu Kontrak."""
    g = Penggabung(data_lama)
    if file_rks:
        g.gabung_rks(baca_rks(file_rks))
    if file_rencana:
        g.gabung_rencana(baca_rencana(file_rencana))
    if file_kontrak:
        g.gabung_kontrak(baca_kontrak(file_kontrak))
    g.tandai_perlu_dicek()
    baru, ubah = g.hasil()
    return baru, ubah, g.log


# ---------------------------------------------------------------------------
# 4. File template (hasil download dari website)
# ---------------------------------------------------------------------------
def baca_template(isi: bytes, data_lama: pd.DataFrame):
    """-> (baris_baru, perubahan, jumlah_baris_dibaca)"""
    xl = pd.ExcelFile(io.BytesIO(isi))
    sheet = "Data" if "Data" in xl.sheet_names else xl.sheet_names[0]
    raw = pd.read_excel(xl, sheet_name=sheet, header=None)
    h = 0
    for i in range(min(6, len(raw))):
        if "PLTU / Lokasi" in [str(v).strip() for v in raw.iloc[i].tolist()]:
            h = i
            break
    df = pd.read_excel(xl, sheet_name=sheet, header=h)
    label_ke_kunci = {lab: k for k, lab, _, _ in K.KOLOM}
    label_ke_kunci["ID"] = "id"
    df = df.rename(columns=lambda c: label_ke_kunci.get(str(c).strip(), None))
    df = df[[c for c in df.columns if c is not None]]
    df = df.loc[:, ~df.columns.duplicated()]
    lama = {int(r["id"]): r for r in data_lama.to_dict("records")} if not data_lama.empty else {}
    baru, ubah = [], {}
    n = 0
    for r in df.to_dict("records"):
        isi_ada = [k for k in KOLOM_DATA if k in r and not kosong(r[k])]
        if not isi_ada:
            continue
        n += 1
        rr = olah.rapikan_baris({k: r[k] for k in KOLOM_DATA if k in r})
        id_ = olah.bilangan_bulat(r.get("id"))
        if id_ and id_ in lama:
            l_ = olah.rapikan_baris({k: lama[id_].get(k) for k in rr})
            beda = {k: v for k, v in rr.items() if not _sama(v, l_.get(k))}
            if beda:
                ubah[id_] = beda
        else:
            baru.append(rr)
    return baru, ubah, n
