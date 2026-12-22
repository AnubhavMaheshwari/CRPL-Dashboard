from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import hashlib
import html
import os
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st

from charts import (
    breakdown_bar_chart,
    client_risk_scatter,
    deposit_utilization_chart,
    negative_schedules_chart,
    receipt_mix_donut,
    recovery_tier_chart,
    recovery_waterfall_chart,
    timeline_chart,
    top_clients_chart,
)
from tracker import CR, NET, group_table, normalize_excel_url, read_book, with_query_param

st.set_page_config(
    page_title="CRPL | Recovery Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = ZoneInfo("Asia/Kolkata")
PLOTLY_CFG = {"displayModeBar": "hover", "displaylogo": False}


def setting(k):
    if os.getenv(k):
        return os.getenv(k)
    try:
        return st.secrets.get(k, "")
    except FileNotFoundError:
        return ""


def inject_styles():
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1480px;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid rgba(131, 182, 255, 0.12);
        }
        .crpl-hero {
            background: linear-gradient(135deg, rgba(27, 38, 54, 0.95) 0%, rgba(16, 23, 33, 0.98) 100%);
            border: 1px solid rgba(131, 182, 255, 0.18);
            border-radius: 14px;
            padding: 1.15rem 1.4rem;
            margin-bottom: 1rem;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }
        .crpl-eyebrow {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #83B6FF;
            margin-bottom: 0.2rem;
        }
        .crpl-title {
            font-size: 1.65rem;
            font-weight: 700;
            color: #EDF4FF;
            line-height: 1.2;
            margin: 0;
        }
        .crpl-sub {
            font-size: 0.84rem;
            color: #94A3B8;
            margin-top: 0.25rem;
        }
        .crpl-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            align-items: center;
        }
        .crpl-pill {
            background: rgba(131, 182, 255, 0.1);
            border: 1px solid rgba(131, 182, 255, 0.22);
            color: #CFE2FF;
            font-size: 0.78rem;
            font-weight: 500;
            padding: 0.3rem 0.65rem;
            border-radius: 999px;
            white-space: nowrap;
        }
        .crpl-pill-live {
            background: rgba(52, 211, 153, 0.12);
            border-color: rgba(52, 211, 153, 0.3);
            color: #6EE7B7;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
            gap: 0.85rem;
            margin: 0.5rem 0 0.75rem 0;
        }
        .kpi-card {
            background: rgba(27, 38, 54, 0.78);
            border: 1px solid rgba(131, 182, 255, 0.14);
            border-top: 3px solid #83B6FF;
            border-radius: 12px;
            padding: 0.95rem 1.1rem;
        }
        .kpi-card.emerald { border-top-color: #34D399; }
        .kpi-card.amber { border-top-color: #FBBF24; }
        .kpi-card.coral { border-top-color: #F87171; }
        .kpi-card.violet { border-top-color: #A78BFA; }
        .kpi-label {
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 0.35rem;
        }
        .kpi-value {
            font-size: 1.6rem;
            font-weight: 700;
            color: #EDF4FF;
            line-height: 1.15;
            margin-bottom: 0.3rem;
        }
        .kpi-meta {
            font-size: 0.8rem;
            color: #94A3B8;
        }
        .kpi-meta strong {
            color: #CFE2FF;
            font-weight: 600;
        }
        .mini-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
            gap: 0.65rem;
            margin-bottom: 1.1rem;
        }
        .mini-card {
            background: rgba(27, 38, 54, 0.45);
            border: 1px solid rgba(148, 163, 184, 0.14);
            border-radius: 10px;
            padding: 0.65rem 0.85rem;
        }
        .mini-label {
            font-size: 0.72rem;
            color: #94A3B8;
            margin-bottom: 0.18rem;
        }
        .mini-val {
            font-size: 1.05rem;
            font-weight: 600;
            color: #EDF4FF;
        }
        .section-head {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            border-bottom: 1px solid rgba(148, 163, 184, 0.14);
            padding-bottom: 0.35rem;
            margin: 1.15rem 0 0.75rem 0;
        }
        .section-head h3 {
            font-size: 1.08rem;
            font-weight: 650;
            color: #EDF4FF;
            margin: 0;
        }
        .section-head span {
            font-size: 0.78rem;
            color: #94A3B8;
        }
        .chart-title {
            font-size: 0.92rem;
            font-weight: 600;
            color: #DCE8FA;
            margin-bottom: 0.15rem;
        }
        .chart-sub {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-bottom: 0.35rem;
        }
        .drill-banner {
            background: rgba(131, 182, 255, 0.1);
            border: 1px solid rgba(131, 182, 255, 0.25);
            border-radius: 10px;
            padding: 0.5rem 0.85rem;
            font-size: 0.82rem;
            color: #DCE8FA;
            margin-bottom: 0.6rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=60, max_entries=3, show_spinner=False)
def fetch(url, version):
    target = normalize_excel_url(url)
    headers = {"User-Agent": "CRPL-Recovery-Dashboard/1.0"}

    def _download(download_url):
        with requests.get(
            download_url,
            headers=headers,
            timeout=(8, 30),
            stream=True,
            allow_redirects=True,
        ) as response:
            response.raise_for_status()
            buf = bytearray()
            for part in response.iter_content(65536):
                buf.extend(part)
                if len(buf) > 50_000_000:
                    raise ValueError("Download exceeds 50 MB.")
            return bytes(buf), response.url

    data, final_url = _download(target)
    if not data.startswith(b"PK") and ("onedrive.live.com" in final_url or "sharepoint.com" in final_url):
        retry_url = with_query_param(final_url, "download", "1")
        if retry_url != final_url:
            data, final_url = _download(retry_url)
    if not data.startswith(b"PK"):
        raise ValueError(
            "This link returned a web preview or sign-in page instead of an Excel file. "
            "Set sharing to 'Anyone with the link can view' (Google Sheets, Google Drive, OneDrive, Dropbox) "
            "or upload the workbook directly."
        )
    return data, datetime.now(IST)


@st.cache_data(max_entries=4, show_spinner=False)
def parse(blob):
    return read_book(blob)


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "—"


def amount(a):
    return f"₹{a / CR:,.2f} Cr"


def section_header(title, subtitle=""):
    st.markdown(
        f"""
        <div class="section-head">
            <h3>{html.escape(title)}</h3>
            <span>{html.escape(subtitle)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero(source=None, stamp=None, total_rows=None, asof_date=None):
    pills = []
    if source:
        ts = f" · {stamp.strftime('%d %b %Y, %H:%M IST')}" if stamp else ""
        pills.append(f'<span class="crpl-pill crpl-pill-live">● {html.escape(source + ts)}</span>')
    if total_rows is not None:
        pills.append(f'<span class="crpl-pill">{total_rows:,} master schedules</span>')
    if asof_date is not None:
        pills.append(f'<span class="crpl-pill">As of {asof_date:%d %b %Y}</span>')

    return (
        f'<div class="crpl-hero">'
        f'<div>'
        f'<div class="crpl-eyebrow">CRPL · End of Term Portfolio</div>'
        f'<div class="crpl-title">Recovery &amp; Settlement Dashboard</div>'
        f'<div class="crpl-sub">Lease schedule exposure, grand receipts, security deposit adjustments, and net payable position</div>'
        f'</div>'
        f'<div class="crpl-pills">{"".join(pills)}</div>'
        f'</div>'
    )


def render_kpis(d):
    t = d.sum(numeric_only=True)
    rec_pct = pct(t.AS, t.K)
    neg_count = int((d.AV < 0).sum())
    neg_sum = float(d.loc[d.AV < 0, "AV"].sum())
    dep_count = int((d.Q > 0).sum())
    dep_bal = float(t.Q - t.AJ)
    net_accent = "coral" if t.AV < 0 else "emerald"
    bal_accent = "coral" if dep_bal < 0 else "amber"

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Schedule Amount</div>
                <div class="kpi-value">{amount(t.K)}</div>
                <div class="kpi-meta"><strong>{len(d):,}</strong> schedules across <strong>{d.C.nunique():,}</strong> clients</div>
            </div>
            <div class="kpi-card emerald">
                <div class="kpi-label">Grand Receipt (AS)</div>
                <div class="kpi-value">{amount(t.AS)}</div>
                <div class="kpi-meta">Portfolio recovery: <strong>{rec_pct}</strong> of schedule</div>
            </div>
            <div class="kpi-card {net_accent}">
                <div class="kpi-label">Net Payable Pending (AV)</div>
                <div class="kpi-value">{amount(t.AV)}</div>
                <div class="kpi-meta">Signed exact: <strong>₹{t.AV:,.0f}</strong></div>
            </div>
            <div class="kpi-card {bal_accent}">
                <div class="kpi-label">Deposit Balance (Q − AJ)</div>
                <div class="kpi-value">{amount(dep_bal)}</div>
                <div class="kpi-meta"><strong>{dep_count:,}</strong> schedules with deposit</div>
            </div>
        </div>
        <div class="mini-grid">
            <div class="mini-card">
                <div class="mini-label">Extensions (A + B)</div>
                <div class="mini-val">{amount(t.V + t.AB)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">Sale of Assets (AI)</div>
                <div class="mini-val">{amount(t.AI)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">Repair + Pickup (AO + AR)</div>
                <div class="mini-val">{amount(t.AO + t.AR)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">After Adjustment (AU)</div>
                <div class="mini-val">{amount(t.AU)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">Deposit Amount (Q)</div>
                <div class="mini-val">{amount(t.Q)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">Deposit Adjusted (AJ)</div>
                <div class="mini-val">{amount(t.AJ)}</div>
            </div>
            <div class="mini-card">
                <div class="mini-label">Negative Net Schedules</div>
                <div class="mini-val" style="color: {'#F87171' if neg_count else '#6EE7B7'};">{neg_count:,} ({amount(neg_sum)})</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_charts(d, k, asof):
    section_header("Visual analytics", "Interactive charts update automatically with filters and table drilldowns")

    col_left, col_right = st.columns([1.25, 1], gap="medium")
    with col_left:
        head_l, toggle_l = st.columns([2.2, 1])
        head_l.markdown(
            '<div class="chart-title">Expiry Timeline &amp; Recovery %</div>'
            '<div class="chart-sub">Schedule vs Grand Receipt (₹ Cr) across end-date periods</div>',
            unsafe_allow_html=True,
        )
        granularity = toggle_l.segmented_control(
            "Granularity",
            options=["Quarter", "Month"],
            default="Quarter",
            label_visibility="collapsed",
            key=f"{k}timeline_granularity",
        ) or "Quarter"
        st.plotly_chart(timeline_chart(d, granularity, asof), width="stretch", config=PLOTLY_CFG)

    with col_right:
        st.markdown(
            '<div class="chart-title">Net Recovery Waterfall Bridge</div>'
            '<div class="chart-sub">Receipt inflows minus deposit offset to Net Payable Pending</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(recovery_waterfall_chart(d), width="stretch", config=PLOTLY_CFG)

    tab_clients, tab_mix, tab_risk = st.tabs(
        ["Clients & Concentration", "Portfolio Mix (Status · Asset · FY)", "Receipts, Deposits & Shortfalls"]
    )

    with tab_clients:
        c1, c2 = st.columns([1.05, 1], gap="medium")
        with c1:
            tc_head, tc_ctrl = st.columns([1.5, 1.2])
            tc_head.markdown(
                '<div class="chart-title">Top 10 Clients</div>'
                '<div class="chart-sub">Schedule vs Grand Receipt in ₹ Cr</div>',
                unsafe_allow_html=True,
            )
            sort_mode = tc_ctrl.selectbox(
                "Rank clients by",
                ["Largest schedule", "Worst shortfall", "Highest net payable"],
                label_visibility="collapsed",
                key=f"{k}client_rank_mode",
            )
            st.plotly_chart(top_clients_chart(d, top_n=10, mode=sort_mode), width="stretch", config=PLOTLY_CFG)
        with c2:
            st.markdown(
                '<div class="chart-title">Client Exposure vs Recovery Matrix</div>'
                '<div class="chart-sub">Bubble size = schedule count · dashed line = 100% recovery</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(client_risk_scatter(d), width="stretch", config=PLOTLY_CFG)

    with tab_mix:
        m1, m2, m3 = st.columns(3, gap="medium")
        with m1:
            st.markdown(
                '<div class="chart-title">By Case Status</div>'
                '<div class="chart-sub">Schedule, Receipt &amp; Net Pending (₹ Cr)</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(breakdown_bar_chart(d, "E", "Case status", horizontal=True), width="stretch", config=PLOTLY_CFG)
        with m2:
            st.markdown(
                '<div class="chart-title">By Asset Category</div>'
                '<div class="chart-sub">Top categories by Schedule exposure</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(breakdown_bar_chart(d, "L", "Asset category", horizontal=True), width="stretch", config=PLOTLY_CFG)
        with m3:
            st.markdown(
                '<div class="chart-title">By Financial Year</div>'
                '<div class="chart-sub">Cohort comparison from Master column A</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(breakdown_bar_chart(d, "A", "Financial year", horizontal=False), width="stretch", config=PLOTLY_CFG)

    with tab_risk:
        r1, r2 = st.columns(2, gap="medium")
        with r1:
            st.markdown(
                '<div class="chart-title">Grand Receipt Composition</div>'
                '<div class="chart-sub">Share of Extensions, Sale of Assets, and Repair + Pickup</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(receipt_mix_donut(d), width="stretch", config=PLOTLY_CFG)
        with r2:
            st.markdown(
                '<div class="chart-title">Deposit Utilization</div>'
                '<div class="chart-sub">Security Deposit vs Adjusted vs Remaining Balance</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(deposit_utilization_chart(d), width="stretch", config=PLOTLY_CFG)

        r3, r4 = st.columns(2, gap="medium")
        with r3:
            st.markdown(
                '<div class="chart-title">Schedule Recovery % Distribution</div>'
                '<div class="chart-sub">Count and schedule value across recovery brackets</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(recovery_tier_chart(d), width="stretch", config=PLOTLY_CFG)
        with r4:
            st.markdown(
                '<div class="chart-title">Top Negative Net Schedules (AV &lt; 0)</div>'
                '<div class="chart-sub">Largest shortfalls where Grand Receipt &lt; Deposit</div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(negative_schedules_chart(d, top_n=12), width="stretch", config=PLOTLY_CFG)


def panel(frame, key, label, identity, asof):
    st.markdown(f"**{label}**")
    summary = group_table(frame, key, asof)
    cfg = {
        c: st.column_config.NumberColumn(
            format="%.2f%%" if c == "Recovery %" else "₹%.3f Cr"
        )
        for c in ["Schedule", "Receipt", "Deposit", NET, "Recovery %"]
    }
    event = st.dataframe(
        summary,
        hide_index=True,
        width="stretch",
        height=305,
        on_select="rerun",
        selection_mode="single-row",
        key=identity + key,
        column_config=cfg,
    )
    if event.selection.rows:
        return summary.iloc[event.selection.rows[0], 0]
    return None


def ledgers(d, names):
    mapping = {
        "D": "Schedule",
        "C": "Client",
        "E": "Status",
        "H": "End date",
        "AS": "Grand receipt",
        "Q": "Deposit",
        "P": "Deposit %",
        "AJ": "Adjusted",
        "K": "Schedule amount",
        "AU": "After adjustment",
        "AV": NET,
    }
    table = d[["D", "C", "AV", "AS", "Q", "Balance", "AJ", "P", "K", "E", "H", "AU"]].rename(columns=mapping).copy()
    table["Deposit %"] *= 100
    table["End date"] = table["End date"].dt.strftime("%d %b %Y")
    cfg = {
        c: st.column_config.NumberColumn(format="%.2f%%" if c == "Deposit %" else "₹%.2f")
        for c in table.select_dtypes("number")
    }

    h_left, h_right = st.columns([3, 1])
    with h_left:
        section_header("Schedule details", "Amounts in ₹ · Export reflects current filters and drilldown")
    with h_right:
        csv_bytes = table.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Download CSV",
            data=csv_bytes,
            file_name=f"crpl_recovery_{datetime.now(IST):%Y%m%d_%H%M}.csv",
            mime="text/csv",
            width="stretch",
        )

    all_tab, dep_tab, negative_tab = st.tabs(
        [
            f"All schedules ({len(table):,})",
            f"Deposits ({int((table.Deposit > 0).sum()):,})",
            f"Negative net ({int((table[NET] < 0).sum()):,})",
        ]
    )
    for tab, subset in [
        (all_tab, table),
        (dep_tab, table[table.Deposit > 0].sort_values("Deposit", ascending=False)),
        (negative_tab, table[table[NET] < 0].sort_values(NET)),
    ]:
        with tab:
            st.caption(
                f"{len(subset):,} schedules   •   Deposit {amount(subset.Deposit.sum())}   •   "
                f"Net ₹{subset[NET].sum():,.2f}   •   Table amounts in ₹"
            )
            st.dataframe(subset, hide_index=True, width="stretch", column_config=cfg, height=420)

    with st.expander("All Master columns • calculated values"):
        full = d[list(names)].rename(columns=names).copy()
        for c in full.select_dtypes("object"):
            full[c] = full[c].fillna("").astype(str)
        st.dataframe(full, hide_index=True, width="stretch")


def _activate_shared_link(raw_link):
    cleaned = (raw_link or "").strip()
    normalize_excel_url(cleaned)
    st.session_state["shared_url"] = cleaned
    st.query_params["url"] = cleaned


def _clear_shared_link():
    st.session_state.pop("shared_url", None)
    for param in ("url", "excel"):
        if param in st.query_params:
            del st.query_params[param]


inject_styles()
env_url = setting("EXCEL_URL")
env_path = setting("EXCEL_FILE")

if not (env_url or env_path):
    qp_url = (st.query_params.get("url") or st.query_params.get("excel") or "").strip()
    if "shared_url" not in st.session_state and qp_url:
        st.session_state["shared_url"] = qp_url

shared_url = "" if (env_url or env_path) else st.session_state.get("shared_url", "").strip()
active_url = env_url or shared_url

st.sidebar.markdown("### CRPL Controls")
asof = st.sidebar.date_input("Position as of", datetime.now(IST).date())
sb1, sb2 = st.sidebar.columns(2)
if sb1.button("Refresh", width="stretch"):
    st.session_state["version"] = datetime.now(IST).timestamp()
if sb2.button("Reset filters", width="stretch"):
    st.session_state["epoch"] = st.session_state.get("epoch", 0) + 1

sidebar_summary = st.sidebar.empty()

if not (env_url or env_path):
    with st.sidebar.expander("Shareable Excel link", expanded=bool(shared_url)):
        with st.form("sidebar_link_form", clear_on_submit=False):
            sb_link = st.text_input(
                "Workbook HTTPS URL",
                value=shared_url,
                placeholder="https://docs.google.com/... or OneDrive / Dropbox",
            )
            c_load, c_clear = st.columns(2)
            load_clicked = c_load.form_submit_button("Load link", width="stretch")
            clear_clicked = c_clear.form_submit_button("Clear", width="stretch")
        if load_clicked:
            try:
                _activate_shared_link(sb_link)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if clear_clicked:
            _clear_shared_link()
            st.rerun()
        if shared_url:
            st.caption("Share this app URL (`?url=...` is synced in your address bar) or copy the query string below:")
            st.code(f"?url={quote(shared_url, safe='')}", language="text")

st.sidebar.caption(
    "Automatic checks every 60 seconds while open."
    if active_url or env_path
    else "Upload mode · Replace the file or paste a shareable link."
)
with st.sidebar.expander("Formula & field reference", expanded=False):
    st.markdown(
        "**Net payable pending (`AV`)**  \nGrand receipt − full deposit (`AS − Q`)\n\n"
        "**Deposit balance**  \nDeposit − adjustment (`Q − AJ`)\n\n"
        "**After adjustment (`AU`)**  \nGrand receipt − adjustment (`AS − AJ`)\n\n"
        "**Grand receipt (`AS`)**  \nExtensions (`V + AB`) + SOA (`AI`) + Repair (`AO`) + Pickup (`AR`)"
    )

hero_box = st.empty()
hero_box.markdown(render_hero(asof_date=asof), unsafe_allow_html=True)
upload = None
if not (active_url or env_path):
    link_tab, upload_tab = st.tabs(["Paste Shareable Excel Link", "Upload Excel Snapshot"])
    with link_tab:
        with st.form("landing_link_form"):
            pasted = st.text_input(
                "Shareable Excel URL (Google Sheets, Google Drive, OneDrive / SharePoint, Dropbox, or direct .xlsx)",
                placeholder="https://docs.google.com/spreadsheets/d/.../edit?usp=sharing",
            )
            submitted = st.form_submit_button("Load workbook from link", type="primary")
        if submitted:
            try:
                _activate_shared_link(pasted)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        st.caption(
            "Tip: Set sharing to **Anyone with the link can view**. Once loaded, the dashboard URL updates with `?url=...` "
            "so anyone you share that link with sees the live dashboard automatically."
        )
    with upload_tab:
        upload = st.file_uploader(
            "Upload CRPL Excel Snapshot (.xlsx or .xlsm • Master tab with headers in row 4)",
            type=["xlsx", "xlsm"],
        )
    if not upload:
        st.info(
            "Paste a shareable Excel link or upload a workbook above to launch KPIs, interactive recovery charts, and drilldowns."
        )
        st.stop()


@st.fragment(run_every=60 if (active_url or env_path) else None)
def show():
    try:
        if active_url:
            blob, stamp = fetch(active_url, st.session_state.get("version", 0))
            source = "Live feed" if env_url else "Shared link"
        elif env_path:
            blob = Path(env_path).read_bytes()
            stamp = datetime.fromtimestamp(Path(env_path).stat().st_mtime, IST)
            source = "Local workbook"
        else:
            blob = upload.getvalue()
            stamp = None
            source = "Uploaded snapshot"
        data, names = parse(blob)
    except ValueError as exc:
        st.error(str(exc))
        if not env_url and shared_url:
            if st.button("Clear link and choose another source"):
                _clear_shared_link()
                st.rerun()
        return
    except requests.RequestException as exc:
        st.error(f"Could not download the Excel link ({exc.__class__.__name__}). Check that the link is public and reachable.")
        if not env_url and shared_url:
            if st.button("Clear link and choose another source"):
                _clear_shared_link()
                st.rerun()
        return
    except Exception:
        st.error(
            "Could not load the workbook. Check file access, download permissions and the Master layout. "
            "No current figures are displayed."
        )
        if not env_url and shared_url:
            if st.button("Clear link and choose another source"):
                _clear_shared_link()
                st.rerun()
        return

    hero_box.markdown(
        render_hero(source=source, stamp=stamp, total_rows=len(data), asof_date=asof),
        unsafe_allow_html=True,
    )

    k = str(st.session_state.get("epoch", 0))
    f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
    query = f1.text_input("Client or schedule", placeholder="Search by name or number", key=k + "search")
    status = f2.multiselect("Case status", sorted(data.E.unique()), key=k + "status")
    asset = f3.multiselect("Asset category", sorted(data.L.unique()), key=k + "asset")
    fy = f4.multiselect("Financial year", sorted(data.A.dropna().astype(str).unique()), key=k + "fy")

    d = data
    if query:
        d = d[d.C.str.contains(query, case=False, regex=False) | d.D.str.contains(query, case=False, regex=False)]
    if status:
        d = d[d.E.isin(status)]
    if asset:
        d = d[d.L.isin(asset)]
    if fy:
        d = d[d.A.astype(str).isin(fy)]

    if d.empty:
        st.info("No matches for the current filters. Click **Reset filters** in the sidebar to start again.")
        return

    top = st.container()
    charts_box = st.container()

    section_header(
        "Expiry and clients drilldown",
        "Amounts in ₹ crore · Click a row in Quarter, Month, or Client to narrow everything above and below",
    )
    drill_notice = st.empty()
    identity = hashlib.sha256(repr((k, query, status, asset, fy, asof)).encode() + blob).hexdigest()
    p1, p2, p3 = st.columns([1.1, 1.1, 1])
    active_drill = []
    for slot, key, label in [(p1, "Quarter", "By quarter"), (p2, "Month", "By month"), (p3, "C", "Clients")]:
        with slot:
            chosen = panel(d, key, label, identity, asof)
        if chosen is not None:
            active_drill.append((label, str(chosen)))
            if key == "C":
                d = d[d.C == chosen]
            elif chosen == "No end date":
                d = d[d[key].isna()]
            else:
                period = sorted(d[key].dropna().unique())[list(group_table(d, key, asof)[key]).index(chosen)]
                d = d[d[key] == period]
            identity += str(chosen)

    if active_drill:
        summary_txt = "  •  ".join(f"<b>{html.escape(lbl)}:</b> {html.escape(val)}" for lbl, val in active_drill)
        drill_notice.markdown(
            f'<div class="drill-banner">Active drilldown — {summary_txt} &nbsp;(click the selected row again to clear)</div>',
            unsafe_allow_html=True,
        )

    with sidebar_summary.container():
        t_side = d.sum(numeric_only=True)
        st.divider()
        st.markdown(
            f"**Filtered scope**  \n"
            f"{len(d):,} / {len(data):,} schedules · {d.C.nunique():,} clients  \n"
            f"Recovery: **{pct(t_side.AS, t_side.K)}** · Net: **{amount(t_side.AV)}**"
        )

    with top:
        render_kpis(d)

    with charts_box:
        render_charts(d, k, asof)

    ledgers(d, names)


show()
