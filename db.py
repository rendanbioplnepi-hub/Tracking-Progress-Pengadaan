"""Penyimpanan data bersama (database).

- Di Streamlit Cloud: database Postgres gratis dari Supabase
  (alamatnya ditaruh di Secrets: [database] url = "postgresql://...").
- Kalau alamat database belum diisi: memakai file lokal `data_lokal.db`
  (hanya untuk coba-coba di laptop; TIDAK permanen di Streamlit Cloud).
"""
from datetime import datetime, timezone, timedelta

import pandas as pd
from sqlalchemy import (Column, Date, Float, Integer, MetaData, String, Table, Text,
                        create_engine, delete, insert, inspect, select, update)

import konfigurasi as K
import olah

TABEL = "pengadaan"
WIB = timezone(timedelta(hours=7))

_TIPE_SQL = {"text": Text, "pilih": String(200), "num": Float, "date": Date, "int": Integer}

metadata = MetaData()
tabel = Table(
    TABEL,
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    *[Column(k, _TIPE_SQL[t]) for k, _, t, _ in K.KOLOM],
    Column("diubah_oleh", String(100)),
    Column("diubah_pada", String(40)),
)

SEMUA_KOLOM = [c.name for c in tabel.columns]

# Tabel DRP (Dokumen Rencana Pengadaan) per tahun: dibuat otomatis
tabel_drp = Table(
    "drp",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("tahun", Integer),
    Column("no", Integer),
    Column("kategori", String(30)),
    Column("jenis", Text),
    Column("lokasi", Text),
    Column("genco", String(60)),
    Column("gcv", Float),
    Column("sumber", Text),
    Column("moda", Text),
    Column("volume", Float),
    Column("jangka_bulan", Float),
    Column("waktu_kebutuhan", Date),
    Column("metode", String(60)),
    Column("pagu", Float),
)

# Tabel riwayat: dibuat otomatis, tidak perlu setting apa pun di Supabase
riwayat = Table(
    "riwayat",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("waktu", String(40)),          # WIB, "2026-12-03 17:45"
    Column("nama", String(100)),
    Column("aksi", String(30)),           # Tambah / Ubah / Hapus / Hapus semua
    Column("cara", String(200)),          # Form / Tabel / Upload Excel: nama file
    Column("id_pengadaan", Integer),
    Column("pengadaan", Text),
    Column("kolom", String(100)),
    Column("sebelum", Text),
    Column("sesudah", Text),
)


def buat_engine(url: str | None):
    if url:
        url = url.strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        eng = create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2)
    else:
        eng = create_engine("sqlite:///data_lokal.db")
    metadata.create_all(eng)  # bikin tabel otomatis kalau belum ada
    _tambah_kolom_baru(eng)
    return eng


def _tambah_kolom_baru(eng):
    """Kalau nanti ada kolom baru di konfigurasi.py, tambahkan ke tabel lama."""
    for t in (tabel, riwayat, tabel_drp):
        ada = {c["name"] for c in inspect(eng).get_columns(t.name)}
        with eng.begin() as con:
            for col in t.columns:
                if col.name not in ada:
                    tipe = col.type.compile(dialect=eng.dialect)
                    con.exec_driver_sql(f'ALTER TABLE {t.name} ADD COLUMN "{col.name}" {tipe}')


def _cap_waktu():
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M")


def baca_semua(eng) -> pd.DataFrame:
    with eng.connect() as con:
        rows = con.execute(select(tabel).order_by(tabel.c.id)).mappings().all()
    df = pd.DataFrame(rows, columns=SEMUA_KOLOM)
    return df


# ---------------------------------------------------------------------------
# Riwayat perubahan (siapa mengubah apa, kapan)
# ---------------------------------------------------------------------------
def _ringkas(r: dict) -> str:
    """Nama singkat pengadaan untuk riwayat, misal 'PLTU SANGGAU · Cangkang Sawit · PT ABC'."""
    bagian = [r.get("pltu") or r.get("pekerjaan"), r.get("jenis_biomassa"), r.get("calon_penyedia"), r.get("tahun")]
    return " · ".join(str(b) for b in bagian if b not in (None, "") and not (isinstance(b, float) and pd.isna(b)))[:250]


def _teks_nilai(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)[:1000]


def _catat(con, baris_log: list[dict]):
    if baris_log:
        con.execute(insert(riwayat), baris_log)


def baca_riwayat(eng, batas: int = 5000) -> pd.DataFrame:
    with eng.connect() as con:
        rows = con.execute(select(riwayat).order_by(riwayat.c.id.desc()).limit(batas)).mappings().all()
    return pd.DataFrame(rows, columns=[c.name for c in riwayat.columns])


def tambah(eng, baris: list[dict], oleh: str, cara: str = "Form") -> int:
    if not baris:
        return 0
    data = []
    waktu = _cap_waktu()
    for r in baris:
        r = olah.rapikan_baris(r)
        if not r.get("tahun"):
            r["tahun"] = olah.tahun_otomatis(r)
        r["diubah_oleh"] = oleh
        r["diubah_pada"] = waktu
        data.append(r)
    with eng.begin() as con:
        ids = con.execute(insert(tabel).returning(tabel.c.id), data).scalars().all()
        _catat(con, [{"waktu": waktu, "nama": oleh, "aksi": "Tambah", "cara": cara, "id_pengadaan": i,
                      "pengadaan": _ringkas(r), "kolom": None, "sebelum": None, "sesudah": None}
                     for i, r in zip(ids, data)])
    return len(data)


def ubah(eng, perubahan: dict[int, dict], oleh: str, cara: str = "Form") -> int:
    """perubahan = {id: {kolom: nilai_baru, ...}} — hanya kolom yang berubah."""
    if not perubahan:
        return 0
    n = 0
    waktu = _cap_waktu()
    with eng.begin() as con:
        lama = {r["id"]: dict(r) for r in con.execute(
            select(tabel).where(tabel.c.id.in_([int(i) for i in perubahan]))).mappings()}
        log = []
        for id_, r in perubahan.items():
            id_ = int(id_)
            r = olah.rapikan_baris(r)
            l_ = lama.get(id_)
            if not r or l_ is None:
                continue
            beda = {k: v for k, v in r.items() if _teks_nilai(v) != _teks_nilai(l_.get(k))}
            if not beda:
                continue
            for k, v in beda.items():
                log.append({"waktu": waktu, "nama": oleh, "aksi": "Ubah", "cara": cara, "id_pengadaan": id_,
                            "pengadaan": _ringkas({**l_, **beda}), "kolom": K.LABEL.get(k, k),
                            "sebelum": _teks_nilai(l_.get(k)), "sesudah": _teks_nilai(v)})
            beda["diubah_oleh"] = oleh
            beda["diubah_pada"] = waktu
            con.execute(update(tabel).where(tabel.c.id == id_).values(**beda))
            n += 1
        _catat(con, log)
    return n


def hapus(eng, ids: list[int], oleh: str = "-", cara: str = "Form") -> int:
    if not ids:
        return 0
    ids = [int(i) for i in ids]
    waktu = _cap_waktu()
    with eng.begin() as con:
        lama = con.execute(select(tabel).where(tabel.c.id.in_(ids))).mappings().all()
        res = con.execute(delete(tabel).where(tabel.c.id.in_(ids)))
        _catat(con, [{"waktu": waktu, "nama": oleh, "aksi": "Hapus", "cara": cara, "id_pengadaan": r["id"],
                      "pengadaan": _ringkas(dict(r)), "kolom": None, "sebelum": None, "sesudah": None}
                     for r in lama])
    return res.rowcount or 0


def hapus_semua(eng, oleh: str = "-") -> int:
    with eng.begin() as con:
        res = con.execute(delete(tabel))
        _catat(con, [{"waktu": _cap_waktu(), "nama": oleh, "aksi": "Hapus semua", "cara": "Upload & Download",
                      "id_pengadaan": None, "pengadaan": f"{res.rowcount or 0} baris dihapus",
                      "kolom": None, "sebelum": None, "sesudah": None}])
    return res.rowcount or 0


# ---------------------------------------------------------------------------
# DRP
# ---------------------------------------------------------------------------
def baca_drp(eng) -> pd.DataFrame:
    with eng.connect() as con:
        rows = con.execute(select(tabel_drp).order_by(tabel_drp.c.tahun, tabel_drp.c.no)).mappings().all()
    return pd.DataFrame(rows, columns=[c.name for c in tabel_drp.columns])


def ganti_drp(eng, tahun: int, baris: list[dict], oleh: str, cara: str) -> int:
    """Ganti seluruh DRP satu tahun dengan baris baru (pemutakhiran DRP)."""
    kolom = [c.name for c in tabel_drp.columns if c.name != "id"]
    data = [{k: r.get(k) for k in kolom} | {"tahun": int(tahun)} for r in baris]
    with eng.begin() as con:
        lama = con.execute(delete(tabel_drp).where(tabel_drp.c.tahun == int(tahun))).rowcount or 0
        if data:
            con.execute(insert(tabel_drp), data)
        vol = sum((r.get("volume") or 0) for r in data)
        _catat(con, [{"waktu": _cap_waktu(), "nama": oleh, "aksi": "Ganti DRP", "cara": cara[:200],
                      "id_pengadaan": None, "pengadaan": f"DRP {tahun}",
                      "kolom": "Paket / Volume DRP",
                      "sebelum": f"{lama} paket", "sesudah": f"{len(data)} paket, " + f"{vol:,.0f} MT".replace(",", ".")}])
    return len(data)
