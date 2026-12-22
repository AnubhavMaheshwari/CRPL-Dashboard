# CRPL recovery dashboard

## Start on Windows

Install Python 3.12, extract the ZIP and double-click run.bat. The first run installs packages in a local virtual environment. Upload a trusted .xlsx or .xlsm workbook in the browser for a snapshot. To follow saved changes on this PC, drag the workbook onto run.bat instead. A locally synced OneDrive file works too. Keep the terminal open. Ctrl+C stops the app.

To run manually from this folder in a Python environment, use

    python -m pip install -r requirements.txt
    python -m streamlit run app.py --server.address localhost

## Shareable Excel links

If `EXCEL_URL` and `EXCEL_FILE` are not set, anyone opening the dashboard can paste a shareable HTTPS link directly in the **Paste Shareable Excel Link** tab (or sidebar **Shareable Excel link** panel), or open the dashboard directly with a `?url=...` query parameter:

    https://your-app.streamlit.app/?url=https%3A%2F%2Fdocs.google.com%2Fspreadsheets%2Fd%2F...

Supported link types (must be shared as **Anyone with the link can view** with no login required):
- **Google Sheets** (`docs.google.com/spreadsheets/d/...`) — automatically exported as `.xlsx` so the `Master` tab is read.
- **Google Drive** (`drive.google.com/file/d/...` or `?id=...`) — automatically converted to a direct download.
- **OneDrive / SharePoint** (`1drv.ms`, `onedrive.live.com`, `*.sharepoint.com`) — automatically appends `download=1`.
- **Dropbox** (`dropbox.com/...`) — automatically forces `dl=1`.
- **GitHub / Direct HTTPS `.xlsx` or `.xlsm` links**.

## Connect a regularly updated file

Use one setting in .streamlit/secrets.toml or an environment variable. An EXCEL_URL takes priority over EXCEL_FILE.

    EXCEL_FILE = 'C:\Users\YourName\OneDrive\Tracker.xlsx'

For a server-accessible HTTPS Excel download, use

    EXCEL_URL = "https://example.org/your-authorized-download.xlsx"

The URL must return the workbook without interactive login. Microsoft preview links, expiring links and links requiring Microsoft sign-in may need a separate authenticated integration. Do not make confidential workbooks public. Download limit 50 MB, expanded workbook limit 250 MB. No macros run. The app checks every 60 seconds while open. Downloads are cached for 60 seconds. Reconnect forces another check. The original Excel file stays unchanged. An uploaded snapshot must be replaced manually.

## Share privately

If your organization permits this hosting, put only the code, requirements and .streamlit/config.toml in a private GitHub repository. Deploy app.py at https://share.streamlit.io, keep the app private, add EXCEL_URL in app secrets and invite authorized viewers. A local PC path is unavailable to a cloud server. Keep secrets.toml, the workbook and its link out of Git. Every viewer can see and download the displayed data, including all Master columns. Filters do not restrict access. There is no built-in app password or per-client isolation.

## Reading the report

Search by client or schedule and filter status, category and FY. Use the row selectors from left to right to narrow quarter, month and client. Clear filters resets the selections. Scroll horizontally in wide tables. Expiry uses H, April–March quarters and the selected date. The current month or quarter is current even when a specific end date has passed. Blank dates appear separately. Source FY comes from A.

Master headers must be in row 4. Rows from 5 onward with a schedule number in D count once each. Inputs use rupees and fractional deposit rates (0.10 or 10%). Blank amounts and rates count as zero. Save and recalculate Excel before use because formula inputs outside the derived columns depend on stored Excel values. Check missing inputs if figures look low.

| Column | Rule |
|---|---|
| Q | P × K |
| AK | V + AB + AI |
| AL | AK ÷ K |
| AS | AK + AO + AR |
| AT | AS ÷ K |
| AU | AS − AJ |
| AV | AS − Q |

The dashboard uses the grand receipt, including repair and pickup. W only describes the auto-extension received amount. Deposit balance is Q − AJ. Group recovery is sum(AS) ÷ sum(K). Zero denominators show no percentage. Negative amounts remain signed. Totals use unrounded figures. A positive overall net is not guaranteed. The app calculates AV for future rows even if the Excel formula has not been extended.

To compare saved Master results and group totals, run the command below with the workbook's actual path.

    python check.py "CRPL-Tracker.xlsx"
