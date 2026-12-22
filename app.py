from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import hashlib, os
import pandas as pd
import requests
import streamlit as st
from tracker import CR, NET, read_book, group_table

st.set_page_config(page_title="CRPL | Recovery",layout="wide")
IST=ZoneInfo("Asia/Kolkata")
def setting(k):
    if os.getenv(k): return os.getenv(k)
    try: return st.secrets.get(k,"")
    except FileNotFoundError: return ""

url=setting("EXCEL_URL")
path=setting("EXCEL_FILE")
st.caption("CRPL    /    END OF TERM")
st.title("Recovery dashboard")
upload=None
if not (url or path):
    upload=st.file_uploader("Link an Excel snapshot • Master tab",type=["xlsx","xlsm"])
    if not upload:
        st.info("Choose the tracker above. To follow saved changes, configure EXCEL_FILE or EXCEL_URL as described in README.md.")
        st.stop()

@st.cache_data(ttl=60,max_entries=3,show_spinner=False)
def fetch(url,version):
    if not url.startswith('https://'): raise ValueError("Use an HTTPS download address.")
    with requests.get(url,timeout=(8,30),stream=True) as response:
        response.raise_for_status()
        buf=bytearray()
        for part in response.iter_content(65536):
            buf.extend(part)
            if len(buf)>50_000_000: raise ValueError("Download exceeds 50 MB.")
    return bytes(buf),datetime.now(IST)

@st.cache_data(max_entries=4,show_spinner=False)
def parse(blob): return read_book(blob)

def pct(a,b): return f"{100*a/b:.1f}%" if b else "—"
def amount(a): return f"₹{a/CR:,.2f} Cr"

def panel(frame,key,label,identity):
    st.subheader(label)
    summary=group_table(frame,key,asof)
    event=st.dataframe(summary,hide_index=True,height=305,on_select="rerun",
        selection_mode='single-row',key=identity+key,
        column_config={c:st.column_config.NumberColumn(format='%.2f%%' if c=='Recovery %' else '%.4f') for c in ['Schedule','Receipt','Deposit',NET,'Recovery %']})
    if event.selection.rows:
        return summary.iloc[event.selection.rows[0],0]
    return None

def ledgers(d):
    mapping={'D':'Schedule','C':'Client','E':'Status','H':'End date','AS':'Grand receipt','Q':'Deposit',
             'P':'Deposit %','AJ':'Adjusted','K':'Schedule amount','AU':'After adjustment','AV':NET}
    table=d[['D','C','AV','AS','Q','Balance','AJ','P','K','E','H','AU']].rename(columns=mapping).copy()
    table['Deposit %']*=100
    table['End date']=table['End date'].dt.strftime('%d %b %Y')
    cfg={c:st.column_config.NumberColumn(format='%.2f%%' if c=='Deposit %' else '%.2f') for c in table.select_dtypes('number')}
    all_tab,dep_tab,negative_tab=st.tabs(['All schedules','Deposits','Negative net'])
    for tab,subset in [(all_tab,table),(dep_tab,table[table.Deposit>0].sort_values('Deposit',ascending=False)),(negative_tab,table[table[NET]<0].sort_values(NET))]:
        with tab:
            st.caption(f"{len(subset):,} schedules   •   Deposit {amount(subset.Deposit.sum())}   •   Net ₹{subset[NET].sum():,.2f}   •   Table amounts in ₹")
            st.dataframe(subset,hide_index=True,column_config=cfg,height=420)
    with st.expander("All Master columns • calculated values"):
        full=d[list(names)].rename(columns=names).copy()
        for c in full.select_dtypes('object'): full[c]=full[c].fillna('').astype(str)
        st.dataframe(full,hide_index=True)

asof=st.sidebar.date_input('Position as of',datetime.now(IST).date())
if st.sidebar.button("Reconnect / refresh"):
    st.session_state['version']=datetime.now(IST).timestamp()
if st.sidebar.button("Clear filters"):
    st.session_state['epoch']=st.session_state.get('epoch',0)+1
st.sidebar.caption('Automatic checks every 60 seconds while open.' if url or path else 'Upload mode • Replace the file to refresh.')
st.sidebar.markdown("**Net payable pending**  \nGrand receipt − full deposit (AS − Q)\n\n**Deposit balance**  \nDeposit − adjustment (Q − AJ)\n\n**After adjustment**  \nGrand receipt − adjustment (AS − AJ)")

@st.fragment(run_every=60 if url or path else None)
def show():
    global names
    try:
        now=datetime.now(IST)
        if url:
            blob,stamp=fetch(url,st.session_state.get('version',0))
            source='Download checked'
        elif path:
            blob=Path(path).read_bytes()
            stamp=datetime.fromtimestamp(Path(path).stat().st_mtime,IST)
            source='Local workbook saved'
        else:
            blob=upload.getvalue()
            stamp=None
            source='Uploaded snapshot'
        data,names=parse(blob)
    except ValueError as exc:
        st.error(str(exc));return
    except Exception:
        st.error("Could not load the workbook. Check file access, download permissions and the Master layout. No current figures are displayed.");return
    st.caption(f"{source} {stamp.strftime('%d %b %Y, %H:%M:%S IST') if stamp else ''}   •   {len(data):,} schedules   •   Positions on {asof:%d %b %Y}")
    k=str(st.session_state.get('epoch',0))
    a,b,c,e=st.columns([2,1,1,1])
    query=a.text_input("Client or schedule",placeholder="Search by name or number",key=k+'search')
    status=b.multiselect("Case status",sorted(data.E.unique()),key=k+'status')
    asset=c.multiselect("Asset category",sorted(data.L.unique()),key=k+'asset')
    fy=e.multiselect("Financial year",sorted(data.A.dropna().astype(str).unique()),key=k+'fy')
    d=data
    if query: d=d[d.C.str.contains(query,case=False,regex=False)|d.D.str.contains(query,case=False,regex=False)]
    if status: d=d[d.E.isin(status)]
    if asset: d=d[d.L.isin(asset)]
    if fy: d=d[d.A.astype(str).isin(fy)]
    if d.empty: st.info('No matches. Clear filters to start again.');return
    top=st.container()
    st.markdown('#### Expiry and clients')
    st.caption("Amounts in ₹ crore. Select a quarter, then a month or client to narrow the totals and details. Clear a selection by clicking it again.")
    identity=hashlib.sha256(repr((k,query,status,asset,fy,asof)).encode()+blob).hexdigest()
    a,b,c=st.columns([1.1,1.1,1])
    for slot,key,label in [(a,'Quarter','By quarter'),(b,'Month','By month'),(c,'C','Clients')]:
        with slot: chosen=panel(d,key,label,identity)
        if chosen is not None:
            if key=='C': d=d[d.C==chosen]
            elif chosen=='No end date': d=d[d[key].isna()]
            else:
                period=sorted(d[key].dropna().unique())[list(group_table(d,key,asof)[key]).index(chosen)]
                d=d[d[key]==period]
            identity+=str(chosen)
    with top:
        t=d.sum(numeric_only=True)
        st.markdown(f"#### {len(d):,} schedules  ·  {d.C.nunique():,} clients")
        items=[('Schedule amount',amount(t.K)),('Grand receipt',amount(t.AS)),('Recovery',pct(t.AS,t.K)),
               ('Net payable pending',amount(t.AV)),('Sale of assets',amount(t.AI)),('Extensions A + B',amount(t.V+t.AB)),
               ('Repair + pickup',amount(t.AO+t.AR)),('After adjustment',amount(t.AU)),
               ('Deposit amount',amount(t.Q)),('Deposit adjusted',amount(t.AJ)),('Deposit balance',amount(t.Q-t.AJ)),
               ('Negative schedules',str((d.AV<0).sum()))]
        for i in range(0,len(items),4):
            for slot,(name,val) in zip(st.columns(4),items[i:i+4]):
                slot.metric(name,val,border=True)
        st.caption(f"Signed net ₹{t.AV:,.2f}   •   {int((d.Q>0).sum())} schedules with deposit   •   Recovery uses total receipts divided by total schedule amount.")
    st.subheader("Schedule details")
    ledgers(d)
show()
