"""Tampilan: warna, banner judul, kartu angka, badge status.

Ganti warna di sini kalau mau tema lain.
"""
import html

import pandas as pd
import streamlit as st

import konfigurasi as K

# Lambang warna untuk status (dipakai di tabel)
IKON_STATUS = {
    "Proses RKS": "🟣",
    "Proses Pengadaan": "🔵",
    "Terkontrak": "🟢",
    "Gagal": "🔴",
    "Hold": "🟠",
    "Batal": "⚫",
    "Perlu Dicek": "❗",
}

# Gradasi banner per halaman
GRADASI = {
    "hijau": "linear-gradient(120deg,#0B5D45 0%,#13906A 55%,#3CC48A 100%)",
    "biru": "linear-gradient(120deg,#1E3A8A 0%,#2563EB 55%,#38BDF8 100%)",
    "ungu": "linear-gradient(120deg,#4C1D95 0%,#7C3AED 55%,#C084FC 100%)",
    "oranye": "linear-gradient(120deg,#9A3412 0%,#EA580C 55%,#FBBF24 100%)",
    "toska": "linear-gradient(120deg,#115E59 0%,#0D9488 55%,#5EEAD4 100%)",
    "nila": "linear-gradient(120deg,#312E81 0%,#4338CA 50%,#EC4899 100%)",
    "merah": "linear-gradient(120deg,#7F1D1D 0%,#DC2626 55%,#FB923C 100%)",
    "emas": "linear-gradient(120deg,#78350F 0%,#B45309 50%,#FACC15 100%)",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select {
  font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
}
/* latar halaman: hijau muda lembut */
[data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at 100% 0%, #D9F2E6 0%, rgba(217,242,230,0) 40%),
              radial-gradient(circle at 0% 100%, #E3ECFF 0%, rgba(227,236,255,0) 45%), #F2F7F5;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; }

/* sidebar hijau tua */
[data-testid="stSidebar"] {
  background: linear-gradient(185deg, #0A3D30 0%, #0F5C46 60%, #137A5C 100%);
}
[data-testid="stSidebar"] * { color: #F1FBF6; }
[data-testid="stSidebar"] [data-baseweb="select"] *,
[data-testid="stSidebar"] [data-testid="stTextInput"] input { color: #10261E !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div:first-child,
[data-testid="stSidebar"] [data-testid="stTextInput"] input { background: #FFFFFF !important; border-radius: 10px; }
[data-testid="stSidebar"] [data-baseweb="select"] input { background: transparent !important; }
[data-testid="stSidebar"] [data-baseweb="tag"] { background: #F5B83D !important; }
[data-testid="stSidebar"] [data-baseweb="tag"] span, [data-testid="stSidebar"] [data-baseweb="tag"] svg { color: #3B2600 !important; fill: #3B2600 !important; }
[data-testid="stSidebar"] [data-testid="stAlert"] *, [data-testid="stSidebar"] [data-testid="stAlertContainer"] *,
[data-testid="stSidebar"] [role="alert"] * { color: #3B2600 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
  padding: 6px 10px; border-radius: 10px; margin-bottom: 2px; width: 100%;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
  background: rgba(255,255,255,.18); font-weight: 700;
}
[data-testid="stSidebar"] button { background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.35); }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.25); }
[data-testid="stSidebar"] [data-testid="stAlert"] > div { background: #FFF4D6; }

/* banner judul */
.banner { border-radius: 20px; padding: 26px 30px; color: #fff; margin-bottom: 18px;
  box-shadow: 0 10px 30px rgba(15,60,45,.18); position: relative; overflow: hidden; }
.banner::after { content: ""; position: absolute; right: -60px; top: -60px; width: 220px; height: 220px;
  border-radius: 50%; background: rgba(255,255,255,.12); }
.banner h1 { color: #fff !important; font-size: 2rem; font-weight: 800; margin: 0; padding: 0; }
.banner p { margin: 6px 0 0; opacity: .92; font-size: 1rem; }

/* kartu angka */
.kpi-grid { display: flex; flex-wrap: wrap; gap: 14px; margin: 4px 0 18px; }
.kpi { flex: 1 1 150px; min-width: 0; border-radius: 16px; padding: 16px 18px; color: #fff; box-shadow: 0 6px 18px rgba(0,0,0,.10); }
.kpi .lab { font-size: .82rem; letter-spacing: .04em; text-transform: uppercase; opacity: .9; font-weight: 600; }
.kpi .val { font-size: clamp(1.3rem, 1.9vw, 2rem); white-space: nowrap; font-weight: 800; line-height: 1.15; margin-top: 4px; font-variant-numeric: tabular-nums; }
.kpi .sub { font-size: .8rem; opacity: .85; }

/* kartu yang bisa diklik (st.container key "kk_...") */
[class*="st-key-kk_"] { position: relative; gap: 0; margin-bottom: 8px; }
[class*="st-key-kk_"] .kpi { min-height: 132px; margin-bottom: 4px; transition: transform .15s ease, box-shadow .15s ease; }
[class*="st-key-kk_"] .kpi .klik { font-size: .72rem; margin-top: 6px; background: rgba(255,255,255,.22);
  display: inline-block; padding: 2px 9px; border-radius: 999px; font-weight: 600; }
[class*="st-key-kk_"]:hover .kpi { transform: translateY(-3px); box-shadow: 0 12px 26px rgba(0,0,0,.18); }
[class*="st-key-kk_"] div[data-testid="stElementContainer"]:has(.stButton) {
  position: absolute; inset: 0; z-index: 2; margin: 0; }
[class*="st-key-kk_"] .stButton, [class*="st-key-kk_"] .stButton button {
  width: 100%; height: 100%; opacity: 0; cursor: pointer; }

/* judul bagian */
.judul-seksi { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 1.2rem;
  color: #10352A; margin: 22px 0 10px; }
.judul-seksi span.pil { width: 10px; height: 26px; border-radius: 6px; background: var(--w, #13906A); }

/* kotak tabel & grafik */
[data-testid="stDataFrame"], [data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {
  background: #fff; border-radius: 14px; padding: 6px; box-shadow: 0 4px 16px rgba(16,53,42,.08);
}
/* tab */
button[data-baseweb="tab"] { border-radius: 999px; padding: 6px 14px; margin-right: 4px;
  background: #fff; border: 1px solid #CFE3DA; }
button[data-baseweb="tab"][aria-selected="true"] { background: #13906A; border-color: #13906A; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #fff !important; }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none; }

/* form: kelompok berwarna */
.kotak-form { border-left: 6px solid var(--w); background: #fff; border-radius: 12px; padding: 4px 14px; margin: 18px 0 8px;
  font-weight: 800; color: var(--w); font-size: 1.1rem; }
[data-testid="stMetric"] { background: #fff; border-radius: 14px; padding: 12px 16px; box-shadow: 0 4px 14px rgba(16,53,42,.08); }

/* login */
.login-kartu { max-width: 480px; }
</style>
"""


def pasang_gaya():
    st.markdown(CSS, unsafe_allow_html=True)


def banner(judul: str, keterangan: str = "", warna: str = "hijau"):
    st.markdown(
        f'<div class="banner" style="background:{GRADASI.get(warna, GRADASI["hijau"])}">'
        f'<h1>{html.escape(judul)}</h1><p>{keterangan}</p></div>',
        unsafe_allow_html=True)


def kartu(daftar):
    """daftar = [(label, nilai, warna_hex, keterangan_kecil), ...]"""
    isi = "".join(
        f'<div class="kpi" style="background:linear-gradient(135deg,{w} 0%,{_terang(w)} 100%)">'
        f'<div class="lab">{html.escape(lab)}</div><div class="val">{html.escape(str(val))}</div>'
        f'<div class="sub">{html.escape(sub or "")}</div></div>'
        for lab, val, w, sub in daftar)
    st.markdown(f'<div class="kpi-grid">{isi}</div>', unsafe_allow_html=True)


def kartu_klik(daftar, kunci: str):
    """Seperti kartu(), tapi tiap kartu bisa diklik. Mengembalikan index kartu yang diklik (atau None)."""
    diklik = None
    kolom = st.columns(len(daftar), gap="small")
    for i, ((lab, val, w, sub), kol) in enumerate(zip(daftar, kolom)):
        with kol, st.container(key=f"kk_{kunci}_{i}"):
            st.markdown(
                f'<div class="kpi" style="background:linear-gradient(135deg,{w} 0%,{_terang(w)} 100%)">'
                f'<div class="lab">{html.escape(lab)}</div><div class="val">{html.escape(str(val))}</div>'
                f'<div class="sub">{html.escape(sub or "")}</div><div class="klik">🔍 klik untuk rincian</div></div>',
                unsafe_allow_html=True)
            if st.button(f"Rincian {lab}", key=f"kkb_{kunci}_{i}", use_container_width=True):
                diklik = i
    return diklik


def judul(teks: str, warna: str = "#13906A"):
    st.markdown(f'<div class="judul-seksi" style="--w:{warna}"><span class="pil"></span>{html.escape(teks)}</div>',
                unsafe_allow_html=True)


def kotak_form(teks: str, warna: str):
    st.markdown(f'<div class="kotak-form" style="--w:{warna}">{html.escape(teks)}</div>', unsafe_allow_html=True)


def _terang(hexw: str, f=0.35):
    h = hexw.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (int(c + (255 - c) * f) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def _gelap(hexw: str, f=0.35):
    h = hexw.lstrip("#")
    r, g, b = (int(int(h[i:i + 2], 16) * (1 - f)) for i in (0, 2, 4))
    return f"#{r:02X}{g:02X}{b:02X}"


def _tint(hexw: str, alpha=0.18):
    h = hexw.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def label_status(s):
    return f"{IKON_STATUS.get(s, '')} {s}".strip() if isinstance(s, str) and s else s


def warnai_status(df: pd.DataFrame):
    """Styler: kolom bernama status diberi warna lembut; kolom 'Status' berisi teks diwarnai per baris."""
    def warna_kolom(col):
        w = K.STATUS_WARNA.get(col.name)
        if not w:
            return [""] * len(col)
        return [f"background-color:{_tint(w, 0.22)};color:#10261E;font-weight:600" if (pd.notna(v) and v != 0) else ""
                for v in col]

    sty = df.style.apply(warna_kolom, axis=0)
    if "Total" in df.columns:
        sty = sty.apply(lambda c: ["background-color:#E6F4EE;font-weight:800"] * len(c), subset=["Total"])
    angka = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    return sty.format(lambda v: f"{v:,.0f}".replace(",", ".") if pd.notna(v) and float(v).is_integer()
                      else (f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") if pd.notna(v) else "-"),
                      subset=angka)


def css_grid() -> dict:
    """Gaya tabel AgGrid: judul kolom gradasi hijau, baris zebra, badge status berwarna."""
    css = {
        ".ag-root-wrapper": {"border": "1px solid #CFE5DA !important", "border-radius": "14px !important",
                             "overflow": "hidden", "box-shadow": "0 6px 18px rgba(11,93,69,0.10)",
                             "font-family": "'Plus Jakarta Sans','Segoe UI',sans-serif !important"},
        ".ag-header": {"background": "linear-gradient(120deg,#0B5D45 0%,#13906A 60%,#2FAE7C 100%) !important",
                       "border-bottom": "none !important"},
        ".ag-header-row-column": {"background": "transparent !important"},
        ".ag-header-cell, .ag-header-cell-label, .ag-header-cell-text, .ag-header-icon, .ag-header-cell .ag-icon":
            {"color": "#FFFFFF !important", "font-weight": "700 !important", "letter-spacing": "0.2px"},
        ".ag-header-row-column-filter, .ag-floating-filter":
            {"background": "#E8F5EF !important"},
        ".ag-floating-filter .ag-icon": {"color": "#0B5D45 !important"},
        ".ag-floating-filter input": {"border": "1px solid #BFDCCF !important", "border-radius": "8px !important",
                                      "background": "#FFFFFF !important"},
        ".ag-floating-filter input:focus": {"border-color": "#13906A !important",
                                            "box-shadow": "0 0 0 2px rgba(19,144,106,0.25) !important"},
        ".ag-row": {"border-bottom": "1px solid #EEF4F1 !important", "font-size": "14px"},
        ".ag-row-odd": {"background-color": "#F6FBF8 !important"},
        ".ag-row-even": {"background-color": "#FFFFFF !important"},
        ".ag-row-hover": {"background-color": "#DFF3E9 !important"},
        ".ag-row-hover::before": {"background-color": "transparent !important"},
        ".ag-cell": {"display": "flex", "align-items": "center", "color": "#1F2D27"},
        ".ag-cell.ag-right-aligned-cell": {"justify-content": "flex-end"},
        ".ag-pinned-left-cols-container .ag-cell": {"font-weight": "700", "color": "#0B5D45 !important"},
        ".sel-tebal": {"font-weight": "600 !important", "color": "#0F3D30 !important"},
        ".sel-status .ag-cell-value, .sel-status": {"overflow": "visible !important"},
        ".sel-catatan": {"color": "#B91C1C !important", "font-weight": "600 !important"},
        ".ag-paging-panel, .ag-status-bar": {"background": "#F6FBF8 !important"},
    }
    for i, (_, w) in enumerate(K.STATUS_WARNA.items()):
        css[f".st-{i} .ag-cell-value"] = {
            "background": f"{_tint(w, 0.16)} !important", "color": f"{_gelap(w)} !important",
            "border": f"1px solid {_tint(w, 0.45)}", "border-radius": "999px", "padding": "3px 12px",
            "font-weight": "700", "font-size": "13px", "line-height": "20px", "display": "inline-block"}
    return css
