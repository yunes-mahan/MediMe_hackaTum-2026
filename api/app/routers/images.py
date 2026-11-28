"""Upload and serve question images (private storage; served only through the API)."""
from __future__ import annotations

import logging

from azure.core.exceptions import ResourceNotFoundError
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from openai import OpenAIError
from pydantic import BaseModel

from app.services.azure_openai import get_azure_openai_client
from app.services.question_images import (
    MAX_UPLOAD_BYTES,
    InvalidImage,
    clean_image,
    describe_image,
    load_image,
    store_image,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/images", tags=["images"])


class ImageOut(BaseModel):
    image_id: str
    description: str
    width: int
    height: int


@router.post("", status_code=201, response_model=ImageOut)
async def upload_image(
    file: UploadFile = File(..., description="PNG, JPEG, WebP or GIF, up to 5 MB"),
    question_text: str | None = Form(None, max_length=1000),
) -> ImageOut:
    """Store an image for a question and describe it. Not linked to anything until saved."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        image = clean_image(data)
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    try:
        description = await describe_image(get_azure_openai_client(), image, question_text)
        image_id = await store_image(image)
    except InvalidImage as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except (OpenAIError, RuntimeError, OSError) as exc:
        logger.exception("Image upload failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not store the image. Please try again.") from exc
    return ImageOut(image_id=image_id, description=description, width=image.width, height=image.height)


@router.get("/{image_id}")
async def get_image(image_id: str) -> Response:
    try:
        data, mime = await load_image(image_id)
    except (InvalidImage, ResourceNotFoundError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found") from exc
    # Ids are random and never reused, so the content never changes.
    return Response(
        content=data,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )
