"""
PDF Translator - Professional PDF Translation Application
Uses Argos Translate (100% FREE, UNLIMITED, LOCAL)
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

# Argos Translate - 100% FREE local translation
import argostranslate.package
import argostranslate.translate

# Seed for consistent language detection
DetectorFactory.seed = 0

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'pdf_translator')]

# Create directories
UPLOAD_DIR = ROOT_DIR / "uploads"
OUTPUT_DIR = ROOT_DIR / "outputs"
TEMP_DIR = ROOT_DIR / "temp"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

# Create the main app
app = FastAPI(title="PDF Translator API", version="2.0.0")
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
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

# ==================== LANGUAGE SUPPORT ====================

SUPPORTED_LANGUAGES = {
    "en": {"name": "English", "native": "English", "tesseract": "eng", "argos": "en"},
    "es": {"name": "Spanish", "native": "Español", "tesseract": "spa", "argos": "es"},
    "ja": {"name": "Japanese", "native": "日本語", "tesseract": "jpn", "argos": "ja"},
    "zh": {"name": "Chinese", "native": "中文", "tesseract": "chi_sim", "argos": "zh"},
    "ko": {"name": "Korean", "native": "한국어", "tesseract": "kor", "argos": "ko"},
    "fr": {"name": "French", "native": "Français", "tesseract": "fra", "argos": "fr"},
    "de": {"name": "German", "native": "Deutsch", "tesseract": "deu", "argos": "de"},
    "pt": {"name": "Portuguese", "native": "Português", "tesseract": "por", "argos": "pt"},
    "ru": {"name": "Russian", "native": "Русский", "tesseract": "rus", "argos": "ru"},
    "ar": {"name": "Arabic", "native": "العربية", "tesseract": "ara", "argos": "ar"},
    "th": {"name": "Thai", "native": "ไทย", "tesseract": "tha", "argos": "th"},
    "id": {"name": "Indonesian", "native": "Bahasa Indonesia", "tesseract": "ind", "argos": "id"},
    "vi": {"name": "Vietnamese", "native": "Tiếng Việt", "tesseract": "vie", "argos": "vi"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "tesseract": "hin", "argos": "hi"},
    "auto": {"name": "Auto Detect", "native": "Auto", "tesseract": "eng+jpn+chi_sim+kor+spa", "argos": "en"}
}

# ==================== ARGOS TRANSLATE ENGINE (100% FREE) ====================

class ArgosTranslator:
    """Translation engine using Argos Translate - 100% FREE, LOCAL, UNLIMITED"""
    
    def __init__(self):
        self.installed_languages = {}
        self._load_installed_languages()
    
    def _load_installed_languages(self):
        """Load available translation pairs"""
        try:
            installed_languages = argostranslate.translate.get_installed_languages()
            for lang in installed_languages:
                self.installed_languages[lang.code] = lang
            logger.info(f"Argos Translate loaded: {list(self.installed_languages.keys())}")
        except Exception as e:
            logger.error(f"Error loading Argos languages: {e}")
    
    def _get_translation_pair(self, from_code: str, to_code: str):
        """Get translation model for language pair"""
        # Normalize codes
        from_code = self._normalize_code(from_code)
        to_code = self._normalize_code(to_code)
        
        if from_code not in self.installed_languages:
            logger.warning(f"Source language {from_code} not installed, using English")
            from_code = "en"
        
        if to_code not in self.installed_languages:
            logger.warning(f"Target language {to_code} not installed, using English")
            to_code = "en"
        
        from_lang = self.installed_languages.get(from_code)
        to_lang = self.installed_languages.get(to_code)
        
        if from_lang and to_lang:
            translation = from_lang.get_translation(to_lang)
            if translation:
                return translation
            
            # Try via English as pivot
            if from_code != "en" and to_code != "en":
                en_lang = self.installed_languages.get("en")
                if en_lang:
                    to_en = from_lang.get_translation(en_lang)
                    from_en = en_lang.get_translation(to_lang)
                    if to_en and from_en:
                        return ("pivot", to_en, from_en)
        
        return None
    
    def _normalize_code(self, code: str) -> str:
        """Normalize language code for Argos"""
        code_map = {
            "zh-cn": "zh", "zh-tw": "zh", "chinese": "zh",
            "ja": "ja", "japanese": "ja",
            "ko": "ko", "korean": "ko",
            "en": "en", "english": "en",
            "es": "es", "spanish": "es",
            "fr": "fr", "french": "fr",
            "de": "de", "german": "de",
            "pt": "pt", "portuguese": "pt",
            "ru": "ru", "russian": "ru",
            "ar": "ar", "arabic": "ar",
            "auto": "en"
        }
        return code_map.get(code.lower(), code.lower()[:2])
    
    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        """Translate text using Argos Translate"""
        if not text or not text.strip():
            return text
        
        source_lang = self._normalize_code(source_lang)
        target_lang = self._normalize_code(target_lang)
        
        if source_lang == target_lang:
            return text
        
        try:
            translation = self._get_translation_pair(source_lang, target_lang)
            
            if translation is None:
                logger.warning(f"No translation available for {source_lang}->{target_lang}")
                return text
            
            # Handle pivot translation (via English)
            if isinstance(translation, tuple) and translation[0] == "pivot":
                _, to_en, from_en = translation
                intermediate = to_en.translate(text)
                result = from_en.translate(intermediate)
                return result
            
            # Direct translation
            result = translation.translate(text)
            return result
            
        except Exception as e:
            logger.error(f"Translation error: {e}")
            return text
    
    async def translate_async(self, text: str, source_lang: str, target_lang: str) -> str:
        """Async wrapper for translation"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.translate, text, source_lang, target_lang)

# Global translator instance
translator = ArgosTranslator()

# ==================== PDF PROCESSING ====================

class PDFIngestor:
    """Universal PDF Ingestion"""
    
    @staticmethod
    async def load_pdf(file_path: str) -> Dict[str, Any]:
        """Load and analyze PDF"""
        try:
            doc = fitz.open(file_path)
            analysis = {
                "total_pages": len(doc),
                "has_text": False,
                "has_images": False,
                "is_scanned": False,
                "page_info": []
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
                    "width": page.rect.width,
                    "height": page.rect.height
                }
                
                if page_data["has_text"]:
                    analysis["has_text"] = True
                if page_data["has_images"]:
                    analysis["has_images"] = True
                    
                analysis["page_info"].append(page_data)
            
            total_text = sum(p["text_length"] for p in analysis["page_info"])
            analysis["is_scanned"] = analysis["has_images"] and total_text < 100
            
            doc.close()
            return analysis
            
        except Exception as e:
            logger.error(f"Error loading PDF: {e}")
            raise HTTPException(status_code=400, detail=f"Failed to load PDF: {str(e)}")
    
    @staticmethod
    def extract_page_as_image(file_path: str, page_num: int, dpi: int = 200) -> Image.Image:
        """Extract page as image"""
        try:
            images = convert_from_path(file_path, first_page=page_num, last_page=page_num, dpi=dpi)
            if images:
                return images[0]
        except:
            pass
        
        # Fallback
        doc = fitz.open(file_path)
        page = doc[page_num - 1]
        mat = fitz.Matrix(dpi/72, dpi/72)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()
        return img

class OCRProcessor:
    """OCR with Tesseract"""
    
    @staticmethod
    def preprocess_image(image: Image.Image) -> Image.Image:
        if image.mode != 'RGB':
            image = image.convert('RGB')
        gray = image.convert('L')
        enhancer = ImageEnhance.Contrast(gray)
        enhanced = enhancer.enhance(1.5)
        enhancer = ImageEnhance.Sharpness(enhanced)
        enhanced = enhancer.enhance(2.0)
        return enhanced.convert('RGB')
    
    @staticmethod
    def get_tesseract_lang(lang_code: str) -> str:
        lang_map = {
            "ja": "jpn", "en": "eng", "es": "spa", "zh": "chi_sim",
            "ko": "kor", "th": "tha", "id": "ind", "fr": "fra",
            "de": "deu", "pt": "por", "ru": "rus", "ar": "ara",
            "hi": "hin", "vi": "vie", "auto": "eng+jpn+chi_sim+kor+spa"
        }
        return lang_map.get(lang_code, "eng")
    
    @staticmethod
    def extract_text_with_positions(image: Image.Image, lang: str = "auto") -> List[Dict]:
        """Extract text with bounding boxes"""
        try:
            tesseract_lang = OCRProcessor.get_tesseract_lang(lang)
            data = pytesseract.image_to_data(image, lang=tesseract_lang, output_type=pytesseract.Output.DICT, config='--psm 6')
            
            blocks = []
            current_block = {"text": "", "bbox": None, "conf": 0}
            prev_block_num = -1
            
            for i in range(len(data['text'])):
                text = data['text'][i].strip()
                conf = int(data['conf'][i]) if data['conf'][i] != '-1' else 0
                block_num = data['block_num'][i]
                
                if text and conf > 30:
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

class LanguageDetector:
    @staticmethod
    def detect_language(text: str) -> str:
        if not text or len(text.strip()) < 10:
            return "en"
        try:
            detected = detect(text)
            return {"ja": "ja", "en": "en", "es": "es", "zh-cn": "zh", "zh-tw": "zh", "zh": "zh",
                    "ko": "ko", "th": "th", "id": "id", "fr": "fr", "de": "de", "pt": "pt",
                    "ru": "ru", "ar": "ar", "hi": "hi", "vi": "vi"}.get(detected, "en")
        except:
            return "en"

class PDFReconstructor:
    """Create translated PDF with overlay"""
    
    @staticmethod
    def get_font(size: int = 12):
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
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
        x1, y1, x2, y2 = bbox
        padding = 4
        draw.rectangle([x1-padding, y1-padding, x2+padding, y2+padding], fill=bg_color)
        
        box_width = x2 - x1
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
            
            if text_width <= box_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        
        if current_line:
            lines.append(current_line)
        
        y_offset = y1
        line_height = max(14, (y2 - y1) // max(len(lines), 1))
        
        for line in lines:
            draw.text((x1, y_offset), line, font=font, fill=text_color)
            y_offset += line_height
    
    @staticmethod
    async def create_translated_pdf_with_overlay(original_path: str, page_translations: List[Dict], output_path: str) -> str:
        try:
            doc = fitz.open(original_path)
            output_doc = fitz.open()
            
            for page_data in page_translations:
                page_num = page_data["page_number"]
                translated_blocks = page_data.get("translated_blocks", [])
                
                original_page = doc[page_num - 1]
                dpi = 150
                mat = fitz.Matrix(dpi/72, dpi/72)
                pix = original_page.get_pixmap(matrix=mat)
                
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                draw = ImageDraw.Draw(img, 'RGBA')
                
                base_font_size = max(10, int(pix.height / 80))
                font = PDFReconstructor.get_font(base_font_size)
                
                scale = dpi / 200
                
                for block in translated_blocks:
                    if block.get("translated_text") and block.get("bbox"):
                        bbox = block["bbox"]
                        scaled_bbox = [int(coord * scale) for coord in bbox]
                        PDFReconstructor.draw_text_box(draw, block["translated_text"], scaled_bbox, font)
                
                img_bytes = io.BytesIO()
                img.save(img_bytes, format='PNG', quality=95)
                img_bytes.seek(0)
                
                new_page = output_doc.new_page(width=original_page.rect.width, height=original_page.rect.height)
                new_page.insert_image(new_page.rect, stream=img_bytes.getvalue())
            
            output_doc.save(output_path)
            output_doc.close()
            doc.close()
            
            return output_path
        except Exception as e:
            logger.error(f"PDF reconstruction error: {e}")
            raise

# ==================== BACKGROUND TRANSLATION ====================

async def process_translation(job_id: str, file_path: str, source_lang: str, target_lang: str):
    """Process PDF translation with Argos Translate"""
    try:
        await db.translation_jobs.update_one({"id": job_id}, {"$set": {"status": "processing", "progress": 5}})
        
        analysis = await PDFIngestor.load_pdf(file_path)
        total_pages = analysis["total_pages"]
        
        await db.translation_jobs.update_one({"id": job_id}, {"$set": {"total_pages": total_pages, "progress": 10}})
        
        page_translations = []
        
        for page_num in range(1, total_pages + 1):
            try:
                logger.info(f"Job {job_id}: Processing page {page_num}/{total_pages}")
                
                page_image = PDFIngestor.extract_page_as_image(file_path, page_num, dpi=200)
                preprocessed = OCRProcessor.preprocess_image(page_image)
                
                # Get embedded text
                doc = fitz.open(file_path)
                page = doc[page_num - 1]
                embedded_text = page.get_text()
                doc.close()
                
                # Get text blocks with positions
                text_blocks = OCRProcessor.extract_text_with_positions(preprocessed, source_lang)
                full_text = embedded_text if len(embedded_text.strip()) > 50 else " ".join([b["text"] for b in text_blocks])
                
                # Detect language
                detected_lang = source_lang
                if source_lang == "auto" and full_text:
                    detected_lang = LanguageDetector.detect_language(full_text)
                    logger.info(f"Job {job_id}: Page {page_num} detected: {detected_lang}")
                
                # Translate blocks with Argos (FREE!)
                translated_blocks = []
                for block in text_blocks:
                    if block["text"].strip():
                        translated_text = await translator.translate_async(
                            block["text"].strip(), detected_lang, target_lang
                        )
                        translated_blocks.append({
                            "original_text": block["text"],
                            "translated_text": translated_text,
                            "bbox": block["bbox"],
                            "confidence": block["conf"]
                        })
                
                full_translated = await translator.translate_async(full_text, detected_lang, target_lang)
                
                page_translations.append({
                    "page_number": page_num,
                    "original_text": full_text,
                    "translated_text": full_translated,
                    "translated_blocks": translated_blocks,
                    "detected_language": detected_lang
                })
                
                progress = 10 + int((page_num / total_pages) * 80)
                await db.translation_jobs.update_one({"id": job_id}, {"$set": {"current_page": page_num, "progress": progress}})
                
            except Exception as page_error:
                logger.error(f"Job {job_id}: Error page {page_num}: {page_error}")
                page_translations.append({
                    "page_number": page_num,
                    "original_text": "",
                    "translated_text": f"[Error page {page_num}]",
                    "translated_blocks": [],
                    "detected_language": source_lang
                })
        
        # Create PDF
        output_path = str(OUTPUT_DIR / f"translated_{job_id}.pdf")
        await PDFReconstructor.create_translated_pdf_with_overlay(file_path, page_translations, output_path)
        
        # Save to DB
        for page_data in page_translations:
            await db.translation_pages.insert_one({
                "job_id": job_id,
                **{k: v for k, v in page_data.items() if k != "translated_blocks"}
            })
        
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "completed", "progress": 100, "translated_pdf_path": output_path,
                      "completed_at": datetime.now(timezone.utc).isoformat()}}
        )
        
        logger.info(f"Job {job_id}: Completed!")
        
    except Exception as e:
        logger.error(f"Job {job_id}: Failed: {e}")
        await db.translation_jobs.update_one({"id": job_id}, {"$set": {"status": "failed", "error_message": str(e)}})

# ==================== API ENDPOINTS ====================

@api_router.get("/")
async def root():
    return {
        "message": "PDF Translator API v2.0",
        "status": "operational",
        "engine": "Argos Translate (100% FREE, LOCAL, UNLIMITED)",
        "languages": list(translator.installed_languages.keys())
    }

@api_router.get("/languages")
async def get_languages():
    languages = [
        {"code": code, "name": info["name"], "native_name": info["native"]}
        for code, info in SUPPORTED_LANGUAGES.items()
    ]
    return {"languages": languages}

@api_router.post("/upload")
async def upload_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...),
                     source_lang: str = "auto", target_lang: str = "en"):
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files accepted")
    
    job_id = str(uuid.uuid4())
    file_path = str(UPLOAD_DIR / f"{job_id}_{file.filename}")
    
    try:
        content = await file.read()
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        analysis = await PDFIngestor.load_pdf(file_path)
        
        job = TranslationJob(id=job_id, filename=file.filename, source_lang=source_lang,
                            target_lang=target_lang, total_pages=analysis["total_pages"],
                            original_pdf_path=file_path)
        
        job_dict = job.model_dump()
        job_dict['created_at'] = job_dict['created_at'].isoformat()
        await db.translation_jobs.insert_one(job_dict)
        
        background_tasks.add_task(process_translation, job_id, file_path, source_lang, target_lang)
        
        return {"job_id": job_id, "filename": file.filename, "total_pages": analysis["total_pages"],
                "status": "pending", "message": "Translation started (FREE, LOCAL, UNLIMITED)"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/job/{job_id}")
async def get_job_status(job_id: str):
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@api_router.get("/job/{job_id}/pages")
async def get_translated_pages(job_id: str):
    pages = await db.translation_pages.find({"job_id": job_id}, {"_id": 0}).to_list(1000)
    return {"job_id": job_id, "pages": pages}

@api_router.get("/job/{job_id}/pdf/original")
async def get_original_pdf(job_id: str):
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job or not job.get("original_pdf_path"):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(job["original_pdf_path"], media_type="application/pdf", filename=job.get("filename"))

@api_router.get("/job/{job_id}/pdf/translated")
async def get_translated_pdf(job_id: str):
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Not found")
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Not completed")
    return FileResponse(job["translated_pdf_path"], media_type="application/pdf", filename=f"translated_{job.get('filename')}")

@api_router.get("/jobs")
async def list_jobs(limit: int = 20, skip: int = 0):
    jobs = await db.translation_jobs.find({}, {"_id": 0}).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    return {"jobs": jobs, "total": await db.translation_jobs.count_documents({})}

@api_router.delete("/job/{job_id}")
async def delete_job(job_id: str):
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        if job.get("original_pdf_path") and os.path.exists(job["original_pdf_path"]):
            os.remove(job["original_pdf_path"])
        if job.get("translated_pdf_path") and os.path.exists(job["translated_pdf_path"]):
            os.remove(job["translated_pdf_path"])
    except:
        pass
    await db.translation_jobs.delete_one({"id": job_id})
    await db.translation_pages.delete_many({"job_id": job_id})
    return {"message": "Deleted"}

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True,
                   allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
                   allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
