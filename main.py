import os
import uuid
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger

from llm_service import get_provider
from validator import validate_isdoc, clean_xml_response

app = FastAPI(title="ISDOC Parser")

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "gemini")
MAX_REPAIR_ATTEMPTS = 3


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.post("/parse", response_class=HTMLResponse)
async def parse_invoice(
    request: Request,
    file: UploadFile = File(...),
):
    image_data = await file.read()
    mime_type = file.content_type or "image/png"

    llm = get_provider(LLM_PROVIDER)

    # Step 1: Send image to LLM
    raw_xml = await llm.parse_invoice_image(image_data, mime_type)
    xml_text = clean_xml_response(raw_xml)

    # Step 2: Validate and repair loop
    all_attempts = []
    for attempt in range(1, MAX_REPAIR_ATTEMPTS + 1):
        errors = validate_isdoc(xml_text)
        all_attempts.append({"attempt": attempt, "errors": list(errors), "xml_preview": xml_text[:500]})

        if not errors:
            logger.info("Attempt %d: validation passed", attempt)
            break

        logger.info("Attempt %d: validation failed with %d error(s): %s", attempt, len(errors), "; ".join(errors[:5]))

        if attempt < MAX_REPAIR_ATTEMPTS:
            error_text = "\n".join(errors[:20])
            raw_xml = await llm.repair_xml(xml_text, error_text)
            xml_text = clean_xml_response(raw_xml)

    # Step 3: Save result
    file_id = str(uuid.uuid4())
    out_path = OUTPUT_DIR / f"{file_id}.isdoc"
    out_path.write_text(xml_text, encoding="utf-8")

    final_errors = validate_isdoc(xml_text)
    is_valid = len(final_errors) == 0

    if is_valid:
        logger.info("Final result: valid ISDOC document saved as %s", file_id)
    else:
        logger.info("Final result: invalid ISDOC document saved as %s with %d error(s)", file_id, len(final_errors))

    return templates.TemplateResponse(request, "result.html", {
        "is_valid": is_valid,
        "errors": final_errors,
        "attempts": all_attempts,
        "file_id": file_id,
        "xml_preview": xml_text[:2000],
    })


@app.get("/download/{file_id}")
async def download_isdoc(file_id: str):
    path = OUTPUT_DIR / f"{file_id}.isdoc"
    if not path.exists():
        return HTMLResponse("File not found", status_code=404)
    return FileResponse(path, filename=f"{file_id}.isdoc", media_type="application/xml")
