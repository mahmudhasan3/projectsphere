import io
import os
import uuid

import cloudinary.uploader
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import settings

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".pptx",
    ".jpg",
    ".jpeg",
    ".png",
    ".docx",
    ".xlsx",
    ".zip",
    ".txt",
}
MAX_FILE_SIZE_BYTES = settings.MAX_FILE_SIZE_MB * 1024 * 1024


# Validation step: check that the uploaded bytes are a readable PDF
def validate_pdf(contents: bytes) -> bool:
    try:
        reader = PdfReader(io.BytesIO(contents))
        return len(reader.pages) > 0
    except PdfReadError:
        return False


def save_upload_file(file: UploadFile, subfolder: str) -> str:
    """Validates and uploads a file to Cloudinary. Returns the https URL."""

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="This file type is not allowed")

    contents = file.file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File too large (max {settings.MAX_FILE_SIZE_MB}MB)",
        )

    if ext == ".pdf" and not validate_pdf(contents):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF")

    # Storage step: upload to Cloudinary so the file survives server restarts
    filename = f"{uuid.uuid4().hex}{ext}"
    try:
        result = cloudinary.uploader.upload(
            contents,
            resource_type="raw",
            public_id=f"{settings.UPLOAD_DIR}/{subfolder}/{filename}",
        )
    except Exception:
        raise HTTPException(status_code=502, detail="File upload failed, try again")

    return result["secure_url"]
