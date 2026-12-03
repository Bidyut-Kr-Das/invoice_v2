# Freight invoice upload dashboard

Upload a scanned transporter bill (PDF with Laser's freight order or work order) and see what was read from it,
next to the scan, with a check of whether the bill agrees with the freight order.

## Run

Needs [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run app.py
```

Open http://localhost:8999 on this PC, or `http://<this-PC-IP>:8999` from the office network.
There is no login. Windows Firewall may ask to allow Python the first time.

To read one bill without the server:

```
uv run parse_invoices.py bill.pdf
```

## How it works

1. **OCR:** each page is read with RapidOCR at 300 DPI, with rotation and skew corrected.
   If Windows Smart App Control blocks pymupdf, the page images are taken straight from the scanned PDF.
2. **Parsing (rules, no per-vendor templates):** fields are found by their labels ("Bill No", "Grand Total", "FO No"),
   the table by its column headings. The page titled "Freight Order" or "Work Order" is parsed as Laser's order.
3. **Checks:** a bill counts as **correct** when
   - vendor PAN, bill no, bill date, FO no, grand total and table rows were all read, and
   - **FO no** on the bill equals the freight order's,
   - **rate**: the bill freight equals the FO rate (or a whole number of trips at it),
   - **totals**: rows plus other charges equal the grand total.

   These checks cover the money side. Names, dates, CN and lorry numbers are not cross-checked, so review them on the scan.

## Files

| File | What it is |
|---|---|
| `parse_invoices.py` | OCR, parsing and checks (`parse_pdf`, `match_check`, `reasons`) |
| `app.py` | FastAPI server: `GET /` page, `POST /api/parse` (raw PDF body), `GET /health` |
| `static/index.html` | Upload page: drop PDFs, see results, "Show invoice" side by side, download JSON |
| `uploads/` | Created on first upload, not in git: every uploaded PDF, its parsed JSON, and `log.csv` (correct yes/no and why) |

## Limits

- One bill is read at a time, about 15–20 s each; more uploads wait in line.
- Bills with no printed FO number (for example a handwritten one) fail the FO check.
- Uploaded PDFs are kept in `uploads/` and never deleted automatically.
