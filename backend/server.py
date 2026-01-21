"""
PDF Translator - Professional PDF Translation Application
Uses Gemini AI for translation with visual overlay on original images
"""
from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import fitz  # PyMuPDF
import pytesseract
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
from langdetect import detect, DetectorFactory
from pdf2image import convert_from_path
import io
import base64
import asyncio
import aiofiles
import tempfile
import re

# Emergent integrations for Gemini
from emergentintegrations.llm.chat import LlmChat, UserMessage

# Seed for consistent language detection
DetectorFactory.seed = 0

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'pdf_translator')]

# Create directories for file storage
UPLOAD_DIR = ROOT_DIR / "uploads"
OUTPUT_DIR = ROOT_DIR / "outputs"
TEMP_DIR = ROOT_DIR / "temp"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

# Emergent LLM Key
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')

# Create the main app
app = FastAPI(title="PDF Translator API", version="2.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== MODELS ====================

class TranslationJob(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    source_lang: str = "auto"
    target_lang: str = "en"
    status: str = "pending"
    progress: int = 0
    total_pages: int = 0
    current_page: int = 0
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    original_pdf_path: Optional[str] = None
    translated_pdf_path: Optional[str] = None

class TranslationRequest(BaseModel):
    source_lang: str = "auto"
    target_lang: str = "en"

# ==================== LANGUAGE SUPPORT ====================

SUPPORTED_LANGUAGES = {
    "ja": {"name": "Japanese", "native": "日本語", "tesseract": "jpn"},
    "en": {"name": "English", "native": "English", "tesseract": "eng"},
    "es": {"name": "Spanish", "native": "Español", "tesseract": "spa"},
    "zh-cn": {"name": "Chinese (Simplified)", "native": "简体中文", "tesseract": "chi_sim"},
    "zh-tw": {"name": "Chinese (Traditional)", "native": "繁體中文", "tesseract": "chi_tra"},
    "ko": {"name": "Korean", "native": "한국어", "tesseract": "kor"},
    "th": {"name": "Thai", "native": "ไทย", "tesseract": "tha"},
    "id": {"name": "Indonesian", "native": "Bahasa Indonesia", "tesseract": "ind"},
    "fr": {"name": "French", "native": "Français", "tesseract": "fra"},
    "de": {"name": "German", "native": "Deutsch", "tesseract": "deu"},
    "pt": {"name": "Portuguese", "native": "Português", "tesseract": "por"},
    "ru": {"name": "Russian", "native": "Русский", "tesseract": "rus"},
    "ar": {"name": "Arabic", "native": "العربية", "tesseract": "ara"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "tesseract": "hin"},
    "vi": {"name": "Vietnamese", "native": "Tiếng Việt", "tesseract": "vie"},
    "auto": {"name": "Auto Detect", "native": "Auto", "tesseract": "eng+jpn+chi_sim+chi_tra+kor+tha+spa"}
}

LANGUAGE_NAMES = {
    "ja": "Japanese", "en": "English", "es": "Spanish",
    "zh-cn": "Simplified Chinese", "zh-tw": "Traditional Chinese",
    "ko": "Korean", "th": "Thai", "id": "Indonesian",
    "fr": "French", "de": "German", "pt": "Portuguese",
    "ru": "Russian", "ar": "Arabic", "hi": "Hindi", "vi": "Vietnamese"
}

# ==================== GEMINI TRANSLATION ENGINE ====================

class GeminiTranslator:
    """Translation engine using Gemini AI via Emergent integrations"""
    
    def __init__(self):
        self.api_key = EMERGENT_LLM_KEY
        
    async def translate_text(self, text: str, source_lang: str, target_lang: str) -> str:
        """Translate text using Gemini AI"""
        if not text or not text.strip():
            return text
            
        if source_lang == target_lang:
            return text
            
        try:
            # Get full language names
            source_name = LANGUAGE_NAMES.get(source_lang, source_lang)
            target_name = LANGUAGE_NAMES.get(target_lang, target_lang)
            
            if source_lang == "auto":
                source_name = "the detected language"
            
            # Create chat instance with Gemini
            chat = LlmChat(
                api_key=self.api_key,
                session_id=f"translate_{uuid.uuid4().hex[:8]}",
                system_message=f"""You are a professional translator. Translate the given text from {source_name} to {target_name}.

CRITICAL RULES:
1. Translate ONLY the text content - do not add explanations, notes, or commentary
2. Preserve the exact formatting: line breaks, paragraphs, bullet points, numbering
3. Maintain technical terms and proper nouns appropriately
4. If text contains multiple languages, translate all parts to {target_name}
5. Keep any special characters, symbols, or formatting markers
6. Return ONLY the translated text, nothing else"""
            ).with_model("gemini", "gemini-2.0-flash")
            
            # Send translation request
            user_message = UserMessage(text=f"Translate this text:\n\n{text}")
            response = await chat.send_message(user_message)
            
            return response.strip() if response else text
            
        except Exception as e:
            logger.error(f"Gemini translation error: {e}")
            # Return original text if translation fails
            return text

# Global translator instance
translator = GeminiTranslator()

# ==================== PDF PROCESSING MODULES ====================

class PDFIngestor:
    """Universal PDF Ingestion - handles any PDF type"""
    
    @staticmethod
    async def load_pdf(file_path: str) -> Dict[str, Any]:
        """Load and analyze PDF document"""
        try:
            doc = fitz.open(file_path)
            analysis = {
                "total_pages": len(doc),
                "has_text": False,
                "has_images": False,
                "is_scanned": False,
                "page_info": [],
                "metadata": doc.metadata
            }
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text()
                images = page.get_images()
                
                page_data = {
                    "page_number": page_num + 1,
                    "has_text": len(text.strip()) > 20,
                    "has_images": len(images) > 0,
                    "text_length": len(text),
                    "image_count": len(images),
                    "width": page.rect.width,
                    "height": page.rect.height
                }
                
                if page_data["has_text"]:
                    analysis["has_text"] = True
                if page_data["has_images"]:
                    analysis["has_images"] = True
                    
                analysis["page_info"].append(page_data)
            
            # Scanned = has images but minimal text
            total_text = sum(p["text_length"] for p in analysis["page_info"])
            analysis["is_scanned"] = analysis["has_images"] and total_text < 100
            
            doc.close()
            return analysis
            
        except Exception as e:
            logger.error(f"Error loading PDF: {e}")
            raise HTTPException(status_code=400, detail=f"Failed to load PDF: {str(e)}")
    
    @staticmethod
    def extract_page_as_image(file_path: str, page_num: int, dpi: int = 200) -> Image.Image:
        """Extract a single page as an image"""
        try:
            images = convert_from_path(file_path, first_page=page_num, last_page=page_num, dpi=dpi)
            if images:
                return images[0]
        except Exception as e:
            logger.warning(f"pdf2image failed: {e}, using PyMuPDF fallback")
        
        # Fallback using PyMuPDF
        doc = fitz.open(file_path)
        page = doc[page_num - 1]
        mat = fitz.Matrix(dpi/72, dpi/72)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()
        return img

class OCRProcessor:
    """OCR processing with preprocessing for better accuracy"""
    
    @staticmethod
    def preprocess_image(image: Image.Image) -> Image.Image:
        """Preprocess image for better OCR results"""
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Convert to grayscale
        gray = image.convert('L')
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(gray)
        enhanced = enhancer.enhance(1.5)
        
        # Enhance sharpness
        enhancer = ImageEnhance.Sharpness(enhanced)
        enhanced = enhancer.enhance(2.0)
        
        return enhanced.convert('RGB')
    
    @staticmethod
    def get_tesseract_lang(lang_code: str) -> str:
        """Get Tesseract language code"""
        lang_map = {
            "ja": "jpn", "en": "eng", "es": "spa",
            "zh-cn": "chi_sim", "zh-tw": "chi_tra",
            "ko": "kor", "th": "tha", "id": "ind",
            "fr": "fra", "de": "deu", "pt": "por",
            "ru": "rus", "ar": "ara", "hi": "hin", "vi": "vie",
            "auto": "eng+jpn+chi_sim+chi_tra+kor+tha+spa"
        }
        return lang_map.get(lang_code, "eng")
    
    @staticmethod
    def extract_text_with_positions(image: Image.Image, lang: str = "auto") -> List[Dict]:
        """Extract text with bounding boxes for overlay"""
        try:
            tesseract_lang = OCRProcessor.get_tesseract_lang(lang)
            
            # Get detailed OCR data with positions
            data = pytesseract.image_to_data(
                image, 
                lang=tesseract_lang, 
                output_type=pytesseract.Output.DICT,
                config='--psm 6'
            )
            
            # Group words into lines/blocks
            blocks = []
            current_block = {"text": "", "bbox": None, "conf": 0}
            prev_block_num = -1
            
            for i in range(len(data['text'])):
                text = data['text'][i].strip()
                conf = int(data['conf'][i]) if data['conf'][i] != '-1' else 0
                block_num = data['block_num'][i]
                
                if text and conf > 30:  # Filter low confidence
                    x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                    
                    if block_num != prev_block_num and current_block["text"]:
                        blocks.append(current_block)
                        current_block = {"text": "", "bbox": None, "conf": 0}
                    
                    if current_block["bbox"] is None:
                        current_block["bbox"] = [x, y, x + w, y + h]
                    else:
                        current_block["bbox"][0] = min(current_block["bbox"][0], x)
                        current_block["bbox"][1] = min(current_block["bbox"][1], y)
                        current_block["bbox"][2] = max(current_block["bbox"][2], x + w)
                        current_block["bbox"][3] = max(current_block["bbox"][3], y + h)
                    
                    current_block["text"] += text + " "
                    current_block["conf"] = max(current_block["conf"], conf)
                    prev_block_num = block_num
            
            if current_block["text"]:
                blocks.append(current_block)
            
            return blocks
            
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return []
    
    @staticmethod
    def extract_text(image: Image.Image, lang: str = "auto") -> str:
        """Extract plain text from image"""
        try:
            tesseract_lang = OCRProcessor.get_tesseract_lang(lang)
            text = pytesseract.image_to_string(image, lang=tesseract_lang, config='--psm 6')
            return text.strip()
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return ""

class LanguageDetector:
    """Detect language from text"""
    
    @staticmethod
    def detect_language(text: str) -> str:
        if not text or len(text.strip()) < 10:
            return "auto"
        
        try:
            detected = detect(text)
            lang_map = {
                "ja": "ja", "en": "en", "es": "es",
                "zh-cn": "zh-cn", "zh-tw": "zh-tw", "zh": "zh-cn",
                "ko": "ko", "th": "th", "id": "id",
                "fr": "fr", "de": "de", "pt": "pt",
                "ru": "ru", "ar": "ar", "hi": "hi", "vi": "vi"
            }
            return lang_map.get(detected, detected)
        except:
            return "auto"

class PDFReconstructor:
    """Create translated PDF with text overlaid on original images"""
    
    @staticmethod
    def get_font(size: int = 12):
        """Get a font that supports multiple languages"""
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
        
        for font_path in font_paths:
            if os.path.exists(font_path):
                try:
                    return ImageFont.truetype(font_path, size)
                except:
                    continue
        
        return ImageFont.load_default()
    
    @staticmethod
    def draw_text_box(draw: ImageDraw, text: str, bbox: List[int], font, 
                      bg_color=(255, 255, 255, 230), text_color=(0, 0, 0)):
        """Draw translated text in a box over the original position"""
        x1, y1, x2, y2 = bbox
        box_width = x2 - x1
        box_height = y2 - y1
        
        # Add padding
        padding = 4
        x1 -= padding
        y1 -= padding
        x2 += padding
        y2 += padding
        
        # Draw semi-transparent background
        draw.rectangle([x1, y1, x2, y2], fill=bg_color)
        
        # Draw text with word wrapping
        words = text.split()
        lines = []
        current_line = ""
        
        for word in words:
            test_line = current_line + " " + word if current_line else word
            try:
                bbox_test = draw.textbbox((0, 0), test_line, font=font)
                text_width = bbox_test[2] - bbox_test[0]
            except:
                text_width = len(test_line) * 8
            
            if text_width <= box_width - 2 * padding:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        
        if current_line:
            lines.append(current_line)
        
        # Draw each line
        y_offset = y1 + padding
        line_height = (box_height - 2 * padding) / max(len(lines), 1)
        
        for line in lines:
            draw.text((x1 + padding, y_offset), line, font=font, fill=text_color)
            y_offset += line_height
    
    @staticmethod
    async def create_translated_pdf_with_overlay(
        original_path: str,
        page_translations: List[Dict],
        output_path: str
    ) -> str:
        """Create PDF with translated text overlaid on original images"""
        try:
            doc = fitz.open(original_path)
            output_doc = fitz.open()
            
            for page_data in page_translations:
                page_num = page_data["page_number"]
                translated_blocks = page_data.get("translated_blocks", [])
                
                # Get original page as image
                original_page = doc[page_num - 1]
                dpi = 150
                mat = fitz.Matrix(dpi/72, dpi/72)
                pix = original_page.get_pixmap(matrix=mat)
                
                # Convert to PIL Image
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                draw = ImageDraw.Draw(img, 'RGBA')
                
                # Get appropriate font size based on image
                base_font_size = max(10, int(pix.height / 80))
                font = PDFReconstructor.get_font(base_font_size)
                
                # Scale factor for coordinates (OCR was done at 200 DPI, we're at 150)
                scale = dpi / 200
                
                # Draw translated text blocks
                for block in translated_blocks:
                    if block.get("translated_text") and block.get("bbox"):
                        bbox = block["bbox"]
                        # Scale bbox coordinates
                        scaled_bbox = [int(coord * scale) for coord in bbox]
                        
                        PDFReconstructor.draw_text_box(
                            draw,
                            block["translated_text"],
                            scaled_bbox,
                            font,
                            bg_color=(255, 255, 255, 220),
                            text_color=(0, 0, 0)
                        )
                
                # Convert back to PDF page
                img_bytes = io.BytesIO()
                img.save(img_bytes, format='PNG', quality=95)
                img_bytes.seek(0)
                
                # Create new page with the overlaid image
                new_page = output_doc.new_page(
                    width=original_page.rect.width,
                    height=original_page.rect.height
                )
                
                # Insert the image
                rect = new_page.rect
                new_page.insert_image(rect, stream=img_bytes.getvalue())
            
            # Save the output PDF
            output_doc.save(output_path)
            output_doc.close()
            doc.close()
            
            return output_path
            
        except Exception as e:
            logger.error(f"PDF reconstruction error: {e}")
            raise

# ==================== BACKGROUND TRANSLATION TASK ====================

async def process_translation(job_id: str, file_path: str, source_lang: str, target_lang: str):
    """Background task to process PDF translation with overlay"""
    try:
        # Update job status
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "processing", "progress": 5}}
        )
        
        # Analyze PDF
        logger.info(f"Job {job_id}: Analyzing PDF...")
        analysis = await PDFIngestor.load_pdf(file_path)
        total_pages = analysis["total_pages"]
        
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"total_pages": total_pages, "progress": 10}}
        )
        
        page_translations = []
        
        for page_num in range(1, total_pages + 1):
            try:
                logger.info(f"Job {job_id}: Processing page {page_num}/{total_pages}")
                
                # Extract page as image
                page_image = PDFIngestor.extract_page_as_image(file_path, page_num, dpi=200)
                
                # Preprocess for OCR
                preprocessed = OCRProcessor.preprocess_image(page_image)
                
                # Check for embedded text first
                doc = fitz.open(file_path)
                page = doc[page_num - 1]
                embedded_text = page.get_text()
                doc.close()
                
                # Get text blocks with positions
                if len(embedded_text.strip()) > 50:
                    # Use embedded text - extract with positions for overlay
                    text_blocks = OCRProcessor.extract_text_with_positions(preprocessed, source_lang)
                    full_text = embedded_text
                else:
                    # Use OCR
                    text_blocks = OCRProcessor.extract_text_with_positions(preprocessed, source_lang)
                    full_text = " ".join([b["text"] for b in text_blocks])
                
                # Detect language if auto
                detected_lang = source_lang
                if source_lang == "auto" and full_text:
                    detected_lang = LanguageDetector.detect_language(full_text)
                    logger.info(f"Job {job_id}: Page {page_num} detected language: {detected_lang}")
                
                # Translate each text block
                translated_blocks = []
                for block in text_blocks:
                    if block["text"].strip():
                        translated_text = await translator.translate_text(
                            block["text"].strip(),
                            detected_lang,
                            target_lang
                        )
                        translated_blocks.append({
                            "original_text": block["text"],
                            "translated_text": translated_text,
                            "bbox": block["bbox"],
                            "confidence": block["conf"]
                        })
                
                # Also translate full page text for reference
                full_translated = await translator.translate_text(full_text, detected_lang, target_lang)
                
                page_translations.append({
                    "page_number": page_num,
                    "original_text": full_text,
                    "translated_text": full_translated,
                    "translated_blocks": translated_blocks,
                    "detected_language": detected_lang
                })
                
                # Update progress
                progress = 10 + int((page_num / total_pages) * 80)
                await db.translation_jobs.update_one(
                    {"id": job_id},
                    {"$set": {"current_page": page_num, "progress": progress}}
                )
                
            except Exception as page_error:
                logger.error(f"Job {job_id}: Error on page {page_num}: {page_error}")
                page_translations.append({
                    "page_number": page_num,
                    "original_text": "",
                    "translated_text": f"[Error processing page {page_num}]",
                    "translated_blocks": [],
                    "detected_language": source_lang
                })
        
        # Create translated PDF with overlay
        logger.info(f"Job {job_id}: Creating translated PDF with overlay...")
        output_filename = f"translated_{job_id}.pdf"
        output_path = str(OUTPUT_DIR / output_filename)
        
        await PDFReconstructor.create_translated_pdf_with_overlay(
            file_path,
            page_translations,
            output_path
        )
        
        # Store page data
        for page_data in page_translations:
            await db.translation_pages.insert_one({
                "job_id": job_id,
                **{k: v for k, v in page_data.items() if k != "translated_blocks"}
            })
        
        # Update job as completed
        await db.translation_jobs.update_one(
            {"id": job_id},
            {
                "$set": {
                    "status": "completed",
                    "progress": 100,
                    "translated_pdf_path": output_path,
                    "completed_at": datetime.now(timezone.utc).isoformat()
                }
            }
        )
        
        logger.info(f"Job {job_id}: Translation completed successfully")
        
    except Exception as e:
        logger.error(f"Job {job_id}: Translation failed: {e}")
        await db.translation_jobs.update_one(
            {"id": job_id},
            {
                "$set": {
                    "status": "failed",
                    "error_message": str(e)
                }
            }
        )

# ==================== API ENDPOINTS ====================

@api_router.get("/")
async def root():
    return {"message": "PDF Translator API v2.0", "status": "operational", "engine": "Gemini AI"}

@api_router.get("/languages")
async def get_languages():
    """Get list of supported languages"""
    languages = [
        {"code": code, "name": info["name"], "native_name": info["native"]}
        for code, info in SUPPORTED_LANGUAGES.items()
    ]
    return {"languages": languages}

@api_router.post("/upload")
async def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    source_lang: str = "auto",
    target_lang: str = "en"
):
    """Upload a PDF file for translation"""
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    
    job_id = str(uuid.uuid4())
    file_path = str(UPLOAD_DIR / f"{job_id}_{file.filename}")
    
    try:
        content = await file.read()
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        # Analyze PDF
        analysis = await PDFIngestor.load_pdf(file_path)
        
        # Create job record
        job = TranslationJob(
            id=job_id,
            filename=file.filename,
            source_lang=source_lang,
            target_lang=target_lang,
            status="pending",
            total_pages=analysis["total_pages"],
            original_pdf_path=file_path
        )
        
        job_dict = job.model_dump()
        job_dict['created_at'] = job_dict['created_at'].isoformat()
        await db.translation_jobs.insert_one(job_dict)
        
        # Start background translation
        background_tasks.add_task(process_translation, job_id, file_path, source_lang, target_lang)
        
        return {
            "job_id": job_id,
            "filename": file.filename,
            "total_pages": analysis["total_pages"],
            "analysis": analysis,
            "status": "pending",
            "message": "PDF uploaded. Translation started with Gemini AI."
        }
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@api_router.get("/job/{job_id}")
async def get_job_status(job_id: str):
    """Get translation job status"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@api_router.get("/job/{job_id}/pages")
async def get_translated_pages(job_id: str):
    """Get translated pages for a job"""
    pages = await db.translation_pages.find({"job_id": job_id}, {"_id": 0}).to_list(1000)
    return {"job_id": job_id, "pages": pages}

@api_router.get("/job/{job_id}/pdf/original")
async def get_original_pdf(job_id: str):
    """Get the original PDF file"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not job.get("original_pdf_path"):
        raise HTTPException(status_code=404, detail="Original PDF not found")
    return FileResponse(job["original_pdf_path"], media_type="application/pdf", filename=job.get("filename", "original.pdf"))

@api_router.get("/job/{job_id}/pdf/translated")
async def get_translated_pdf(job_id: str):
    """Get the translated PDF file"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Translation not completed yet")
    if not job.get("translated_pdf_path"):
        raise HTTPException(status_code=404, detail="Translated PDF not found")
    return FileResponse(job["translated_pdf_path"], media_type="application/pdf", filename=f"translated_{job.get('filename', 'document.pdf')}")

@api_router.get("/jobs")
async def list_jobs(limit: int = 20, skip: int = 0):
    """List all translation jobs"""
    jobs = await db.translation_jobs.find({}, {"_id": 0}).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    total = await db.translation_jobs.count_documents({})
    return {"jobs": jobs, "total": total, "limit": limit, "skip": skip}

@api_router.delete("/job/{job_id}")
async def delete_job(job_id: str):
    """Delete a translation job"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    try:
        if job.get("original_pdf_path") and os.path.exists(job["original_pdf_path"]):
            os.remove(job["original_pdf_path"])
        if job.get("translated_pdf_path") and os.path.exists(job["translated_pdf_path"]):
            os.remove(job["translated_pdf_path"])
    except Exception as e:
        logger.warning(f"Error deleting files: {e}")
    
    await db.translation_jobs.delete_one({"id": job_id})
    await db.translation_pages.delete_many({"job_id": job_id})
    
    return {"message": "Job deleted", "job_id": job_id}

# Include router and middleware
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
