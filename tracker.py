"""Read the Master tab without running macros. Amounts stay in rupees."""
import ipaddress
import re
from io import BytesIO
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from zipfile import ZipFile
import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

NET = "Net payable pending"
CR = 10_000_000


def with_query_param(url: str, key: str, value: str) -> str:
    """Return URL with query parameter key set to value."""
    parsed = urlparse(url)
    params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k != key]
    params.append((key, value))
    return urlunparse(parsed._replace(query=urlencode(params)))


def normalize_excel_url(raw_url: str) -> str:
    """Validate an HTTPS Excel URL and convert common cloud share links to direct downloads."""
    url = (raw_url or "").strip()
    if not url:
        raise ValueError("Enter an HTTPS Excel link.")
    if not url.lower().startswith("https://"):
        raise ValueError("Use an HTTPS download address (starting with https://).")

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host or host == "localhost" or host.endswith(".local"):
        raise ValueError("Local or private network URLs are not allowed.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("Local or private network URLs are not allowed.")
    except ValueError as exc:
        if "not allowed" in str(exc):
            raise

    path = parsed.path or ""

    # Google Sheets -> full workbook .xlsx export (preserves Master tab)
    if host == "docs.google.com":
        m = re.match(r"^/spreadsheets/(?:u/\d+/)?d/([a-zA-Z0-9_-]+)", path)
        if m:
            return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=xlsx"

    # Google Drive file share -> direct download
    if host in ("drive.google.com", "drive.usercontent.google.com"):
        m = re.match(r"^/file/(?:u/\d+/)?d/([a-zA-Z0-9_-]+)", path)
        if m:
            return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
        qs = dict(parse_qsl(parsed.query))
        if path in ("/open", "/uc") and qs.get("id"):
            return f"https://drive.google.com/uc?export=download&id={qs['id']}"

    # Dropbox share -> force dl=1
    if host == "dropbox.com" or host.endswith(".dropbox.com"):
        return with_query_param(url, "dl", "1")

    # SharePoint / OneDrive direct download parameter
    if host.endswith(".sharepoint.com") or host == "onedrive.live.com":
        if "/:x:/" in path or "/_layouts/15/" in path or host == "onedrive.live.com":
            return with_query_param(url, "download", "1")

    # GitHub blob -> raw download
    if host == "github.com":
        m = re.match(r"^/([^/]+/[^/]+)/blob/(.+)$", path)
        if m:
            return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}"

    return url

def calculate(d):
    d = d.copy()
    d["Q"] = d.P * d.K
    d["AK"] = d.V + d.AB + d.AI
    d["AL"] = d.AK / d.K.where(d.K.ne(0))
    d["AS"] = d.AK + d.AO + d.AR
    d["AT"] = d.AS / d.K.where(d.K.ne(0))
    d["AU"] = d.AS - d.AJ
    d["AV"] = d.AS - d.Q
    return d

def read_book(blob):
    if not blob.startswith(b"PK"):
        raise ValueError("Expected an Excel download. Preview and sign-in pages cannot be read.")
    with ZipFile(BytesIO(blob)) as z:
        if sum(x.file_size for x in z.infolist()) > 250_000_000:
            raise ValueError("Workbook exceeds the expanded size limit.")
    book = load_workbook(BytesIO(blob),read_only=True,data_only=True)
    if "Master" not in book.sheetnames:
        raise ValueError("Missing Master sheet.")
    rows = book["Master"].iter_rows(min_row=4,max_col=48)
    head = next(rows)
    cols = [get_column_letter(i) for i in range(1,49)]
    names = {k:f"{k} · {' '.join(str(v.value or k).split())}" for k,v in zip(cols,head)}
    names['AV']='AV · '+NET
    for col,label in dict(C='client',D='schedule',H='end date',K='schedule amount',P='deposit rate',
                          V='rental',AB='rental',AI='soa',AJ='deposit',AO='repair',AR='pickup').items():
        if label not in names[col].lower():
            raise ValueError(f"Unexpected Master column {col}. Check header row 4 before using this file.")
    data=[]
    for i,row in enumerate(rows,5):
        record = dict(zip(cols,(c.value for c in row)))
        if not str(record['D'] or '').strip(): continue
        for k in 'K P V AB AI AJ AO AR'.split():
            v=record[k]
            if isinstance(v,str):
                v=v.strip().replace(',','').replace('₹','')
            try:
                record[k]=float(v[:-1])/100 if k=='P' and isinstance(v,str) and v.endswith('%') else float(v or 0)
            except (ValueError,TypeError):
                raise ValueError(f"Check numeric input Master!{k}{i}.")
        data.append(record)
    book.close()
    if not data: raise ValueError("No schedule numbers found in column D.")
    d=calculate(pd.DataFrame(data))
    for k in ['C','D','E','L']:
        d[k]=d[k].fillna('Unspecified').astype(str).str.strip().replace('','Unspecified')
    d['E']=d.E.str.title()
    d['H']=pd.to_datetime(d.H,errors='coerce',dayfirst=True)
    d['Balance']=d.Q-d.AJ
    d['Month']=d.H.dt.to_period('M')
    d['Quarter']=d.H.dt.to_period('Q-MAR')
    return d,names

def group_table(d,key,today):
    g=d.groupby(key,dropna=False,sort=True)
    t=g[['K','AS','Q','AV']].sum()
    t.insert(0,'Count',g.size())
    t['Recovery %']=100*t.AS/t.K.where(t.K.ne(0))
    for k in ['K','AS','Q','AV']: t[k]=t[k]/CR
    if key in ('Quarter','Month'):
        now=pd.Period(today,freq='M' if key=='Month' else 'Q-MAR')
        t.insert(0,'Position',['Undated' if pd.isna(p) else 'Expired' if p<now else 'Upcoming' if p>now else 'Current' for p in t.index])
        t.index=['No end date' if pd.isna(p) else p.strftime('%b %Y') if key=='Month' else f'FY{(p.qyear-1)%100:02}-{p.qyear%100:02} Q{p.quarter}' for p in t.index]
    else: t=t.sort_values('K',ascending=False)
    t.index.name='Client' if key=='C' else key
    return t.rename(columns={'K':'Schedule','AS':'Receipt','Q':'Deposit','AV':NET}).reset_index()
