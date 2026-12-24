import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import init_db, insert_card, get_all_cards, delete_card
from app.extractor import scan_visitor_card

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Visitor Card Scanner", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def home():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/scan")
async def scan_and_save(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file.")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        extracted = scan_visitor_card(image_bytes)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to scan image: {exc}")

    if not extracted["raw_text"]:
        raise HTTPException(status_code=422, detail="No readable text found on the image.")

    saved_record = insert_card(extracted)
    return {"message": "Card scanned and saved successfully.", "card": saved_record}


@app.get("/api/cards")
def list_cards(search: str = ""):
    return {"cards": get_all_cards(search)}


@app.delete("/api/cards/{card_id}")
def remove_card(card_id: int):
    deleted = delete_card(card_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Record not found.")
    return {"message": "Record deleted."}
