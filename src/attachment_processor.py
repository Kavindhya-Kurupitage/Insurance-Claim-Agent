import base64
import io
import logging
from dataclasses import dataclass, field

from openai import OpenAI
from pypdf import PdfReader

import config

logger = logging.getLogger(__name__)

IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/bmp",
    "image/tiff",
}

PDF_MIME_TYPES = {"application/pdf"}


@dataclass
class EmailAttachment:
    filename: str
    mime_type: str
    data: bytes
    size_bytes: int


@dataclass
class AttachmentExtractionResult:
    combined_text: str
    processed_files: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)


class AttachmentProcessor:
    """Extract text from PDF and image attachments using pypdf + OpenAI Vision."""

    VISION_PROMPT = (
        "This image is part of an insurance claim submission. "
        "Extract ALL visible text and describe any relevant claim details: "
        "names, policy numbers, dates, incident description, amounts, "
        "damage descriptions, medical details, signatures, and document types. "
        "Return plain text only — preserve numbers and dates exactly."
    )

    def __init__(self) -> None:
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required.")
        self._client = OpenAI(api_key=config.OPENAI_API_KEY)
        self._max_bytes = config.MAX_ATTACHMENT_SIZE_MB * 1024 * 1024

    def extract(self, attachments: list[EmailAttachment]) -> AttachmentExtractionResult:
        if not attachments:
            return AttachmentExtractionResult(combined_text="")

        sections: list[str] = []
        processed: list[str] = []
        skipped: list[str] = []

        for attachment in attachments:
            if attachment.size_bytes > self._max_bytes:
                logger.warning(
                    "Skipping %s — exceeds %d MB limit",
                    attachment.filename,
                    config.MAX_ATTACHMENT_SIZE_MB,
                )
                skipped.append(f"{attachment.filename} (too large)")
                continue

            mime = attachment.mime_type.lower().split(";")[0].strip()
            try:
                if mime in PDF_MIME_TYPES:
                    text = self._extract_pdf(attachment)
                elif mime in IMAGE_MIME_TYPES:
                    text = self._extract_image(attachment)
                else:
                    logger.info("Unsupported attachment type: %s (%s)", attachment.filename, mime)
                    skipped.append(f"{attachment.filename} (unsupported type: {mime})")
                    continue

                if text.strip():
                    sections.append(f"[Attachment: {attachment.filename}]\n{text.strip()}")
                    processed.append(attachment.filename)
                else:
                    skipped.append(f"{attachment.filename} (no text extracted)")

            except Exception:
                logger.exception("Failed to extract text from %s", attachment.filename)
                skipped.append(f"{attachment.filename} (extraction error)")

        return AttachmentExtractionResult(
            combined_text="\n\n".join(sections),
            processed_files=processed,
            skipped_files=skipped,
        )

    def _extract_pdf(self, attachment: EmailAttachment) -> str:
        reader = PdfReader(io.BytesIO(attachment.data))
        text_parts: list[str] = []

        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(f"--- Page {i + 1} ---\n{page_text.strip()}")

        combined = "\n\n".join(text_parts)
        if len(combined.strip()) >= config.PDF_MIN_TEXT_CHARS:
            logger.info("Extracted text from PDF %s (%d pages)", attachment.filename, len(reader.pages))
            return combined

        logger.info("PDF %s has little text — using vision OCR", attachment.filename)
        return self._ocr_pdf_pages(attachment)

    def _ocr_pdf_pages(self, attachment: EmailAttachment) -> str:
        try:
            import fitz  # pymupdf
        except ImportError as exc:
            raise RuntimeError(
                "Scanned PDF detected but pymupdf is not installed. Run: pip install pymupdf"
            ) from exc

        doc = fitz.open(stream=attachment.data, filetype="pdf")
        max_pages = min(len(doc), config.MAX_PDF_PAGES_FOR_OCR)
        ocr_parts: list[str] = []

        for i in range(max_pages):
            page = doc[i]
            pix = page.get_pixmap(dpi=150)
            png_bytes = pix.tobytes("png")
            page_text = self._vision_ocr(png_bytes, "image/png", f"{attachment.filename} page {i + 1}")
            if page_text.strip():
                ocr_parts.append(f"--- Page {i + 1} (OCR) ---\n{page_text.strip()}")

        if len(doc) > max_pages:
            ocr_parts.append(f"(Only first {max_pages} of {len(doc)} pages were processed)")

        return "\n\n".join(ocr_parts)

    def _extract_image(self, attachment: EmailAttachment) -> str:
        mime = attachment.mime_type.lower().split(";")[0].strip()
        logger.info("Running vision OCR on image %s", attachment.filename)
        return self._vision_ocr(attachment.data, mime, attachment.filename)

    def _vision_ocr(self, image_bytes: bytes, mime_type: str, label: str) -> str:
        b64 = base64.standard_b64encode(image_bytes).decode("ascii")
        data_url = f"data:{mime_type};base64,{b64}"

        response = self._client.chat.completions.create(
            model=config.OPENAI_VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": self.VISION_PROMPT},
                        {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                    ],
                }
            ],
            max_tokens=2000,
        )

        content = response.choices[0].message.content or ""
        logger.debug("Vision OCR for %s: %d chars extracted", label, len(content))
        return content.strip()
