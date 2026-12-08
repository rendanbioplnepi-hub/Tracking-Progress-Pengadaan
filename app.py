"""Website Tracking Progress Pengadaan Biomassa.

Jalankan di laptop:   streamlit run app.py
Password & alamat database diatur di .streamlit/secrets.toml (lihat README).
"""
import hashlib
import hmac
import io
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

import db
import drp as D
import ekspor
import kinerja as KJ
import konfigurasi as K
import olah
import sumber_excel as S
import tampilan as T

VERSI_KODE = "8 Des 2026 · v15"  # dinaikkan setiap ada update kode, untuk cek apakah website sudah memakai kode terbaru

st.set_page_config(page_title="Tracking Pengadaan Biomassa", page_icon="📋", layout="wide")
T.pasang_gaya()


# ---------------------------------------------------------------------------
# Secrets & login
# ---------------------------------------------------------------------------
def rahasia(kunci, bawaan=None):
    try:
        bagian = kunci.split(".")
        v = st.secrets
        for b in bagian:
            v = v[b]
        return v
    except Exception:
        return bawaan


def login():
    if st.session_state.get("masuk"):
        return True
    T.banner("📋 Tracking Progress Pengadaan Biomassa", "Rendan & Laksdan Biomassa · masuk untuk mulai", "hijau")
    # password juga dicari di bawah [database], kalau baris password tidak sengaja ditaruh di bawah judul itu
    pw_benar = rahasia("password") or rahasia("database.password")
    pw_lihat = rahasia("password_view") or rahasia("database.password_view")  # akun "lihat saja" (opsional)
    pw_benar = str(pw_benar).strip() if pw_benar else None
    pw_lihat = str(pw_lihat).strip() if pw_lihat else None
    if not pw_benar:
        # AMAN: tanpa password di Secrets, website DIKUNCI (tidak pernah terbuka tanpa password)
        st.error("🔒 Website dikunci karena password belum diatur di **Secrets**. Admin: buka share.streamlit.io → "
                 "app ini → ⋮ → **Settings → Secrets**, lalu tulis `password = \"...\"` di **baris paling atas** "
                 "(di atas `[database]`), simpan, dan tunggu ±1 menit.")
        st.stop()
    with st.form("login"):
        nama = st.text_input("Nama Anda (wajib)",
                             help="Dicatat di Riwayat Update setiap kali Anda mengubah data.")
        pw = st.text_input("Password", type="password")
        ok = st.form_submit_button("Masuk", type="primary")
    if ok:
        if hmac.compare_digest(pw.encode(), pw_benar.encode()):
            peran = "editor"
        elif pw_lihat and hmac.compare_digest(pw.encode(), pw_lihat.encode()):
            peran = "view"
        else:
            peran = None
        if peran is None:
            st.error("Password salah.")
        elif len(nama.strip()) < 3:
            st.error("Nama wajib diisi (minimal 3 huruf) supaya tercatat di riwayat update.")
        else:
            st.session_state["masuk"] = True
            st.session_state["peran"] = peran
            st.session_state["nama"] = " ".join(nama.split()).title() if nama.strip().islower() else " ".join(nama.split())
            st.rerun()
    return False


if not login():
    st.stop()

NAMA = st.session_state["nama"]
BISA_EDIT = st.session_state.get("peran", "editor") == "editor"  # False = akun lihat saja (view only)


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Menghubungkan ke database…")
def ambil_engine(url):
    return db.buat_engine(url)


DB_URL = rahasia("database.url")
try:
    ENGINE = ambil_engine(DB_URL)
except Exception as e:  # tampilkan pesan yang mudah dipahami
    st.error("Gagal terhubung ke database. Cek lagi isi `[database] url` di Secrets.")
    st.exception(e)
    st.stop()


@st.cache_data(ttl=60, show_spinner=False)
def muat_data(_engine, versi):
    return db.baca_semua(_engine)


@st.cache_data(ttl=60, show_spinner=False)
def muat_riwayat(_engine, versi):
    return db.baca_riwayat(_engine)


def versi_data():
    return st.session_state.setdefault("versi", 0)


@st.cache_data(ttl=60, show_spinner=False)
def muat_drp(_engine, versi):
    return db.baca_drp(_engine)


def data_berubah():
    st.session_state["versi"] = versi_data() + 1
    muat_data.clear()
    muat_riwayat.clear()
    muat_drp.clear()


DATA = olah.lengkapi(muat_data(ENGINE, versi_data()))


# ---------------------------------------------------------------------------
# Sidebar: menu & filter
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(f"## 🌿 Tracking Pengadaan\nHalo, **{NAMA}** 👋")
    st.caption(f"Versi kode: {VERSI_KODE}")
    st.markdown('<span style="background:#FFFFFF;color:#0B5D45;border-radius:999px;padding:3px 12px;font-weight:700;'
                f'font-size:0.85rem">{"✏️ Editor (bisa ubah data)" if BISA_EDIT else "👁️ Lihat saja (view only)"}</span>',
                unsafe_allow_html=True)
    if not DB_URL:
        st.warning("Mode coba (database lokal). Data **tidak permanen** di Streamlit Cloud. "
                   "Isi `[database] url` di Secrets supaya data tersimpan & bisa dipakai bersama.")
    daftar_menu = ["📊 Ringkasan", "📋 Tracking", "👥 Per PIC", "⏱️ Hari Terkontrak", "🎯 DRP vs Realisasi",
                   "✏️ Tambah / Ubah", "📤 Upload & Download", "🕘 Riwayat Update"]
    if not BISA_EDIT:
        daftar_menu = [m for m in daftar_menu if m != "✏️ Tambah / Ubah"]
        daftar_menu = [("⬇️ Download" if m == "📤 Upload & Download" else m) for m in daftar_menu]
    menu = st.radio("Menu", daftar_menu, label_visibility="collapsed")
    st.divider()
    st.markdown("**Filter**")
    tahun_ada = sorted({int(t) for t in DATA["tahun"].dropna()}, reverse=True) if not DATA.empty else []
    th_ini = date.today().year
    bawaan = [th_ini] if th_ini in tahun_ada else tahun_ada[:1]
    pilih_tahun = st.multiselect("Tahun", tahun_ada, default=bawaan, placeholder="Semua tahun")
    pilih_genco = st.multiselect("Genco", sorted(DATA["genco"].dropna().unique()) if not DATA.empty else [],
                                 placeholder="Semua genco")
    pilih_status = st.multiselect("Status", K.STATUS_URUT, placeholder="Semua status")
    cari = st.text_input("Cari (PLTU, mitra, nomor, PIC…)")
    st.divider()
    if st.button("🔄 Muat ulang data", use_container_width=True):
        data_berubah()
        st.rerun()
    if st.button("Keluar", use_container_width=True):
        st.session_state.clear()
        st.rerun()


def saring(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    m = pd.Series(True, index=df.index)
    if pilih_tahun:
        m &= df["tahun"].isin(pilih_tahun)
    if pilih_genco:
        m &= df["genco"].isin(pilih_genco)
    if pilih_status:
        m &= df["status"].isin(pilih_status)
    if cari.strip():
        kata = cari.strip().lower()
        gabung = df[["pltu", "pekerjaan", "calon_penyedia", "mitra_pemasok", "nomor_kontrak", "nomor_rks",
                     "nomor_nodin_tor", "nomor_nodin_rks", "pic_rks", "pic_pengadaan", "jenis_biomassa"]] \
            .astype(str).agg(" ".join, axis=1).str.lower()
        m &= gabung.str.contains(kata, regex=False)
    return df[m]


DF = saring(DATA)
LABEL_FILTER = ", ".join(map(str, pilih_tahun)) if pilih_tahun else "Semua tahun"


def fmt_angka(v):
    return f"{v:,.0f}".replace(",", ".")


# ---------------------------------------------------------------------------
# Halaman: Ringkasan
# ---------------------------------------------------------------------------
KOLOM_RINCIAN = ["id", "tahun", "status", "metode", "pltu", "genco", "pekerjaan", "jenis_biomassa", "volume_pengadaan",
                 "pic_rks", "status_rks", "tanggal_nodin_rks", "pic_pengadaan", "tahapan", "due_date", "hari",
                 "mitra_pemasok", "volume_kontrak", "tanggal_kontrak", "keterangan_pengadaan"]

# kolom yang boleh diedit langsung di jendela rincian kartu (key -> pilihan dropdown, None = ketik bebas)
EDIT_RINCIAN = {
    "metode": K.METODE, "pltu": None, "genco": K.GENCO, "pekerjaan": None, "jenis_biomassa": None,
    "volume_pengadaan": None, "pic_rks": K.PIC_RKS, "status_rks": K.STATUS_RKS, "tanggal_nodin_rks": None,
    "pic_pengadaan": K.PIC_PENGADAAN, "tahapan": K.SEMUA_TAHAPAN, "due_date": None, "mitra_pemasok": None,
    "volume_kontrak": None, "tanggal_kontrak": None, "keterangan_pengadaan": None, "jangka_waktu": None,
}


def kosongkan_teks(t: pd.DataFrame) -> pd.DataFrame:
    """Sel teks yang kosong ditampilkan kosong (bukan 'None')."""
    t = t.copy()
    for k in t.columns:
        if not (pd.api.types.is_numeric_dtype(t[k]) or pd.api.types.is_datetime64_any_dtype(t[k])):
            t[k] = t[k].astype(object).where(t[k].notna(), "")
    return t


def tabel_filter(t: pd.DataFrame, kunci: str, tinggi: int = 430, bisa_edit: dict | None = None) -> pd.DataFrame:
    """Tabel dengan filter di setiap judul kolom (seperti filter Excel). Mengembalikan baris yang lolos filter
    (beserta isi sel yang sudah diedit, kalau bisa_edit diisi: {label kolom: pilihan dropdown atau None})."""
    from st_aggrid import AgGrid, GridOptionsBuilder

    gb = GridOptionsBuilder.from_dataframe(t)
    gb.configure_default_column(filter="agTextColumnFilter", floatingFilter=True, sortable=True, resizable=True,
                                minWidth=110, suppressHeaderMenuButton=False,
                                filterParams={"buttons": ["reset"], "maxNumConditions": 1})
    for k in t.columns:
        if pd.api.types.is_numeric_dtype(t[k]):
            gb.configure_column(k, filter="agNumberColumnFilter", type=["numericColumn"])
    lebar = {"Status": 175, "Metode Pengadaan": 175, "PLTU / Lokasi": 190, "Jenis Biomassa": 170,
             "Nama Pekerjaan (Non Molekul)": 200, "Mitra Pemasok": 200, "Keterangan Pengadaan": 240,
             "Progress Pengadaan": 190, "Catatan": 200}
    for k, w in lebar.items():
        if k in t.columns:
            gb.configure_column(k, width=w, minWidth=w)
    if "ID" in t.columns:
        gb.configure_column("ID", width=80, minWidth=70, pinned="left")
    for k, pilihan in (bisa_edit or {}).items():
        if k not in t.columns:
            continue
        kw = {"editable": True, "cellStyle": {"backgroundColor": "#FFFBEB"}}
        if pilihan:
            ada = sorted({v for v in t[k].astype(str) if v and v not in pilihan})
            kw |= {"cellEditor": "agSelectCellEditor", "cellEditorParams": {"values": [""] + list(pilihan) + ada}}
        gb.configure_column(k, headerName=f"✏️ {k}", **kw)
    gb.configure_grid_options(enableCellTextSelection=not bisa_edit, ensureDomOrder=True, stopEditingWhenCellsLoseFocus=True,
                              singleClickEdit=False,
                              localeText={"filterOoo": "Filter…", "contains": "Mengandung", "equals": "Sama dengan",
                                          "notContains": "Tidak mengandung", "startsWith": "Diawali",
                                          "endsWith": "Diakhiri", "blank": "Kosong", "notBlank": "Tidak kosong",
                                          "lessThan": "Kurang dari", "greaterThan": "Lebih dari",
                                          "notEqual": "Tidak sama dengan", "resetFilter": "Reset",
                                          "noRowsToShow": "Tidak ada data"})
    hasil = AgGrid(t, gridOptions=gb.build(), height=tinggi, key=kunci, theme="streamlit",
                   update_on=["filterChanged", "cellValueChanged"], data_return_mode="FILTERED_AND_SORTED",
                   show_toolbar=False, show_search=False, show_download_button=False)
    data = hasil["data"] if hasil is not None and hasil["data"] is not None else t
    return pd.DataFrame(data) if not isinstance(data, pd.DataFrame) else data


def _tgl_teks(v):
    d = olah.tanggal(v)
    return d.strftime("%d/%m/%Y") if d else ""


def simpan_rincian(asli: pd.DataFrame, hasil: pd.DataFrame, d: pd.DataFrame, judul_kartu: str):
    """Bandingkan isi tabel rincian dengan aslinya, lalu tampilkan tombol simpan."""
    tombol_simpan(hitung_perubahan(asli, hasil, d), judul_kartu)


def hitung_perubahan(asli: pd.DataFrame, hasil: pd.DataFrame, d: pd.DataFrame) -> dict:
    """{id: {kolom: nilai_baru}} dari sel yang diedit di tabel rincian."""
    if hasil is None or hasil.empty or "ID" not in hasil:
        return {}
    lab2key = {K.LABEL[k]: k for k in EDIT_RINCIAN}
    awal = asli.set_index("ID")
    db_lama = d.set_index("id")
    perubahan = {}
    for r in hasil.to_dict("records"):
        id_ = pd.to_numeric(r.get("ID"), errors="coerce")
        if pd.isna(id_) or int(id_) not in awal.index:
            continue
        id_ = int(id_)
        for lab, k in lab2key.items():
            if lab not in r:
                continue
            baru, dulu = r.get(lab), awal.at[id_, lab]
            if str("" if baru is None or (isinstance(baru, float) and pd.isna(baru)) else baru).strip() == \
                    str("" if dulu is None or (isinstance(dulu, float) and pd.isna(dulu)) else dulu).strip():
                continue
            nilai = olah.rapikan_baris({k: baru if str(baru).strip() != "" else None}).get(k)
            if not S._sama(nilai, olah.rapikan_baris({k: db_lama.at[id_, k]}).get(k)):
                perubahan.setdefault(id_, {})[k] = nilai
    return perubahan


def tombol_simpan(perubahan: dict, judul_kartu: str):
    if not perubahan:
        return
    n_kolom = sum(len(v) for v in perubahan.values())
    st.info(f"Ada perubahan yang belum disimpan: **{len(perubahan)}** pengadaan, **{n_kolom}** sel.")
    c1, c2 = st.columns([1, 3])
    if c1.button("💾 Simpan perubahan", type="primary", key=f"simpan_rinci_{judul_kartu}"):
        db.ubah(ENGINE, perubahan, NAMA, f"Rincian kartu ({judul_kartu})")
        data_berubah()
        st.toast("Tersimpan ✅")
        st.rerun()
    if c2.button("Batalkan", key=f"batal_rinci_{judul_kartu}"):
        data_berubah()
        st.rerun()


# --- Rincian khusus kartu Total Pengadaan: tabel Molekul & Non Molekul terpisah -------------------------------
KOLOM_TOTAL_MOL = ["id", "tahun", "genco", "pltu", "jenis_biomassa", "volume_pengadaan", "mitra_pemasok", "tahapan",
                   "pic_pengadaan", "due_date", "volume_kontrak", "tanggal_kontrak", "pic_rks", "tanggal_nodin_rks"]
KOLOM_TOTAL_NON = ["id", "tahun", "pekerjaan", "jangka_waktu", "mitra_pemasok", "tahapan", "pic_pengadaan",
                   "tanggal_kontrak", "pic_rks"]

_JS_PROGRESS_TEKS = """function(p){
  var t = p.value; var s = p.data ? p.data._status : '';
  if (!t && p.data && p.data._tahap) { return '🔵 ' + p.data._tahap; }
  if (!t) { t = s || ''; }
  var ikon = {'Terkontrak':'✅ ','Gagal':'❌ ','Batal':'❌ ','Hold':'❓ ','Perlu Dicek':'❗ '}[t] || '';
  if (!ikon && s && s !== t) { return t + '  (' + s + ')'; }
  return ikon + t;
}"""
_JS_PROGRESS_WARNA = """function(p){
  var t = p.value || (p.data ? p.data._status : '');
  if (t === 'Terkontrak') return {color:'#15803D', fontWeight:'700', backgroundColor:'#DCFCE7', cursor:'pointer'};
  if (t === 'Gagal' || t === 'Batal') return {color:'#B91C1C', fontWeight:'700', backgroundColor:'#FEE2E2', cursor:'pointer'};
  if (t === 'Hold') return {color:'#A16207', fontWeight:'700', backgroundColor:'#FEF9C3', cursor:'pointer'};
  if (t === 'Perlu Dicek') return {color:'#BE185D', fontWeight:'700', backgroundColor:'#FCE7F3', cursor:'pointer'};
  return {backgroundColor:'#FFFBEB'};
}"""
_JS_DUE_WARNA = """function(p){
  var w = p.data ? p.data._due : '';
  if (w === 'lewat') return {backgroundColor:'#FCA5A5', color:'#7F1D1D', fontWeight:'700'};
  if (w === 'mendekati') return {backgroundColor:'#FDBA74', color:'#7C2D12', fontWeight:'700'};
  if (w === 'sedang') return {backgroundColor:'#FDE68A', color:'#713F12', fontWeight:'600'};
  if (w === 'aman') return {backgroundColor:'#BBF7D0', color:'#14532D', fontWeight:'600'};
  return {backgroundColor:'#FFFBEB'};
}"""


def warna_due(sisa, metode) -> str | None:
    """Warna Due Date sesuai target hari metode (PL & Penunjukan 30, Tender Terbatas 60, Tender Terbuka 90):
    aman = sisa > 50% target · sedang = 20–50% · mendekati = < 20% · lewat = sudah lewat due date."""
    if sisa is None or pd.isna(sisa):
        return None
    target = K.TARGET_HARI.get(olah.teks(metode) or "", 30)
    if sisa < 0:
        return "lewat"
    if sisa < 0.2 * target:
        return "mendekati"
    if sisa <= 0.5 * target:
        return "sedang"
    return "aman"


def _alasan(r) -> str:
    """Penjelasan kenapa satu pengadaan Gagal / Batal / Hold / Perlu Dicek."""
    st_ = r.get("status")
    ket = [f"**Keterangan Pengadaan:** {olah.teks(r.get('keterangan_pengadaan'))}"] if olah.teks(r.get("keterangan_pengadaan")) else []
    if olah.teks(r.get("keterangan_rks")):
        ket.append(f"**Keterangan RKS:** {olah.teks(r.get('keterangan_rks'))}")
    if st_ == "Perlu Dicek":
        mulai = olah.tanggal(r.get("tanggal_nodin_rks")) or olah.tanggal(r.get("tanggal_tor"))
        if olah.belum_ada_rks(r):
            ket.insert(0, "Ada di Rencana Pengadaan tetapi **tidak ditemukan di Monitoring RKS Rendan** "
                          "(belum ada Nomor Nodin TOR/RKS dan PIC RKS). Cek apakah datanya dobel atau belum di-RKS-kan.")
        else:
            lama = f" sejak {mulai:%d/%m/%Y} (**{(date.today() - mulai).days} hari**)" if mulai else ""
            ket.insert(0, f"RKS sudah **Sent to Laksdan**{lama}, tetapi belum ada kabar progres pengadaannya. "
                          "Silakan isi Progress Pengadaan.")
    elif st_ == "Hold" and olah.teks(r.get("status_rks")) in ("Hold", "Lainnya"):
        ket.insert(0, f"Status RKS di Monitoring RKS Rendan: **{'Others' if r.get('status_rks') == 'Lainnya' else 'Hold'}**.")
    elif st_ == "Batal" and olah.teks(r.get("status_rks")) == "Batal":
        ket.insert(0, "Status RKS di Monitoring RKS Rendan: **Batal**.")
    if st_ == "Hold" and not any(k.startswith("Status RKS") for k in ket) and olah.teks(r.get("tahapan")) == "Hold":
        ket.insert(0, "Progress Pengadaan diisi **Hold**.")
    if not (olah.teks(r.get("keterangan_pengadaan")) or olah.teks(r.get("keterangan_rks"))) and st_ != "Perlu Dicek":
        ket.append("_Belum ada keterangan alasannya. Isi kolom Keterangan Pengadaan (bisa langsung diedit di tabel "
                   "Tracking, atau lewat menu ✏️ Tambah / Ubah)._")
    return "\n\n".join(ket)


def _siapkan_tabel_total(x: pd.DataFrame, kolom: list[str]) -> pd.DataFrame:
    t = x[kolom].copy()
    t["_status"] = x["status"].values
    hari_ini = date.today()
    t["_sisa"] = [((olah.tanggal(dd) - hari_ini).days if olah.tanggal(dd) and s_ in ("Proses RKS", "Proses Pengadaan")
                   else None) for dd, s_ in zip(x["due_date"], x["status"])]
    t["_sisa"] = pd.to_numeric(t["_sisa"], errors="coerce")
    # tahap proses pengadaan dari kolom Keterangan (Excel Rencana Pengadaan), kalau Progress belum diisi
    t["_tahap"] = [("" if olah.teks(th) or s_ != "Proses Pengadaan" else
                    (olah.teks(ket) or "tahap belum diisi")) for th, s_, ket in
                   zip(x["tahapan"], x["status"], x["keterangan_pengadaan"])]
    t["_due"] = [warna_due(n, m) or "" for n, m in zip(t["_sisa"], x["metode"])]
    t["_alasan"] = [(_alasan(r).replace("**", "").replace("_", "") if r["status"] in ("Gagal", "Batal", "Hold", "Perlu Dicek")
                     else "") for r in x.to_dict("records")]
    for k in ("tanggal_nodin_rks", "due_date", "tanggal_kontrak"):
        if k in t:
            t[k] = t[k].map(_tgl_teks)
    for k in ("id", "tahun"):
        t[k] = pd.to_numeric(t[k], errors="coerce").astype("Int64")
    return kosongkan_teks(t).rename(columns=K.LABEL | {"id": "ID"})


def _grid_total(t: pd.DataFrame, kunci: str, tinggi: int):
    from st_aggrid import AgGrid, GridOptionsBuilder, JsCode

    gb = GridOptionsBuilder.from_dataframe(t)
    gb.configure_default_column(filter="agTextColumnFilter", floatingFilter=True, sortable=True, resizable=True,
                                minWidth=105, filterParams={"buttons": ["reset"], "maxNumConditions": 1})
    for k in ("_status", "_sisa", "_due", "_alasan", "_tahap"):
        gb.configure_column(k, hide=True)
    for k in t.columns:
        if k not in ("_sisa",) and pd.api.types.is_numeric_dtype(t[k]):
            gb.configure_column(k, filter="agNumberColumnFilter", type=["numericColumn"])
    lebar = {"PLTU / Lokasi": 180, "Jenis Biomassa": 160, "Mitra Pemasok": 200, "Progress Pengadaan": 200,
             "Nama Pekerjaan (Non Molekul)": 260, "Jangka Waktu": 140}
    for k, w in lebar.items():
        if k in t.columns:
            gb.configure_column(k, width=w, minWidth=w)
    gb.configure_column("ID", width=80, minWidth=70, pinned="left")
    if BISA_EDIT:
        for k, pilihan in EDIT_RINCIAN.items():
            lab = K.LABEL[k]
            if lab not in t.columns:
                continue
            kw = {"editable": True, "cellStyle": {"backgroundColor": "#FFFBEB"}}
            if pilihan:
                ada = sorted({v for v in t[lab].astype(str) if v and v not in pilihan})
                kw |= {"cellEditor": "agSelectCellEditor", "cellEditorParams": {"values": [""] + list(pilihan) + ada}}
            gb.configure_column(lab, headerName=f"✏️ {lab}", **kw)
    prog = K.LABEL["tahapan"]
    gb.configure_column(prog, valueFormatter=JsCode(_JS_PROGRESS_TEKS), cellStyle=JsCode(_JS_PROGRESS_WARNA),
                        editable=BISA_EDIT, headerName=("✏️ " if BISA_EDIT else "") + prog, tooltipField="_alasan",
                        filterValueGetter=JsCode("function(p){return p.data['%s'] || p.data._tahap || p.data._status;}" % prog))
    due = K.LABEL["due_date"]
    if due in t.columns:
        gb.configure_column(due, cellStyle=JsCode(_JS_DUE_WARNA), editable=BISA_EDIT,
                            headerName=("✏️ " if BISA_EDIT else "") + due)
    gb.configure_selection("single", use_checkbox=False)
    gb.configure_grid_options(ensureDomOrder=True, stopEditingWhenCellsLoseFocus=True, tooltipShowDelay=200,
                              tooltipInteraction=True,
                              localeText={"filterOoo": "Filter…", "contains": "Mengandung", "equals": "Sama dengan",
                                          "notContains": "Tidak mengandung", "blank": "Kosong",
                                          "notBlank": "Tidak kosong", "noRowsToShow": "Tidak ada data"})
    return AgGrid(t, gridOptions=gb.build(), height=tinggi, key=kunci, theme="streamlit", allow_unsafe_jscode=True,
                  update_on=["filterChanged", "cellValueChanged", "selectionChanged"],
                  data_return_mode="FILTERED_AND_SORTED", show_toolbar=False, show_search=False,
                  show_download_button=False)


def _baris_terpilih(hasil) -> int | None:
    sel = getattr(hasil, "selected_rows", None) if hasil is not None else None
    if sel is None:
        return None
    sel = pd.DataFrame(sel)
    if sel.empty or "ID" not in sel:
        return None
    v = pd.to_numeric(sel["ID"].iloc[0], errors="coerce")
    return None if pd.isna(v) else int(v)


def rincian_total(judul_kartu: str, d: pd.DataFrame):
    x = d.sort_values(["tahun", "tanggal_nodin_rks", "id"], ascending=False, na_position="last")
    mol = x[x["kategori"] != "Non Molekul"]
    non = x[x["kategori"] == "Non Molekul"]
    st.caption("Ketik di kotak bawah judul kolom untuk memfilter. **Klik satu baris** untuk melihat penjelasannya "
               "(misal kenapa Gagal / Batal / Hold / Perlu Dicek)."
               + (" Kolom berlatar kuning (✏️) bisa diedit dengan **klik 2x**." if BISA_EDIT else ""))
    st.caption("Due Date (sesuai target metode: PL & Penunjukan 30 hari, Tender Terbatas 60, Tender Terbuka 90): "
               "🟩 aman (sisa > 50% target) · 🟨 sedang (20–50%) · 🟧 mendekati (< 20%) · 🟥 lewat. "
               "Progress: ✅ Terkontrak · ❌ Gagal/Batal · ❓ Hold · ❗ Perlu Dicek (arahkan mouse ke sel untuk penjelasan).")
    perubahan, ids, pilih = {}, set(), None
    for nama, bag, kolom, tinggi in (("🌿 Molekul", mol, KOLOM_TOTAL_MOL, 420),
                                     ("🧾 Non Molekul", non, KOLOM_TOTAL_NON, 300)):
        T.judul(f"{nama} ({len(bag)})", "#0F5C46" if "Molekul" == nama[2:] else "#0D9488")
        if bag.empty:
            st.caption("Tidak ada.")
            continue
        t = _siapkan_tabel_total(bag, kolom)
        hasil = _grid_total(t, f"gt_{nama}_{judul_kartu}_{versi_data()}", tinggi)
        lolos = pd.DataFrame(hasil["data"]) if hasil is not None and hasil["data"] is not None else t
        ids |= set(pd.to_numeric(lolos["ID"], errors="coerce").dropna().astype(int))
        if BISA_EDIT:
            for k, v in hitung_perubahan(t.drop(columns=["_status", "_sisa", "_due", "_alasan", "_tahap"]), lolos, d).items():
                perubahan.setdefault(k, {}).update(v)
        pilih = _baris_terpilih(hasil)
        if pilih is not None and pilih in set(d["id"]):  # penjelasan langsung di bawah tabel yang diklik
            r = d[d["id"] == pilih].iloc[0].to_dict()
            nama_p = " · ".join(str(v) for v in (r.get("pltu") or r.get("pekerjaan"), r.get("jenis_biomassa"),
                                                 r.get("mitra_pemasok") or r.get("calon_penyedia")) if olah.teks(v))
            with st.container(border=True):
                st.markdown(f"**ℹ️ Penjelasan #{pilih}** · {nama_p} · {T.label_status(r.get('status'))}")
                st.markdown(_alasan(r))
    tombol_simpan(perubahan, judul_kartu)
    st.caption(f"Filter di samping kiri: {LABEL_FILTER} · **{len(ids)} dari {len(d)} pengadaan** tampil")
    st.download_button("⬇️ Download daftar ini (Excel)", ekspor.buat_excel(d[d["id"].isin(ids)]),
                       file_name=f"Rincian_Total_Pengadaan_{date.today():%Y%m%d}.xlsx")


def rincian_kartu(judul_kartu: str, d: pd.DataFrame):
    """Jendela pop-up berisi daftar pengadaan di balik angka kartu."""
    @st.dialog(f"🔍 Rincian: {judul_kartu}", width="large")
    def _isi():
        if d.empty:
            st.caption(f"Filter: {LABEL_FILTER} · **0 pengadaan**")
            st.info("Tidak ada pengadaan di sini.")
            return
        if judul_kartu == "Total Pengadaan":
            rincian_total(judul_kartu, d)
            return
        x = d.copy()
        x["Metode / Kategori"] = x["metode"].where(x["kategori"] == "Molekul", x["kategori"]).fillna("(Belum diisi)")
        urut = ["tanggal_kontrak"] if judul_kartu.startswith(("Terkontrak", "Volume")) else ["tanggal_nodin_rks"]
        x = x.sort_values(urut + ["id"], ascending=False, na_position="last")
        t = x[[k for k in KOLOM_RINCIAN if k in x.columns]].copy()
        t.insert(3, "catatan", ["Belum ada PIC Pengadaan" if st_ == "Proses Pengadaan" and not olah.teks(p) else ""
                                for st_, p in zip(x["status"], x["pic_pengadaan"])])
        t["status"] = t["status"].map(T.label_status)
        for k in ("tanggal_nodin_rks", "due_date", "tanggal_kontrak"):
            t[k] = t[k].map(_tgl_teks)
        for k in ("id", "tahun", "hari"):
            t[k] = pd.to_numeric(t[k], errors="coerce").astype("Int64")
        if not t["catatan"].any():
            t = t.drop(columns=["catatan"])
        t = kosongkan_teks(t).rename(columns=K.LABEL | {"id": "ID", "status": "Status", "hari": "Hari",
                                                        "catatan": "Catatan"})
        st.caption("Ketik di kotak bawah judul kolom untuk memfilter (misal PLTU, metode, PIC), atau klik ☰ di judul "
                   "kolom untuk pilihan filter lain. Klik judul kolom untuk mengurutkan.")
        edit_lab = {K.LABEL[k]: v for k, v in EDIT_RINCIAN.items()} if BISA_EDIT else None
        if BISA_EDIT:
            st.caption("✏️ Kolom berlatar kuning bisa diedit: **klik 2x** sel → ubah → Enter. Tanggal ditulis "
                       "DD/MM/YYYY. Setelah selesai, tekan **💾 Simpan perubahan** di bawah tabel.")
        lolos = tabel_filter(t, f"grid_{judul_kartu}_{versi_data()}", bisa_edit=edit_lab)
        if BISA_EDIT:
            simpan_rincian(t, lolos, d, judul_kartu)
        ids = set(pd.to_numeric(lolos["ID"], errors="coerce").dropna().astype(int)) if "ID" in lolos else set(x["id"])
        x = x[x["id"].isin(ids)]
        st.caption(f"Filter di samping kiri: {LABEL_FILTER} · **{len(x)} dari {len(d)} pengadaan** tampil")
        st.download_button("⬇️ Download daftar ini (Excel)", ekspor.buat_excel(d[d["id"].isin(ids)]),
                           file_name=f"Rincian_{judul_kartu.replace(' ', '_').replace('/', '')}_{date.today():%Y%m%d}.xlsx")
        if x.empty:
            return
        vol = pd.to_numeric(x["volume_kontrak"], errors="coerce")
        x["_vol"] = vol.where(x["status"] == "Terkontrak")
        x["_volp"] = pd.to_numeric(x["volume_pengadaan"], errors="coerce")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Per metode** (mengikuti filter tabel)")
            r = x.groupby("Metode / Kategori").agg(Jumlah=("id", "count"), **{"Vol Pengadaan (MT)": ("_volp", "sum"),
                                                                               "Vol Terkontrak (MT)": ("_vol", "sum")})
            if not (x["status"] == "Terkontrak").any():
                r = r.drop(columns=["Vol Terkontrak (MT)"])
            r = r.sort_values("Jumlah", ascending=False)
            r.loc["TOTAL"] = r.sum()
            st.dataframe(r.style.format({k: fmt_angka for k in r.columns}), use_container_width=True)
        with c2:
            st.markdown("**Per PIC Pengadaan** (mengikuti filter tabel)")
            pic = x.assign(PIC=x["pic_pengadaan"].map(olah.pecah_pic)).explode("PIC")
            pic["PIC"] = pic["PIC"].fillna("(Belum ada PIC Pengadaan)")
            rp = pic.groupby("PIC").size().sort_values(ascending=False).rename("Jumlah").to_frame()
            if x["status"].nunique() > 1:
                rp = rp.join(pd.crosstab(pic["PIC"], pic["status"].map(T.label_status)))
            st.dataframe(rp, use_container_width=True,
                         column_config={"PIC": st.column_config.TextColumn(width="medium")})
        if BISA_EDIT:
            st.caption("Untuk mengubah data, pakai menu **📋 Tracking** atau **✏️ Tambah / Ubah** (cari dengan ID di atas).")
    _isi()


def halaman_ringkasan():
    T.banner("📊 Ringkasan Progress Pengadaan", f"Filter: {LABEL_FILTER} · {len(DF)} pengadaan", "hijau")
    if DF.empty:
        st.info("Belum ada data. Buka menu **📤 Upload & Download** untuk mengisi data awal.")
        return
    jml = DF["status"].value_counts()
    n = len(DF)

    def persen(x):
        return f"{x / n:.0%} dari total" if n else ""
    gb_ = int(jml.get("Gagal", 0) + jml.get("Batal", 0))
    n_hold = int(jml.get("Hold", 0))
    vol_kontrak = pd.to_numeric(DF["volume_kontrak"], errors="coerce")
    hari_ini = pd.Timestamp(date.today())
    lewat_due = DF[(DF["status"] == "Proses Pengadaan") & (pd.to_datetime(DF["due_date"], errors="coerce") < hari_ini)]
    n_cek = int(jml.get("Perlu Dicek", 0))
    tanpa_pic = DF[(DF["status"] == "Proses Pengadaan") & DF["pic_pengadaan"].map(lambda v: not olah.teks(v))]
    baris1 = [
        ("Total Pengadaan", n, "#0F5C46", LABEL_FILTER, DF),
        ("Proses RKS", int(jml.get("Proses RKS", 0)), K.STATUS_WARNA["Proses RKS"], "On Progress di Rendan",
         DF[DF["status"] == "Proses RKS"]),
        ("Proses Pengadaan", int(jml.get("Proses Pengadaan", 0)), K.STATUS_WARNA["Proses Pengadaan"],
         f"{len(tanpa_pic)} belum ada PIC", DF[DF["status"] == "Proses Pengadaan"]),
        ("Terkontrak", int(jml.get("Terkontrak", 0)), K.STATUS_WARNA["Terkontrak"], persen(jml.get("Terkontrak", 0)),
         DF[DF["status"] == "Terkontrak"]),
        ("Hold", n_hold, K.STATUS_WARNA["Hold"], "ditunda (On Hold / Others di RKS)", DF[DF["status"] == "Hold"]),
    ]
    baris2 = [
        ("Gagal / Batal", gb_, K.STATUS_WARNA["Gagal"], persen(gb_), DF[DF["status"].isin(["Gagal", "Batal"])]),
        ("Volume Terkontrak", fmt_angka(vol_kontrak[DF["status"] == "Terkontrak"].sum()), "#B45309", "MT",
         DF[(DF["status"] == "Terkontrak") & vol_kontrak.notna()]),
        ("Belum Ada PIC", len(tanpa_pic), "#0E7490", "masuk proses pengadaan, PIC belum diisi", tanpa_pic),
        ("Perlu Dicek", n_cek, "#B91C1C", "belum ada kabar / belum ada di Monitoring RKS", DF[DF["status"] == "Perlu Dicek"]),
        ("Lewat Due Date", len(lewat_due), "#9333EA", "proses pengadaan melewati due date", lewat_due),
    ]
    for baris, kunci in ((baris1, "r1"), (baris2, "r2")):
        i = T.kartu_klik([b[:4] for b in baris], kunci)
        if i is not None:
            rincian_kartu(baris[i][0], baris[i][4])
    if n_cek:
        st.warning(f"Ada **{n_cek}** pengadaan berstatus **Perlu Dicek**: sudah dikirim ke Laksdan tapi belum ada "
                   "kabar progresnya, atau ada di Rencana Pengadaan tapi tidak ada di Monitoring RKS Rendan. Klik kartu **Perlu Dicek** untuk melihat daftarnya, lalu update "
                   "kolom *Progress Pengadaan*-nya.")

    if True:
        T.judul("Jumlah per metode & status", "#0F5C46")
        t = DF.assign(metode=DF["metode"].fillna("(Belum diisi)"))
        t.loc[t["kategori"].isin(["Non Molekul", "Beyond kWh"]), "metode"] = t["kategori"]
        tab = pd.crosstab(t["metode"], t["status"])
        tab = tab[[s for s in K.STATUS_URUT if s in tab.columns]]
        tab.insert(0, "Total", tab.sum(axis=1))
        tab.loc["TOTAL"] = tab.sum()
        st.dataframe(T.warnai_status(tab), use_container_width=True)
    kiri, kanan = st.columns([2, 3])
    with kiri:
        T.judul("Komposisi status", "#7C3AED")
        d = DF["status"].value_counts().rename_axis("Status").reset_index(name="Jumlah")
        ch = alt.Chart(d).mark_arc(innerRadius=60).encode(
            theta="Jumlah:Q",
            color=alt.Color("Status:N", scale=alt.Scale(domain=list(K.STATUS_WARNA), range=list(K.STATUS_WARNA.values()))),
            tooltip=["Status", "Jumlah"])
        st.altair_chart(ch, use_container_width=True)

    with kanan:
        T.judul("Volume per metode (MT)", "#B45309")
        v = DF[DF["kategori"] == "Molekul"].groupby(DF["metode"].fillna("(Belum diisi)")).agg(
        **{"Volume Pengadaan": ("volume_pengadaan", lambda x: pd.to_numeric(x, errors="coerce").sum()),
           "Volume Terkontrak": ("volume_kontrak", lambda x: pd.to_numeric(x, errors="coerce").sum())})
        st.dataframe(v.style.format(lambda x: fmt_angka(x)), use_container_width=True)

    T.judul("Lama proses sampai terkontrak (hari, dari Nodin RKS)", "#2563EB")
    ter = DF[(DF["status"] == "Terkontrak") & DF["hari"].notna() & DF["metode"].isin(K.METODE)]
    if not ter.empty:
        h = ter.groupby("metode")["hari"].agg(["count", "mean", "min", "max"]).round(1)
        h.columns = ["Jumlah", "Rata-rata", "Tercepat", "Terlama"]
        h["Target"] = [K.TARGET_HARI.get(m) for m in h.index]
        h["Sesuai Target"] = ter.assign(ok=ter["hari"] <= ter["target_hari"]).groupby("metode")["ok"].mean().map("{:.0%}".format)
        st.dataframe(h, use_container_width=True)

    T.judul("⏰ Proses yang sudah lewat due date", "#DC2626")
    lewat = lewat_due
    if lewat.empty:
        st.success("Tidak ada pengadaan yang lewat due date. 👍")
    else:
        st.dataframe(lewat[["id", "metode", "pltu", "jenis_biomassa", "pic_pengadaan", "due_date", "tahapan", "hari"]]
                     .rename(columns=K.LABEL), hide_index=True, use_container_width=True)

    if len(tahun_ada) > 1:
        T.judul("Tren per tahun (semua tahun)", "#0D9488")
        d = DATA.dropna(subset=["tahun"]).assign(Tahun=lambda x: x["tahun"].astype(int).astype(str))
        d = d.groupby(["Tahun", "status"]).size().reset_index(name="Jumlah")
        ch = alt.Chart(d).mark_bar().encode(
            x="Tahun:N", y="Jumlah:Q",
            color=alt.Color("status:N", title="Status",
                            scale=alt.Scale(domain=list(K.STATUS_WARNA), range=list(K.STATUS_WARNA.values()))),
            tooltip=["Tahun", "status", "Jumlah"])
        st.altair_chart(ch, use_container_width=True)


# ---------------------------------------------------------------------------
# Halaman: Tracking (tabel yang bisa diedit seperti Excel)
# ---------------------------------------------------------------------------
KOLOM_RINGKAS = ["id", "tahun", "metode", "pltu", "genco", "pekerjaan", "jenis_biomassa", "volume_pengadaan",
                 "calon_penyedia", "pic_rks", "tanggal_nodin_rks", "status_rks", "pic_pengadaan", "due_date",
                 "tahapan", "persen", "status", "mitra_pemasok", "volume_kontrak", "tanggal_kontrak", "hari"]


def kolom_lengkap():
    ks = [k for k, *_ in K.KOLOM]
    i = ks.index("tahapan") + 1
    return ["id"] + ks[:i] + ["persen", "status"] + ks[i:] + ["hari", "target_hari", "diubah_oleh", "diubah_pada"]


def siapkan_editor(df, kolom):
    d = df[kolom].copy()
    for k in kolom:
        if K.TIPE.get(k) == "date":
            d[k] = pd.to_datetime(d[k], errors="coerce").dt.date
        elif K.TIPE.get(k) in ("num",):
            d[k] = pd.to_numeric(d[k], errors="coerce")
        elif K.TIPE.get(k) == "int":
            d[k] = pd.to_numeric(d[k], errors="coerce").astype("Int64")
        elif k == "status":
            d[k] = d[k].map(T.label_status)
        elif K.TIPE.get(k) == "text" and k not in ("diubah_oleh", "diubah_pada"):
            d[k] = d[k].fillna("").astype(str)  # supaya sel kosong tidak tampil "None"
    return d.reset_index(drop=True)


def konfigurasi_kolom(df):
    def opsi(dasar, kol):
        ada = [x for x in df[kol].dropna().unique().tolist()] if kol in df else []
        return list(dict.fromkeys(dasar + sorted(map(str, ada))))

    cc = {}
    for k in df.columns:
        lab = K.LABEL.get(k, k)
        tipe = K.TIPE.get(k)
        if k == "id":
            cc[k] = st.column_config.NumberColumn("ID", disabled=True, width="small")
        elif k == "persen":
            cc[k] = st.column_config.ProgressColumn(lab, min_value=0, max_value=1, format="percent", width="small")
        elif k in ("status", "hari", "target_hari", "diubah_oleh", "diubah_pada"):
            cc[k] = st.column_config.Column(lab, disabled=True)
        elif k == "metode":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.METODE, k))
        elif k == "kategori":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.KATEGORI, k))
        elif k == "genco":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.GENCO, k))
        elif k == "pic_rks":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.PIC_RKS, k))
        elif k == "pic_pengadaan":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.PIC_PENGADAAN, k))
        elif k == "status_rks":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.STATUS_RKS, k))
        elif k == "tahapan":
            cc[k] = st.column_config.SelectboxColumn(lab, options=opsi(K.SEMUA_TAHAPAN, k), width="medium")
        elif tipe == "date":
            cc[k] = st.column_config.DateColumn(lab, format="DD MMM YYYY")
        elif tipe == "num":
            cc[k] = st.column_config.NumberColumn(lab, format="localized")
        elif tipe == "int":
            cc[k] = st.column_config.NumberColumn(lab, format="%d", step=1)
        else:
            cc[k] = st.column_config.TextColumn(lab)
    return cc


def bandingkan(asli: pd.DataFrame, baru: pd.DataFrame):
    """-> (baris_baru, perubahan{id:{}}, id_dihapus)"""
    bisa = [k for k in baru.columns if k in K.TIPE and k not in ("diubah_oleh", "diubah_pada")]
    tambah, ubah = [], {}
    id_asli = set(asli["id"].dropna().astype(int))
    id_baru = set()
    lama = asli.set_index("id")
    for r in baru.to_dict("records"):
        id_ = r.get("id")
        if id_ is None or pd.isna(id_):
            if any(not olah.kosong(r.get(k)) for k in bisa):
                tambah.append({k: r.get(k) for k in bisa})
            continue
        id_ = int(id_)
        id_baru.add(id_)
        beda = {}
        for k in bisa:
            a, b = lama.at[id_, k], r.get(k)
            if not S._sama(olah.rapikan_baris({k: a}).get(k), olah.rapikan_baris({k: b}).get(k)):
                beda[k] = b
        if beda:
            ubah[id_] = beda
    return tambah, ubah, sorted(id_asli - id_baru)


def halaman_tracking():
    T.banner("📋 Tracking Progress Pengadaan",
             f"Filter: {LABEL_FILTER} · Klik sel untuk mengubah, lalu tekan 💾 Simpan perubahan. "
             "Tambah baris di bawah tabel; hapus baris dengan mencentang kotak di kiri lalu tekan 🗑️."
             if BISA_EDIT else f"Filter: {LABEL_FILTER} · Mode lihat saja", "biru")
    st.caption("Status: " + " · ".join(T.label_status(s) for s in K.STATUS_URUT))
    mode = st.segmented_control("Tampilan kolom", ["Ringkas", "Lengkap"], default="Ringkas")
    kolom = KOLOM_RINGKAS if mode != "Lengkap" else kolom_lengkap()
    nama_tab = ["Semua"] + [n for n, _ in K.TAB]
    tabs = st.tabs([f"{n} ({len(DF) if n == 'Semua' else int(dict(K.TAB)[n](DF).sum()) if not DF.empty else 0})"
                    for n in nama_tab])
    for nama, tab in zip(nama_tab, tabs):
        with tab:
            bagian = DF if nama == "Semua" or DF.empty else DF[dict(K.TAB)[nama](DF)]
            bagian = bagian.sort_values(["tahun", "tanggal_nodin_rks", "id"], ascending=[False, False, False],
                                        na_position="last")
            asli = siapkan_editor(bagian, kolom)
            kunci = f"ed_{nama}_{mode}_{versi_data()}"
            if not BISA_EDIT:
                lihat = kosongkan_teks(asli.drop(columns=["id"], errors="ignore"))
                st.dataframe(lihat, column_config=konfigurasi_kolom(asli),
                             hide_index=True, use_container_width=True, height=560)
                continue
            hasil = st.data_editor(asli, key=kunci, column_config=konfigurasi_kolom(asli), hide_index=True,
                                   num_rows="dynamic", use_container_width=True, height=560)
            tambah, ubah, hapus = bandingkan(asli, hasil)
            if tambah or ubah or hapus:
                # baris baru dari tab metode tertentu: isi metode/kategori otomatis
                for r in tambah:
                    if nama in K.METODE:
                        r.setdefault("metode", nama)
                        r["metode"] = r.get("metode") or nama
                        r["kategori"] = r.get("kategori") or "Molekul"
                    elif nama in K.KATEGORI:
                        r["kategori"] = nama
                    else:
                        r["kategori"] = r.get("kategori") or "Molekul"
                    r["tahun"] = r.get("tahun") or (pilih_tahun[0] if len(pilih_tahun) == 1 else None)
                st.info(f"Perubahan belum disimpan: **{len(tambah)}** baris baru, **{len(ubah)}** baris diubah, "
                        f"**{len(hapus)}** baris dihapus.")
                c1, c2 = st.columns([1, 4])
                if c1.button("💾 Simpan perubahan", key=f"simpan_{kunci}", type="primary"):
                    db.tambah(ENGINE, tambah, NAMA, f"Tabel ({nama})")
                    db.ubah(ENGINE, ubah, NAMA, f"Tabel ({nama})")
                    db.hapus(ENGINE, hapus, NAMA, f"Tabel ({nama})")
                    data_berubah()
                    st.toast("Tersimpan ✅")
                    st.rerun()
                if c2.button("Batalkan", key=f"batal_{kunci}"):
                    data_berubah()
                    st.rerun()


# ---------------------------------------------------------------------------
# Halaman: Per PIC
# ---------------------------------------------------------------------------
def halaman_pic():
    T.banner("👥 Jumlah Pengadaan per PIC",
             f"Filter: {LABEL_FILTER} · Kalau satu pengadaan dipegang 2 PIC (misal 'Febri/Tutuko'), "
             "dihitung untuk masing-masing PIC.", "ungu")
    peran = st.segmented_control("Peran", ["PIC Pengadaan (Laksdan)", "PIC RKS (Rendan)"],
                                 default="PIC Pengadaan (Laksdan)")
    kol = "pic_rks" if peran and "RKS" in peran else "pic_pengadaan"
    if DF.empty:
        st.info("Belum ada data.")
        return
    t = ekspor.rekap_pic(DF, kol)
    kosong_status = [s for s in K.STATUS_URUT if s in t.columns and t[s].sum() == 0]
    tampil = t.drop(columns=kosong_status)
    st.dataframe(T.warnai_status(tampil), hide_index=True, use_container_width=True,
                 column_config={"PIC": st.column_config.TextColumn(width="large")})

    panjang = t.melt(id_vars=["PIC"], value_vars=[s for s in K.STATUS_URUT if s in t.columns],
                     var_name="Status", value_name="Jumlah")
    panjang = panjang[panjang["Jumlah"] > 0]
    ch = alt.Chart(panjang).mark_bar().encode(
        y=alt.Y("PIC:N", sort=t["PIC"].tolist(), title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("Jumlah:Q", title="Jumlah pengadaan"),
        color=alt.Color("Status:N", scale=alt.Scale(domain=list(K.STATUS_WARNA), range=list(K.STATUS_WARNA.values()))),
        order=alt.Order("Status:N"),
        tooltip=["PIC", "Status", "Jumlah"]).properties(height=max(200, 32 * len(t)))
    st.altair_chart(ch, use_container_width=True)

    T.judul("Daftar pengadaan per PIC", "#7C3AED")
    pic = st.selectbox("Pilih PIC", t["PIC"].tolist())
    if pic:
        if pic.startswith("("):
            d = DF[DF[kol].isna()]
            d = d[[olah.label_pic_kosong(r, kol) == pic for r in d.to_dict("records")]]
        else:
            d = DF[DF[kol].fillna("").map(lambda x: pic in olah.pecah_pic(x))]
        d = d.assign(status=d["status"].map(T.label_status))
        st.dataframe(d[[k for k in KOLOM_RINGKAS if k in d.columns]].rename(columns=K.LABEL), hide_index=True,
                     use_container_width=True,
                     column_config={"% Progress": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})


# ---------------------------------------------------------------------------
# Halaman: Tambah / Ubah satu data (form)
# ---------------------------------------------------------------------------
def _pilih(label, opsi, nilai, key):
    opsi = list(opsi)
    if nilai and nilai not in opsi:
        opsi = opsi + [nilai]
    opsi = [""] + opsi
    return st.selectbox(label, opsi, index=opsi.index(nilai) if nilai in opsi else 0, key=key) or None


def halaman_form():
    T.banner("✏️ Tambah / Ubah Data Pengadaan", "Isi atau perbarui satu pengadaan lewat form", "oranye")
    pilihan = ["➕ Tambah pengadaan baru"]
    peta = {}
    for r in DF.sort_values("id", ascending=False).to_dict("records"):
        teks = f"#{int(r['id'])} · {r.get('tahun') or '-'} · {r.get('metode') or r.get('kategori') or '-'} · " \
               f"{r.get('pltu') or r.get('pekerjaan') or '-'} · {r.get('jenis_biomassa') or ''} · {r.get('calon_penyedia') or ''}"
        pilihan.append(teks)
        peta[teks] = r
    pilih = st.selectbox("Pilih data yang mau diubah (atau tambah baru). Gunakan filter/cari di kiri untuk mempersempit.",
                         pilihan)
    r = peta.get(pilih, {})
    baru = not r
    p = f"f{r.get('id', 'baru')}_{versi_data()}_"  # awalan key widget

    def tgl(label, k, kol):
        return kol.date_input(label, value=olah.tanggal(r.get(k)), key=p + k, format="DD/MM/YYYY")

    def num(label, k, kol):
        v = olah.angka(r.get(k))
        return kol.number_input(label, value=v, key=p + k, step=1.0, format="%.0f")

    def txt(label, k, kol, area=False):
        f = kol.text_area if area else kol.text_input
        return f(label, value=r.get(k) or "", key=p + k)

    nilai = {}
    T.kotak_form("Rincian Pengadaan", "#1F4E79")
    c = st.columns(4)
    nilai["tahun"] = c[0].number_input("Tahun", value=int(r["tahun"]) if r.get("tahun") else date.today().year,
                                       step=1, key=p + "tahun")
    with c[1]:
        nilai["kategori"] = _pilih("Kategori", K.KATEGORI, r.get("kategori") or "Molekul", p + "kategori")
    with c[2]:
        nilai["metode"] = _pilih("Metode Pengadaan", K.METODE, r.get("metode"), p + "metode")
    with c[3]:
        nilai["genco"] = _pilih("Genco", K.GENCO, r.get("genco"), p + "genco")
    c = st.columns(4)
    nilai["pltu"] = txt("PLTU / Lokasi", "pltu", c[0])
    nilai["jenis_biomassa"] = txt("Jenis Biomassa", "jenis_biomassa", c[1])
    nilai["gcv"] = num("Kalori / GCV", "gcv", c[2])
    nilai["pekerjaan"] = txt("Nama Pekerjaan (Non Molekul)", "pekerjaan", c[3])
    c = st.columns(4)
    nilai["sumber_biomassa"] = txt("Sumber Biomassa", "sumber_biomassa", c[0])
    nilai["moda_transportasi"] = txt("Moda Transportasi", "moda_transportasi", c[1])
    nilai["volume_drp"] = num("Volume DRP (MT)", "volume_drp", c[2])
    nilai["volume_pengadaan"] = num("Volume Pengadaan (MT)", "volume_pengadaan", c[3])
    c = st.columns(4)
    nilai["jangka_waktu"] = txt("Jangka Waktu", "jangka_waktu", c[0])
    nilai["calon_penyedia"] = txt("Calon Penyedia", "calon_penyedia", c[1])

    T.kotak_form("Progress Rendan (TOR & RKS)", "#7030A0")
    c = st.columns(4)
    nilai["tanggal_tor"] = tgl("Tanggal Nodin TOR", "tanggal_tor", c[0])
    nilai["nomor_nodin_tor"] = txt("Nomor Nodin TOR", "nomor_nodin_tor", c[1])
    with c[2]:
        nilai["pic_rks"] = _pilih("PIC RKS", K.PIC_RKS, r.get("pic_rks"), p + "pic_rks")
    with c[3]:
        nilai["status_rks"] = _pilih("Status RKS", K.STATUS_RKS, r.get("status_rks") or "On Progress", p + "status_rks")
    c = st.columns(4)
    nilai["nomor_rks"] = txt("Nomor RKS", "nomor_rks", c[0])
    nilai["tanggal_rks"] = tgl("Tanggal RKS", "tanggal_rks", c[1])
    nilai["nomor_nodin_rks"] = txt("Nomor Nodin RKS", "nomor_nodin_rks", c[2])
    nilai["tanggal_nodin_rks"] = tgl("Tanggal Nodin RKS", "tanggal_nodin_rks", c[3])
    nilai["keterangan_rks"] = txt("Keterangan RKS", "keterangan_rks", st)

    T.kotak_form("Progress Laksdan (Pengadaan)", "#C55A11")
    c = st.columns(4)
    with c[0]:
        nilai["pic_pengadaan"] = _pilih("PIC Pengadaan", K.PIC_PENGADAAN, r.get("pic_pengadaan"), p + "pic_pengadaan")
    nilai["due_date"] = tgl("Due Date Pengadaan", "due_date", c[1])
    with c[2]:
        daftar = K.TAHAPAN.get(nilai["metode"] or "", K.SEMUA_TAHAPAN[:-len(K.TAHAPAN_AKHIR)]) + K.TAHAPAN_AKHIR
        nilai["tahapan"] = _pilih("Progress Pengadaan (tahapan)", daftar, r.get("tahapan"), p + "tahapan")
    pers = olah.hitung_persen({"tahapan": nilai["tahapan"], "metode": nilai["metode"]})
    c[3].metric("% Progress (otomatis)", f"{pers:.0%}")
    nilai["keterangan_pengadaan"] = txt("Keterangan Pengadaan", "keterangan_pengadaan", st)

    T.kotak_form("Kontrak", "#2E7D32")
    c = st.columns(4)
    nilai["nomor_kontrak"] = txt("Nomor Kontrak (boleh lebih dari 1, pisahkan dengan Enter)", "nomor_kontrak", c[0], area=True)
    nilai["mitra_pemasok"] = txt("Mitra Pemasok (boleh lebih dari 1)", "mitra_pemasok", c[1], area=True)
    nilai["volume_kontrak"] = num("Volume Kontrak Total (MT)", "volume_kontrak", c[2])
    nilai["tanggal_kontrak"] = tgl("Tanggal Terkontrak", "tanggal_kontrak", c[3])
    if nilai["tanggal_kontrak"] and nilai["tahapan"] != "Terkontrak":
        st.caption("💡 Tanggal terkontrak sudah diisi — jangan lupa ubah *Progress Pengadaan* menjadi **Terkontrak**.")

    st.divider()
    c1, c2, c3 = st.columns([1, 1, 3])
    if baru:
        if c1.button("➕ Simpan sebagai data baru", type="primary"):
            if not (nilai["pltu"] or nilai["pekerjaan"]):
                st.error("Isi minimal PLTU / Lokasi atau Nama Pekerjaan.")
            else:
                db.tambah(ENGINE, [nilai], NAMA, "Form")
                data_berubah()
                st.success("Data baru tersimpan ✅")
                st.rerun()
    else:
        if c1.button("💾 Simpan perubahan", type="primary"):
            lama = olah.rapikan_baris({k: r.get(k) for k in nilai})
            barunya = olah.rapikan_baris(nilai)
            beda = {k: v for k, v in barunya.items() if not S._sama(v, lama.get(k))}
            if beda:
                db.ubah(ENGINE, {int(r["id"]): beda}, NAMA, "Form")
                data_berubah()
                st.success(f"{len(beda)} kolom diperbarui ✅")
                st.rerun()
            else:
                st.info("Tidak ada yang berubah.")
        with c2.popover("🗑️ Hapus data ini"):
            st.write("Yakin mau menghapus data ini? Tidak bisa dibatalkan.")
            if st.button("Ya, hapus", type="primary"):
                db.hapus(ENGINE, [int(r["id"])], NAMA, "Form")
                data_berubah()
                st.rerun()
        c3.caption(f"Terakhir diubah oleh **{r.get('diubah_oleh') or '-'}** pada {r.get('diubah_pada') or '-'}")
        rw = muat_riwayat(ENGINE, versi_data())
        rw = rw[rw["id_pengadaan"] == int(r["id"])]
        with st.expander(f"🕘 Riwayat data ini ({len(rw)} catatan)"):
            if rw.empty:
                st.caption("Belum ada riwayat perubahan untuk data ini.")
            else:
                st.dataframe(rw[["waktu", "nama", "aksi", "cara", "kolom", "sebelum", "sesudah"]].rename(columns=LABEL_RIWAYAT),
                             hide_index=True, use_container_width=True)


# ---------------------------------------------------------------------------
# Halaman: Upload & Download
# ---------------------------------------------------------------------------
NAMA_JENIS = {
    "template": "File Tracking (hasil download dari website ini)",
    "rks": "Monitoring RKS Rendan",
    "rencana": "Rencana Pengadaan Biomassa",
    "kontrak": "Rekap Kontrak Biomassa",
}


def halaman_download():
    T.banner("⬇️ Download Excel", "Unduh data tracking (akun lihat saja tidak bisa upload/ubah data)", "toska")
    _isi_download()


def _isi_download():
    st.markdown("File Excel berisi sheet **Ringkasan**, **Rekap PIC**, satu sheet per **metode** "
                "(mirip Excel tracking), dan sheet **Data** (bisa diedit lalu di-upload kembali).")
    c = st.columns(2)
    c[0].download_button(f"⬇️ Download sesuai filter ({len(DF)} baris)", ekspor.buat_excel(DF),
                         file_name=f"Tracking_Pengadaan_{date.today():%Y%m%d}.xlsx", use_container_width=True)
    c[1].download_button(f"⬇️ Download semua data ({len(DATA)} baris)", ekspor.buat_excel(DATA),
                         file_name=f"Tracking_Pengadaan_Semua_{date.today():%Y%m%d}.xlsx", use_container_width=True)


def halaman_upload():
    T.banner("📤 Upload & Download Excel", "Update banyak data sekaligus dari file Excel, atau unduh cadangan", "toska")
    t1, t2, t3 = st.tabs(["⬆️ Upload Excel", "⬇️ Download Excel", "⚠️ Hapus semua data"])

    with t1:
        st.markdown("""
Bisa upload **satu atau beberapa file sekaligus**:
- **File Tracking** hasil *Download* dari website ini (sheet `Data`) → baris dengan **ID** akan diubah, baris **tanpa ID** ditambahkan.
  Cocok untuk update banyak data sekaligus di Excel.
- **Monitoring RKS Rendan**, **Rencana Pengadaan Biomassa**, dan/atau **Rekap Kontrak Biomassa** → website mencocokkan
  otomatis dengan data yang sudah ada: data baru ditambahkan, kolom kosong dilengkapi, status/PIC/kontrak diperbarui.
  Data yang sudah ada **tidak dihapus**.
""")
        files = st.file_uploader("Pilih file Excel (.xlsx)", type=["xlsx", "xlsm"], accept_multiple_files=True)
        if files:
            isi = {f.name: f.getvalue() for f in files}
            sidik = hashlib.md5(b"".join(sorted(isi.values())) + str(versi_data()).encode()).hexdigest()
            if st.session_state.get("upload_sidik") != sidik:
                with st.spinner("Membaca & mencocokkan file… (bisa ±30 detik untuk file besar)"):
                    try:
                        jenis = {n: S.jenis_file(b) for n, b in isi.items()}
                        data_lama = muat_data(ENGINE, versi_data())
                        tambah, ubah, log = [], {}, {}
                        sumber = {j: isi[n] for n, j in jenis.items() if j in ("rks", "rencana", "kontrak")}
                        if sumber:
                            tambah, ubah, log = S.gabungkan(data_lama, sumber.get("rks"), sumber.get("rencana"),
                                                            sumber.get("kontrak"))
                        for n, j in jenis.items():
                            if j == "template":
                                t_, u_, nbaca = S.baca_template(isi[n], data_lama)
                                tambah += t_
                                for k, v in u_.items():
                                    ubah.setdefault(k, {}).update(v)
                                log[f"{n}: baris dibaca"] = nbaca
                        st.session_state["upload_hasil"] = (jenis, tambah, ubah, log)
                        st.session_state["upload_sidik"] = sidik
                    except Exception as e:
                        st.error("File tidak bisa dibaca. Pastikan formatnya sama seperti biasanya.")
                        st.exception(e)
                        return
            jenis, tambah, ubah, log = st.session_state["upload_hasil"]
            for n, j in jenis.items():
                (st.success if j != "tidak dikenal" else st.error)(f"**{n}** → {NAMA_JENIS.get(j, 'Format tidak dikenali')}")
            c = st.columns(2)
            c[0].metric("Baris baru yang akan ditambahkan", len(tambah))
            c[1].metric("Baris lama yang akan diperbarui", len(ubah))
            with st.expander("Detail pencocokan"):
                st.json(log)
            if tambah:
                with st.expander(f"Lihat {len(tambah)} baris baru"):
                    st.dataframe(pd.DataFrame(tambah).rename(columns=K.LABEL), hide_index=True)
            if ubah:
                with st.expander(f"Lihat {len(ubah)} baris yang diperbarui"):
                    lama = DATA.set_index("id") if not DATA.empty else pd.DataFrame()
                    rinci = []
                    for i, d in list(ubah.items())[:500]:
                        for k, v in d.items():
                            rinci.append({"ID": i, "PLTU": lama.at[i, "pltu"] if i in lama.index else "",
                                          "Kolom": K.LABEL.get(k, k),
                                          "Sebelum": str(lama.at[i, k]) if i in lama.index else "",
                                          "Sesudah": str(v)})
                    st.dataframe(pd.DataFrame(rinci), hide_index=True)
            if (tambah or ubah) and st.button("💾 Simpan ke database", type="primary"):
                with st.spinner("Menyimpan…"):
                    cara = "Upload Excel: " + ", ".join(isi)
                    db.tambah(ENGINE, tambah, NAMA, cara[:200])
                    db.ubah(ENGINE, ubah, NAMA, cara[:200])
                data_berubah()
                st.session_state.pop("upload_sidik", None)
                st.success(f"Selesai! {len(tambah)} baris ditambahkan, {len(ubah)} baris diperbarui ✅")
            elif not (tambah or ubah):
                st.info("Tidak ada perubahan — semua data di file sudah sama dengan database.")

    with t2:
        _isi_download()

    with t3:
        st.warning("Menghapus **semua** data di database. Download dulu sebagai cadangan!")
        konfirmasi = st.text_input("Ketik HAPUS SEMUA untuk melanjutkan")
        if st.button("Hapus semua data", disabled=konfirmasi != "HAPUS SEMUA"):
            n = db.hapus_semua(ENGINE, NAMA)
            data_berubah()
            st.success(f"{n} baris dihapus.")


# ---------------------------------------------------------------------------
# Halaman: Riwayat update
# ---------------------------------------------------------------------------
LABEL_RIWAYAT = {"waktu": "Waktu (WIB)", "nama": "Nama", "aksi": "Aksi", "cara": "Lewat", "id_pengadaan": "ID",
                 "pengadaan": "Pengadaan", "kolom": "Kolom", "sebelum": "Sebelum", "sesudah": "Sesudah"}
WARNA_AKSI = {"Tambah": "#16A34A", "Ubah": "#2563EB", "Hapus": "#DC2626", "Hapus semua": "#7F1D1D",
              "Ganti DRP": "#B45309"}


def halaman_riwayat():
    T.banner("🕘 Riwayat Update Data",
             "Siapa mengubah data apa, dan kapan. Tercatat otomatis dari tabel, form, dan upload Excel.", "nila")
    rw = muat_riwayat(ENGINE, versi_data())
    if rw.empty:
        st.info("Belum ada riwayat. Setiap kali ada yang menambah, mengubah, atau menghapus data, catatannya muncul di sini.")
        return
    rw["tanggal"] = pd.to_datetime(rw["waktu"], errors="coerce").dt.date
    hari_ini = pd.Timestamp.now(tz="Asia/Jakarta").date()
    terakhir = rw.iloc[0]
    T.kartu([
        ("Total catatan", fmt_angka(len(rw)), "#4338CA", "semua perubahan"),
        ("Hari ini", fmt_angka(int((rw["tanggal"] == hari_ini).sum())), "#2563EB", str(hari_ini)),
        ("Orang yang mengupdate", rw["nama"].nunique(), "#7C3AED", "nama unik"),
        ("Update terakhir", terakhir["nama"], "#0F5C46", terakhir["waktu"]),
    ])

    c = st.columns([2, 2, 2, 3])
    nama = c[0].multiselect("Nama", sorted(rw["nama"].dropna().unique()), placeholder="Semua nama")
    aksi = c[1].multiselect("Aksi", list(WARNA_AKSI), placeholder="Semua aksi")
    tmin, tmax = rw["tanggal"].min(), rw["tanggal"].max()
    rentang = c[2].date_input("Tanggal", value=(max(tmin, tmax - pd.Timedelta(days=30).to_pytimedelta()), tmax),
                              min_value=tmin, max_value=tmax, format="DD/MM/YYYY")
    cari_rw = c[3].text_input("Cari (PLTU, kolom, nilai, ID…)", key="cari_riwayat")
    d = rw
    if nama:
        d = d[d["nama"].isin(nama)]
    if aksi:
        d = d[d["aksi"].isin(aksi)]
    if isinstance(rentang, (list, tuple)) and len(rentang) == 2:
        d = d[(d["tanggal"] >= rentang[0]) & (d["tanggal"] <= rentang[1])]
    if cari_rw.strip():
        gab = d[["pengadaan", "kolom", "sebelum", "sesudah", "cara", "id_pengadaan"]].astype(str).agg(" ".join, axis=1)
        d = d[gab.str.lower().str.contains(cari_rw.strip().lower(), regex=False)]

    T.judul("Ringkasan per orang", "#4338CA")
    per = d.groupby("nama").agg(**{
        "Jumlah catatan": ("id", "count"),
        "Pengadaan disentuh": ("id_pengadaan", "nunique"),
        "Tambah": ("aksi", lambda x: int((x == "Tambah").sum())),
        "Ubah (kolom)": ("aksi", lambda x: int((x == "Ubah").sum())),
        "Hapus": ("aksi", lambda x: int(x.str.startswith("Hapus").sum())),
        "Terakhir update": ("waktu", "max"),
    }).sort_values("Terakhir update", ascending=False).reset_index().rename(columns={"nama": "Nama"})
    st.dataframe(per, hide_index=True, use_container_width=True)

    T.judul(f"Detail perubahan ({len(d)} catatan)", "#2563EB")
    tampil = d.drop(columns=["tanggal", "id"]).copy()
    tampil["aksi"] = tampil["aksi"].map(lambda a: {"Tambah": "🟢 Tambah", "Ubah": "🔵 Ubah", "Hapus": "🔴 Hapus",
                                                    "Hapus semua": "⛔ Hapus semua",
                                                    "Ganti DRP": "🎯 Ganti DRP"}.get(a, a))
    st.dataframe(tampil.rename(columns=LABEL_RIWAYAT), hide_index=True, use_container_width=True, height=520,
                 column_config={"ID": st.column_config.NumberColumn(format="%d")})
    buf = io.BytesIO()
    d.drop(columns=["tanggal"]).rename(columns=LABEL_RIWAYAT).to_excel(buf, index=False, sheet_name="Riwayat")
    st.download_button("⬇️ Download riwayat (sesuai filter)", buf.getvalue(),
                       file_name=f"Riwayat_Update_{date.today():%Y%m%d}.xlsx")


# ---------------------------------------------------------------------------
# Halaman: Hari Terkontrak (Count Hari Terkontrak per semester)
# ---------------------------------------------------------------------------
def _fmt_persen(v):
    return "-" if v is None or pd.isna(v) else f"{v:.1%}".replace(".", ",")


def _fmt_hari(v):
    return "-" if v is None or pd.isna(v) else f"{v:,.1f}".replace(",", "#").replace(".", ",").replace("#", ".")


def halaman_hari():
    T.banner("⏱️ Hari Terkontrak & % Pencapaian",
             "Hari kalender dari Tanggal Nodin RKS sampai Tanggal Terkontrak, per semester (seperti sheet Count Hari Terkontrak)",
             "merah")
    if DATA.empty:
        st.info("Belum ada data.")
        return
    th_kontrak = {d.year for d in DATA["tanggal_kontrak"].map(olah.tanggal).dropna()}
    c = st.columns([1, 3])
    tahun = c[0].selectbox("Tahun", sorted(th_kontrak | {date.today().year}, reverse=True), key="hari_tahun")
    c[1].caption("Dihitung dari **semua data Molekul** (filter Tahun/Genco di kiri tidak dipakai di halaman ini). "
                 "Cut off & target bisa diubah di file `kinerja.py`.")
    tabs = st.tabs(["Semester I", "Semester II", "Gabungan Semester I + II", "📈 Antar tahun"])
    for sm, tab in zip(["Semester I", "Semester II", "Gabungan"], tabs[:3]):
        with tab:
            _tampil_semester(tahun, sm)
    with tabs[3]:
        baris = []
        for th in sorted(th_kontrak):
            for sm in ["Semester I", "Semester II", "Gabungan"]:
                r = KJ.rekap(DATA, th, sm)
                tot = r.iloc[-1]
                baris.append({"Tahun": th, "Semester": sm, "Jumlah Terkontrak": int(tot["Jumlah Terkontrak"]),
                              **{f"Rata-rata {n}": r.iloc[i]["Hari Rata-rata Terkontrak"] for i, (n, *_) in enumerate(KJ.KELOMPOK)},
                              "% Pencapaian": tot["% Pencapaian"]})
        t = pd.DataFrame(baris)
        st.dataframe(t.style.format({k: _fmt_hari for k in t.columns if k.startswith("Rata")} | {"% Pencapaian": _fmt_persen}),
                     hide_index=True, use_container_width=True)


def _tampil_semester(tahun, sm):
    r = KJ.rekap(DATA, tahun, sm)
    d = KJ.data_semester(DATA, tahun, sm)
    tot = r.iloc[-1]
    kartu = [("% Pencapaian (rata-rata)", _fmt_persen(tot["% Pencapaian"]), "#DC2626",
              "rata-rata 3 kelompok metode")]
    for i, (nama, _, target, *_) in enumerate(KJ.KELOMPOK):
        b = r.iloc[i]
        kartu.append((nama, f"{_fmt_hari(b['Hari Rata-rata Terkontrak'])} hari", ["#7C3AED", "#2563EB", "#0D9488"][i],
                      f"target {target} hari · {int(b['Jumlah Terkontrak'])} kontrak · {_fmt_persen(b['% Pencapaian'])}"))
    T.kartu(kartu)

    if sm == "Gabungan":
        ket = "Semester I (terkontrak 1 Jan–30 Jun) + Semester II (terkontrak 1 Jul–31 Des)"
    else:
        (m0, d0), (m1, d1), i_cut = KJ.SEMESTER[sm]
        ket = f"Terkontrak {date(tahun, m0, d0):%d/%m/%Y} – {date(tahun, m1, d1):%d/%m/%Y}; cut off Nodin RKS: " + \
              "; ".join(f"{n} {date(tahun, *cut[i_cut - 3]):%d/%m/%Y}" for n, _, _, *cut in KJ.KELOMPOK)
    T.judul(f"Rekap {sm} {tahun}", "#DC2626")
    st.caption(ket)
    tampil_r = r.copy()
    for k in ("Hari Target", "Tercepat", "Terlama"):
        tampil_r[k] = tampil_r[k].map(lambda v: "-" if v is None or pd.isna(v) else f"{v:.0f}")
    tampil_r["Hari Rata-rata Terkontrak"] = tampil_r["Hari Rata-rata Terkontrak"].map(_fmt_hari)
    for k in ("Sesuai Target", "% Pencapaian"):
        tampil_r[k] = tampil_r[k].map(_fmt_persen)
    tampil_r["Jumlah Terkontrak"] = tampil_r["Jumlah Terkontrak"].astype(int)
    st.dataframe(tampil_r.style.apply(lambda baris: ["font-weight:700;background-color:#FEE2E2" if baris.name == len(r) - 1
                                                     else "" for _ in baris], axis=1),
                 hide_index=True, use_container_width=True)

    if not d.empty:
        g = r.iloc[:-1].dropna(subset=["Hari Rata-rata Terkontrak"])
        if not g.empty:
            dasar = alt.Chart(g).encode(y=alt.Y("Metode Pengadaan:N", title=None, sort=None,
                                                axis=alt.Axis(labelLimit=260)))
            bar = dasar.mark_bar(cornerRadiusEnd=6, color="#F87171").encode(
                x=alt.X("Hari Rata-rata Terkontrak:Q", title="Hari rata-rata terkontrak"),
                tooltip=["Metode Pengadaan", alt.Tooltip("Hari Rata-rata Terkontrak:Q", format=".1f"), "Hari Target"])
            tgt = dasar.mark_tick(color="#10261E", thickness=3, size=30).encode(x="Hari Target:Q")
            st.altair_chart((bar + tgt).properties(height=60 * len(g) + 30), use_container_width=True)
            st.caption("Batang = rata-rata hari terkontrak · garis hitam = target hari")

        T.judul(f"Daftar pengadaan yang dihitung ({len(d)})", "#7C3AED")
        tampil = d[["Semester", "Kelompok", "metode", "pltu", "genco", "jenis_biomassa", "mitra_pemasok", "nomor_nodin_rks",
                    "tgl_nodin", "tgl_kontrak", "Hari Terkontrak", "Target", "pic_pengadaan"]].rename(columns={
            "metode": "Metode", "pltu": "PLTU", "genco": "Genco", "jenis_biomassa": "Jenis Biomassa",
            "mitra_pemasok": "Mitra", "nomor_nodin_rks": "Nomor Nodin RKS", "tgl_nodin": "Tgl Nodin RKS",
            "tgl_kontrak": "Tgl Terkontrak", "pic_pengadaan": "PIC Pengadaan"})
        if sm != "Gabungan":
            tampil = tampil.drop(columns=["Semester"])
        tampil = tampil.sort_values(["Kelompok", "Hari Terkontrak"])
        st.dataframe(tampil.style.apply(lambda col: ["background-color:#FEE2E2" if h > t else "background-color:#DCFCE7"
                                                     for h, t in zip(tampil["Hari Terkontrak"], tampil["Target"])],
                                        subset=["Hari Terkontrak"]),
                     hide_index=True, use_container_width=True, height=420,
                     column_config={"Tgl Nodin RKS": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                    "Tgl Terkontrak": st.column_config.DateColumn(format="DD/MM/YYYY")})
        st.caption("🟩 sesuai target · 🟥 melebihi target")
    else:
        st.info("Belum ada pengadaan Molekul yang terkontrak pada periode ini.")

    blm = KJ.belum_terkontrak(DATA, tahun, sm)
    with st.expander(f"⏳ Sudah lewat cut off Nodin RKS tapi belum terkontrak ({len(blm)}) — info saja, tidak masuk rata-rata"):
        if blm.empty:
            st.caption("Tidak ada.")
        else:
            st.dataframe(blm[["Kelompok", "pltu", "jenis_biomassa", "nomor_nodin_rks", "tgl_nodin", "tahapan", "status",
                              "pic_pengadaan"]].rename(columns={"pltu": "PLTU", "jenis_biomassa": "Jenis Biomassa",
                                                                "nomor_nodin_rks": "Nomor Nodin RKS", "tgl_nodin": "Tgl Nodin RKS",
                                                                "tahapan": "Progress", "status": "Status",
                                                                "pic_pengadaan": "PIC Pengadaan"}),
                         hide_index=True, use_container_width=True)
    with st.expander("ℹ️ Cara hitung"):
        st.markdown("""
- **Hari terkontrak** = Tanggal Terkontrak − Tanggal Nodin RKS (hari kalender). Hanya pengadaan **Molekul** berstatus **Terkontrak**.
- **Semester I**: terkontrak s.d. 30 Juni, Nodin RKS paling lambat **31 Maret** (Tender Terbuka), **30 April** (Tender Terbatas), **31 Mei** (Pengadaan & Penunjukan Langsung).
- **Semester II**: terkontrak 1 Juli s.d. 31 Desember, Nodin RKS paling lambat **30 September** (Tender Terbuka), **31 Oktober** (Tender Terbatas), **30 November** (Pengadaan & Penunjukan Langsung).
- **Pengadaan Langsung & Penunjukan Langsung** dirata-rata bersama (target 30 hari). Tender Terbatas target 60 hari, Tender Terbuka 90 hari.
- **% Pencapaian** = 100% − (rata-rata hari − target hari) ÷ 7 × 1% (rumus Excel). Lebih cepat dari target → di atas 100%.
- **% Pencapaian total** = rata-rata % dari 3 kelompok metode. Berlaku otomatis untuk tahun berapa pun (2027, 2028, dst).
""")


# ---------------------------------------------------------------------------
# Halaman: DRP vs Realisasi
# ---------------------------------------------------------------------------
def _tabel_vol(t: pd.DataFrame, tinggi=None):
    kol_vol = [k for k in t.columns if "(MT)" in k]
    cfg = {k: st.column_config.NumberColumn(format="localized") for k in kol_vol}
    for k in ("% Terkontrak", "% Terkontrak + Proses"):
        if k in t.columns:
            cfg[k] = st.column_config.ProgressColumn(k, format="percent", min_value=0, max_value=1)
    kw = {"height": tinggi} if tinggi else {}
    st.dataframe(t, hide_index=True, use_container_width=True, column_config=cfg, **kw)


def halaman_drp():
    T.banner("🎯 DRP vs Realisasi",
             "Bandingkan volume di DRP (Dokumen Rencana Pengadaan) dengan yang sudah terkontrak & masih proses", "emas")
    semua_drp = muat_drp(ENGINE, versi_data())
    th_drp = {int(t) for t in semua_drp["tahun"].dropna()}
    c = st.columns([1, 3])
    opsi = sorted(th_drp | {date.today().year, date.today().year + 1}
                  | ({int(t) for t in DATA["tahun"].dropna()} if not DATA.empty else set()), reverse=True)
    tahun = c[0].selectbox("Tahun DRP", opsi, index=opsi.index(date.today().year), key="drp_tahun")
    drp_th = semua_drp[semua_drp["tahun"] == tahun]
    real_th = DATA[DATA["tahun"] == tahun] if not DATA.empty else DATA
    c[1].caption(f"DRP {tahun}: **{len(drp_th)} paket** · Data tracking tahun {tahun}: **{len(real_th)} pengadaan**. "
                 "Realisasi = data tracking dengan Tahun yang sama. Upload DRP terbaru di tab **⬆️ Update DRP**.")
    nama_tab = ["📊 Ringkasan", "📍 Per lokasi", "📄 Data DRP"] + (["⬆️ Update DRP"] if BISA_EDIT else [])
    tabs = st.tabs(nama_tab)
    if BISA_EDIT:
        with tabs[3]:
            _update_drp(tahun, drp_th)
    with tabs[2]:
        _data_drp(tahun, drp_th)
    if drp_th.empty:
        for t in tabs[:2]:
            with t:
                st.info(f"DRP {tahun} belum ada. " + ("Upload di tab **⬆️ Update DRP**." if BISA_EDIT else
                                                      "Minta editor meng-upload DRP."))
        return

    with tabs[0]:
        rm = D.ringkasan_metode(drp_th, real_th)
        rm = rm[rm[["Paket DRP", "Vol DRP (MT)", "Vol Proses (MT)", "Vol Terkontrak (MT)"]].sum(axis=1) > 0]
        tot = rm[["Paket DRP", "Vol DRP (MT)", "Vol Proses (MT)", "Vol Terkontrak (MT)", "Sisa DRP (MT)"]].sum()
        vd = tot["Vol DRP (MT)"] or 0
        pct = (lambda x: f"{x / vd:.1%}".replace(".", ",") + " dari DRP") if vd else (lambda x: "")
        T.kartu([
            ("Volume DRP", f"{fmt_angka(vd)} MT", "#B45309", f"{int(tot['Paket DRP'])} paket Molekul + Beyond kWh"),
            ("Terkontrak", f"{fmt_angka(tot['Vol Terkontrak (MT)'])} MT", "#16A34A", pct(tot["Vol Terkontrak (MT)"])),
            ("Masih proses", f"{fmt_angka(tot['Vol Proses (MT)'])} MT", "#2563EB", pct(tot["Vol Proses (MT)"])),
            ("Sisa (belum diproses)", f"{fmt_angka(tot['Sisa DRP (MT)'])} MT", "#DC2626",
             pct(tot["Sisa DRP (MT)"]) + " · dijumlah per metode & genco"),
        ])
        per_metode = rm.groupby("Metode", as_index=False)[["Paket DRP", "Vol DRP (MT)", "Vol Proses (MT)",
                                                             "Vol Terkontrak (MT)"]].sum()
        per_metode = D._tambah_persen(per_metode)
        T.judul("Per metode pengadaan", "#B45309")
        panjang = per_metode.melt(id_vars="Metode", value_vars=["Vol Terkontrak (MT)", "Vol Proses (MT)", "Sisa DRP (MT)"],
                                  var_name="Bagian", value_name="Volume")
        panjang["Bagian"] = panjang["Bagian"].str.replace(" (MT)", "", regex=False)
        grafik = alt.Chart(panjang).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("Metode:N", title=None, axis=alt.Axis(labelLimit=220)), x=alt.X("sum(Volume):Q", title="Volume (MT)", stack="zero"),
            color=alt.Color("Bagian:N", scale=alt.Scale(domain=["Vol Terkontrak", "Vol Proses", "Sisa DRP"],
                                                        range=["#16A34A", "#60A5FA", "#FCA5A5"]),
                            legend=alt.Legend(orient="bottom", title=None)),
            order=alt.Order("Bagian:N", sort="descending"),
            tooltip=["Metode", "Bagian", alt.Tooltip("Volume:Q", format=",.0f")])
        st.altair_chart(grafik.properties(height=50 * per_metode["Metode"].nunique() + 60), use_container_width=True)
        _tabel_vol(per_metode)
        T.judul("Per metode × genco", "#7C3AED")
        _tabel_vol(rm)
        nm = D.ringkasan_non_molekul(drp_th, real_th)
        T.judul("Non Molekul (jasa/lainnya)", "#0D9488")
        T.kartu([("Paket DRP", nm["Paket DRP"], "#0D9488", "Non Molekul"),
                 ("Pagu DRP", f"Rp {fmt_angka(nm['Pagu DRP (Rp)'] or 0)}", "#115E59", "total pagu anggaran"),
                 ("Terkontrak", nm["Terkontrak"], "#16A34A", "pengadaan"),
                 ("Masih proses", nm["Proses"], "#2563EB", "pengadaan")])
        with st.expander("ℹ️ Cara hitung"):
            st.markdown(f"""
- **Volume DRP** = total volume paket Molekul + Beyond kWh di DRP {tahun} (versi terakhir yang di-upload).
- **Terkontrak** = Volume Kontrak dari data tracking Tahun {tahun} yang statusnya *Terkontrak*.
- **Masih proses** = Volume Pengadaan dari data tracking Tahun {tahun} yang statusnya *Proses RKS* / *Proses Pengadaan*.
- **Sisa** = Volume DRP − Terkontrak − Proses, dihitung per metode & genco (minimal 0, jadi kelebihan di satu metode tidak mengurangi sisa metode lain).
- Genco yang kosong di data tracking diisi otomatis dari PLTU yang sama.
- DRP tidak memuat **Pengadaan Langsung**, jadi Pengadaan Langsung tampil sebagai realisasi tanpa volume DRP.
- Kalau DRP dimutakhirkan, cukup upload DRP terbaru: DRP lama untuk tahun itu diganti, tahun lain tidak berubah.
""")

    with tabs[1]:
        dl = D.detail_lokasi(drp_th, real_th)
        st.caption("Dicocokkan per **PLTU + jenis biomassa**. Realisasi yang tidak ada di DRP dikumpulkan di baris "
                   "*Di luar DRP*.")
        cari_lok = st.text_input("Cari lokasi / jenis", key="drp_cari")
        if cari_lok.strip():
            dl = dl[dl[["Lokasi", "Jenis", "Genco", "Metode"]].astype(str).agg(" ".join, axis=1).str.lower()
                    .str.contains(cari_lok.strip().lower(), regex=False)]
        _tabel_vol(dl, 600)


def _data_drp(tahun, drp_th):
    urut = {"Molekul": 0, "Beyond kWh": 1, "Non Molekul": 2}
    tampil = drp_th.assign(_u=drp_th["kategori"].map(urut).fillna(3)).sort_values(["_u", "no"])
    tampil = tampil[[k for k, _ in D.KOLOM_DRP]].drop(columns=["tahun"]).reset_index(drop=True)
    for k in ("kategori", "jenis", "lokasi", "genco", "sumber", "moda", "metode"):
        tampil[k] = tampil[k].where(tampil[k].notna(), "")
    tampil = tampil.rename(columns=D.LABEL_DRP)
    c = st.columns([1, 1, 3])
    c[0].download_button(f"⬇️ Download DRP {tahun}", D.buat_excel(drp_th), file_name=f"DRP_{tahun}.xlsx",
                         use_container_width=True, disabled=drp_th.empty)
    c[1].download_button("⬇️ Template DRP kosong", D.buat_excel(drp_th.iloc[0:0]), file_name="Template_DRP.xlsx",
                         use_container_width=True)
    cfg = {"Volume (MT)": st.column_config.NumberColumn(format="localized"),
           "Pagu Anggaran (Rp)": st.column_config.NumberColumn(format="localized"),
           "Waktu Kebutuhan": st.column_config.DateColumn(format="DD/MM/YYYY")}
    if not BISA_EDIT:
        st.dataframe(tampil, hide_index=True, use_container_width=True, height=560, column_config=cfg)
        return
    c[2].caption("Bisa diedit langsung di tabel (tambah/hapus baris juga bisa), lalu tekan 💾 Simpan DRP.")
    cfg |= {"Kategori": st.column_config.SelectboxColumn(options=["Molekul", "Beyond kWh", "Non Molekul"]),
            "Metode Pengadaan": st.column_config.SelectboxColumn(options=K.METODE)}
    kunci = f"drp_ed_{tahun}_{versi_data()}"
    hasil = st.data_editor(tampil, key=kunci, hide_index=True, use_container_width=True, height=560,
                           num_rows="dynamic", column_config=cfg)
    if not hasil.reset_index(drop=True).astype(str).equals(tampil.astype(str)):
        st.info("Ada perubahan DRP yang belum disimpan.")
        if st.button("💾 Simpan DRP", type="primary", key="simpan_drp"):
            balik = {lab: k for k, lab in D.KOLOM_DRP}
            baris = [D.rapikan({balik[k]: v for k, v in r.items()}) for r in hasil.to_dict("records")]
            baris = [r for r in baris if r.get("lokasi") or r.get("jenis") or r.get("volume")]
            db.ganti_drp(ENGINE, tahun, baris, NAMA, "Tabel DRP")
            data_berubah()
            st.toast("DRP tersimpan ✅")
            st.rerun()


def _update_drp(tahun, drp_th):
    st.markdown("""
Upload **DRP terbaru** (file **PDF** seperti *Pembaruan DRP*, atau **Excel** dari tombol *Download DRP / Template*).
Tahun DRP dibaca dari file (judul "... Tahun 2026" di PDF, atau kolom Tahun di Excel).
DRP lama **untuk tahun itu** akan **diganti** dengan yang baru; tahun lain tidak berubah.
""")
    f = st.file_uploader("Pilih file DRP (.pdf / .xlsx)", type=["pdf", "xlsx"], key=f"up_drp_{versi_data()}")
    if not f:
        return
    try:
        with st.spinner("Membaca DRP…"):
            baris = D.baca_pdf(f.getvalue()) if f.name.lower().endswith(".pdf") else D.baca_excel(f.getvalue())
    except Exception as e:
        st.error("File DRP tidak bisa dibaca. Pastikan formatnya sama seperti DRP biasanya / template Excel.")
        st.exception(e)
        return
    if not baris:
        st.error("Tidak ada paket DRP yang terbaca dari file ini.")
        return
    th_file = {r.get("tahun") for r in baris if r.get("tahun")}
    th = st.number_input("Tahun DRP", min_value=2000, max_value=2100, step=1,
                         value=int(th_file.pop()) if len(th_file) == 1 else int(tahun))
    baru = pd.DataFrame(baris)
    baru["volume"] = pd.to_numeric(baru["volume"], errors="coerce")
    lama = muat_drp(ENGINE, versi_data())
    lama = lama[lama["tahun"] == th]
    ring = baru.groupby("kategori").agg(Paket=("jenis", "count"), Volume=("volume", "sum")).reset_index()
    T.kartu([("Paket terbaca", len(baru), "#B45309", f.name[:40]),
             ("Volume (MT)", fmt_angka(baru["volume"].sum()), "#16A34A", "semua kategori"),
             (f"DRP {th} sekarang", f"{len(lama)} paket", "#64748B", "akan diganti")])
    st.dataframe(ring.rename(columns={"kategori": "Kategori"}), hide_index=True,
                 column_config={"Volume": st.column_config.NumberColumn(format="localized")})
    with st.expander("Lihat semua paket yang terbaca"):
        st.dataframe(baru[[k for k, _ in D.KOLOM_DRP]].rename(columns=D.LABEL_DRP), hide_index=True,
                     use_container_width=True)
    if st.button(f"✅ Ganti DRP {th} dengan file ini", type="primary"):
        for r in baris:
            r["tahun"] = th
        n = db.ganti_drp(ENGINE, th, baris, NAMA, f"Upload DRP: {f.name}")
        data_berubah()
        st.success(f"DRP {th} diperbarui: {n} paket ✅")
        st.rerun()


{
    "📊 Ringkasan": halaman_ringkasan,
    "📋 Tracking": halaman_tracking,
    "👥 Per PIC": halaman_pic,
    "✏️ Tambah / Ubah": halaman_form,
    "⏱️ Hari Terkontrak": halaman_hari,
    "🎯 DRP vs Realisasi": halaman_drp,
    "📤 Upload & Download": halaman_upload,
    "⬇️ Download": halaman_download,
    "🕘 Riwayat Update": halaman_riwayat,
}[menu]()
