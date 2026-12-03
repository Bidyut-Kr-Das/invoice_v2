"""Invoice upload dashboard: drop a bill PDF in the page, see what the parser read.
    python app.py   -> http://<this-PC-IP>:8020 (office network, no login, like sheet-data-automation's upload page)
"""
import csv, json, os, tempfile, threading
from datetime import datetime
from pathlib import Path
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
import parse_invoices
from parse_invoices import reasons

MAX_BYTES = 20 * 1024 * 1024
ONE_AT_A_TIME = threading.Lock()  # OCR takes ~16 s and a lot of memory; parallel parses ran slower on this PC
LOGS = Path(__file__).parent / "uploads"
LOG_CSV, LOG_LOCK = LOGS / "log.csv", threading.Lock()
app = FastAPI(title="invoice-dashboard")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html", media_type="text/html")


@app.get("/health")
def health():
    return JSONResponse({"status": "ok"}, headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"})


@app.post("/api/parse")
async def parse(request: Request, name: str = "upload.pdf"):
    data = await request.body()  # raw PDF bytes, so python-multipart is not needed
    if len(data) > MAX_BYTES:
        return JSONResponse({"error": "PDF is larger than 20 MB."}, status_code=413)
    if not data.startswith(b"%PDF"):
        return JSONResponse({"error": "This file is not a PDF."}, status_code=422)
    return await run_in_threadpool(work, Path(name).name, data, request.client.host if request.client else "")


def work(name, data, ip):
    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        with ONE_AT_A_TIME:
            r = parse_invoices.parse_pdf(Path(tmp))
        r["file"] = name
        r["problems"] = reasons(r)  # same verdict as the Drive batch report: empty list = correct
    except Exception as e:  # unreadable or odd PDF: tell the page, keep serving
        r = {"file": name, "error": f"{type(e).__name__}: {e}", "problems": ["error"]}
    finally:
        os.unlink(tmp)
    log(r, data, ip)
    return JSONResponse(r, status_code=422) if r.get("error") else r


def log(r, data, ip):
    """Keep every upload: the PDF, its parsed JSON, and one line in uploads/log.csv (correct or what was wrong)."""
    now = datetime.now()
    stem = f"{now:%Y%m%d-%H%M%S}_{Path(r['file']).stem}"
    LOGS.mkdir(exist_ok=True)
    (LOGS / f"{stem}.pdf").write_bytes(data)
    (LOGS / f"{stem}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    b, fo = r.get("bill") or {}, r.get("freight_order") or {}
    row = [f"{now:%Y-%m-%d %H:%M:%S}", ip, r["file"], b.get("vendor"), b.get("bill_no"), b.get("bill_date"),
           b.get("fo_no"), fo.get("fo_no"), b.get("grand_total"), "yes" if not r["problems"] else "no",
           "; ".join(r["problems"]), r.get("error"), stem]
    new = not LOG_CSV.exists()
    with LOG_LOCK, open(LOG_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "uploaded_from", "file", "vendor", "bill_no", "bill_date", "fo_no_bill", "fo_no_fo",
                        "grand_total", "correct", "problems", "error", "saved_as"])
        w.writerow(row)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8999)
