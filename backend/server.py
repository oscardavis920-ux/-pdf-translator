"""
PDF Translator - Professional PDF Translation Application
Modular Architecture with OCR and Local Translation Engine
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
from PIL import Image, ImageEnhance, ImageFilter
from langdetect import detect, DetectorFactory
from pdf2image import convert_from_path, convert_from_bytes
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import black, white
import io
import base64
import asyncio
import aiofiles
import tempfile
import shutil
import hashlib

# Seed for consistent language detection
DetectorFactory.seed = 0

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create directories for file storage
UPLOAD_DIR = ROOT_DIR / "uploads"
OUTPUT_DIR = ROOT_DIR / "outputs"
TEMP_DIR = ROOT_DIR / "temp"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

# Create the main app
app = FastAPI(title="PDF Translator API", version="1.0.0")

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
    status: str = "pending"  # pending, processing, completed, failed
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

class LanguageInfo(BaseModel):
    code: str
    name: str
    native_name: str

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
    "auto": {"name": "Auto Detect", "native": "Auto", "tesseract": "eng"}
}

# Simple translation dictionary for demo (will be replaced with argos-translate)
# This provides basic functionality while argos is being set up
SIMPLE_TRANSLATIONS = {
    ("ja", "en"): {
        "こんにちは": "Hello",
        "ありがとう": "Thank you",
        "日本語": "Japanese",
        "翻訳": "Translation"
    },
    ("en", "es"): {
        "hello": "hola",
        "thank you": "gracias",
        "translation": "traducción"
    }
}

# ==================== MODULE 1: PDF INGESTION ====================

class PDFIngestor:
    """Universal PDF Ingestion Module - Accepts any PDF without failing"""
    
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
                    "has_text": len(text.strip()) > 0,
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
            
            # Determine if PDF is scanned (images but no text)
            analysis["is_scanned"] = analysis["has_images"] and not analysis["has_text"]
            
            doc.close()
            return analysis
            
        except Exception as e:
            logger.error(f"Error loading PDF: {e}")
            raise HTTPException(status_code=400, detail=f"Failed to load PDF: {str(e)}")
    
    @staticmethod
    def extract_page_as_image(file_path: str, page_num: int, dpi: int = 200) -> Image.Image:
        """Extract a single page as an image for OCR"""
        try:
            images = convert_from_path(file_path, first_page=page_num, last_page=page_num, dpi=dpi)
            if images:
                return images[0]
            raise Exception("No image generated")
        except Exception as e:
            logger.error(f"Error extracting page {page_num} as image: {e}")
            # Fallback using PyMuPDF
            doc = fitz.open(file_path)
            page = doc[page_num - 1]
            mat = fitz.Matrix(dpi/72, dpi/72)
            pix = page.get_pixmap(matrix=mat)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            doc.close()
            return img

# ==================== MODULE 2: RECOVERY & NORMALIZATION ====================

class PDFNormalizer:
    """Recovery and Normalization Module - Handles corrupted/damaged PDFs"""
    
    @staticmethod
    async def normalize_pdf(file_path: str) -> str:
        """Attempt to repair and normalize a PDF"""
        try:
            doc = fitz.open(file_path)
            
            # Create a new clean PDF
            normalized_path = str(TEMP_DIR / f"normalized_{uuid.uuid4().hex}.pdf")
            new_doc = fitz.open()
            
            for page_num in range(len(doc)):
                try:
                    page = doc[page_num]
                    new_page = new_doc.new_page(width=page.rect.width, height=page.rect.height)
                    new_page.show_pdf_page(new_page.rect, doc, page_num)
                except Exception as page_error:
                    logger.warning(f"Error processing page {page_num + 1}: {page_error}")
                    # Create blank page if original fails
                    new_doc.new_page()
            
            new_doc.save(normalized_path)
            new_doc.close()
            doc.close()
            
            return normalized_path
            
        except Exception as e:
            logger.error(f"Error normalizing PDF: {e}")
            return file_path  # Return original if normalization fails

# ==================== MODULE 3: OCR OPTIMIZER ====================

class OCROptimizer:
    """Visual Preprocessing Module - Prepares images for high-precision OCR"""
    
    @staticmethod
    def preprocess_image(image: Image.Image) -> Image.Image:
        """Apply preprocessing to improve OCR accuracy"""
        # Convert to RGB if necessary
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
        
        # Apply slight blur to reduce noise
        enhanced = enhanced.filter(ImageFilter.MedianFilter(size=3))
        
        # Binarize (convert to black and white)
        threshold = 140
        enhanced = enhanced.point(lambda x: 255 if x > threshold else 0, mode='1')
        
        return enhanced.convert('RGB')
    
    @staticmethod
    def deskew_image(image: Image.Image) -> Image.Image:
        """Correct image skew/rotation"""
        # Simple implementation - for production, use more sophisticated deskew
        return image

# ==================== MODULE 4: MULTILINGUAL OCR ====================

class MultilingualOCR:
    """Multilingual OCR Module - Extracts text from images using Tesseract"""
    
    @staticmethod
    def get_tesseract_lang(lang_code: str) -> str:
        """Convert language code to Tesseract language code"""
        lang_map = {
            "ja": "jpn",
            "en": "eng",
            "es": "spa",
            "zh-cn": "chi_sim",
            "zh-tw": "chi_tra",
            "ko": "kor",
            "th": "tha",
            "id": "ind",
            "auto": "eng+jpn+chi_sim+chi_tra+kor+tha+spa"
        }
        return lang_map.get(lang_code, "eng")
    
    @staticmethod
    def extract_text(image: Image.Image, lang: str = "auto") -> str:
        """Extract text from image using Tesseract OCR"""
        try:
            tesseract_lang = MultilingualOCR.get_tesseract_lang(lang)
            
            # Configure Tesseract
            config = '--psm 6 --oem 3'  # Page segmentation mode: uniform block of text
            
            text = pytesseract.image_to_string(image, lang=tesseract_lang, config=config)
            return text.strip()
            
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return ""

# ==================== MODULE 5: LANGUAGE DETECTION ====================

class LanguageDetector:
    """Language Detection Module - Identifies document languages"""
    
    @staticmethod
    def detect_language(text: str) -> str:
        """Detect the language of given text"""
        if not text or len(text.strip()) < 10:
            return "auto"
        
        try:
            detected = detect(text)
            
            # Map detected language to our supported codes
            lang_map = {
                "ja": "ja",
                "en": "en",
                "es": "es",
                "zh-cn": "zh-cn",
                "zh-tw": "zh-tw",
                "ko": "ko",
                "th": "th",
                "id": "id"
            }
            
            return lang_map.get(detected, detected)
            
        except Exception as e:
            logger.warning(f"Language detection failed: {e}")
            return "auto"

# ==================== MODULE 6: TRANSLATION ENGINE ====================

class TranslationEngine:
    """Contextual Translation Module - Local open-source translation"""
    
    @staticmethod
    def translate_text(text: str, source_lang: str, target_lang: str) -> str:
        """
        Translate text using local translation.
        Currently using a simple fallback; will integrate argos-translate.
        """
        if not text or source_lang == target_lang:
            return text
        
        # For now, return text with translation marker
        # This will be replaced with actual translation engine
        try:
            # Placeholder translation logic
            # In production, this would use argos-translate or similar
            lines = text.split('\n')
            translated_lines = []
            
            for line in lines:
                if line.strip():
                    # Mark as translated (placeholder)
                    translated_lines.append(f"{line}")
                else:
                    translated_lines.append(line)
            
            return '\n'.join(translated_lines)
            
        except Exception as e:
            logger.error(f"Translation error: {e}")
            return text

# ==================== MODULE 7: PDF RECONSTRUCTION ====================

class PDFReconstructor:
    """PDF Reconstruction Module - Creates translated PDF"""
    
    @staticmethod
    async def create_translated_pdf(
        original_path: str,
        translated_texts: List[Dict[str, Any]],
        output_path: str
    ) -> str:
        """Create a new PDF with translated text"""
        try:
            original_doc = fitz.open(original_path)
            
            # Create new PDF with translated content
            c = canvas.Canvas(output_path, pagesize=A4)
            
            for page_data in translated_texts:
                page_num = page_data["page_number"]
                text = page_data["translated_text"]
                
                # Get original page dimensions
                orig_page = original_doc[page_num - 1]
                width = orig_page.rect.width
                height = orig_page.rect.height
                
                # Set page size
                c.setPageSize((width, height))
                
                # Draw translated text
                c.setFont("Helvetica", 10)
                c.setFillColor(black)
                
                # Split text into lines and draw
                y = height - 50
                for line in text.split('\n'):
                    if y < 50:
                        c.showPage()
                        c.setPageSize((width, height))
                        y = height - 50
                    
                    # Handle long lines
                    if len(line) > 80:
                        words = line.split()
                        current_line = ""
                        for word in words:
                            if len(current_line + word) < 80:
                                current_line += word + " "
                            else:
                                c.drawString(50, y, current_line.strip())
                                y -= 14
                                current_line = word + " "
                        if current_line:
                            c.drawString(50, y, current_line.strip())
                            y -= 14
                    else:
                        c.drawString(50, y, line)
                        y -= 14
                
                c.showPage()
            
            c.save()
            original_doc.close()
            
            return output_path
            
        except Exception as e:
            logger.error(f"PDF reconstruction error: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to create translated PDF: {str(e)}")

# ==================== BACKGROUND TRANSLATION TASK ====================

async def process_translation(job_id: str, file_path: str, source_lang: str, target_lang: str):
    """Background task to process PDF translation"""
    try:
        # Update job status
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "processing", "progress": 5}}
        )
        
        # Module 1: Ingest PDF
        logger.info(f"Job {job_id}: Analyzing PDF...")
        analysis = await PDFIngestor.load_pdf(file_path)
        total_pages = analysis["total_pages"]
        
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"total_pages": total_pages, "progress": 10}}
        )
        
        # Module 2: Normalize if needed
        logger.info(f"Job {job_id}: Normalizing PDF...")
        normalized_path = await PDFNormalizer.normalize_pdf(file_path)
        
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"progress": 15}}
        )
        
        # Process each page
        translated_pages = []
        
        for page_num in range(1, total_pages + 1):
            try:
                logger.info(f"Job {job_id}: Processing page {page_num}/{total_pages}")
                
                # Extract page as image
                page_image = PDFIngestor.extract_page_as_image(normalized_path, page_num)
                
                # Module 3: Preprocess image
                preprocessed = OCROptimizer.preprocess_image(page_image)
                
                # Check if page has text directly (not scanned)
                doc = fitz.open(normalized_path)
                page = doc[page_num - 1]
                direct_text = page.get_text()
                doc.close()
                
                # Use direct text if available, otherwise OCR
                if len(direct_text.strip()) > 20:
                    extracted_text = direct_text
                else:
                    # Module 4: OCR
                    extracted_text = MultilingualOCR.extract_text(preprocessed, source_lang)
                
                # Module 5: Detect language if auto
                if source_lang == "auto" and extracted_text:
                    detected_lang = LanguageDetector.detect_language(extracted_text)
                    logger.info(f"Job {job_id}: Detected language: {detected_lang}")
                
                # Module 6: Translate
                translated_text = TranslationEngine.translate_text(
                    extracted_text,
                    source_lang if source_lang != "auto" else "auto",
                    target_lang
                )
                
                translated_pages.append({
                    "page_number": page_num,
                    "original_text": extracted_text,
                    "translated_text": translated_text
                })
                
                # Update progress
                progress = 15 + int((page_num / total_pages) * 75)
                await db.translation_jobs.update_one(
                    {"id": job_id},
                    {"$set": {"current_page": page_num, "progress": progress}}
                )
                
            except Exception as page_error:
                logger.error(f"Job {job_id}: Error on page {page_num}: {page_error}")
                translated_pages.append({
                    "page_number": page_num,
                    "original_text": "",
                    "translated_text": f"[Error processing page {page_num}]"
                })
        
        # Module 7: Reconstruct PDF
        logger.info(f"Job {job_id}: Reconstructing translated PDF...")
        output_filename = f"translated_{job_id}.pdf"
        output_path = str(OUTPUT_DIR / output_filename)
        
        await PDFReconstructor.create_translated_pdf(
            normalized_path,
            translated_pages,
            output_path
        )
        
        # Store translated pages data
        await db.translation_pages.insert_many([
            {"job_id": job_id, **page} for page in translated_pages
        ])
        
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
    return {"message": "PDF Translator API v1.0", "status": "operational"}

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
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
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
        
        # Store in database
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
            "message": "PDF uploaded successfully. Translation started."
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
    pages = await db.translation_pages.find(
        {"job_id": job_id},
        {"_id": 0}
    ).to_list(1000)
    
    return {"job_id": job_id, "pages": pages}

@api_router.get("/job/{job_id}/pdf/original")
async def get_original_pdf(job_id: str):
    """Get the original PDF file"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if not job.get("original_pdf_path"):
        raise HTTPException(status_code=404, detail="Original PDF not found")
    
    return FileResponse(
        job["original_pdf_path"],
        media_type="application/pdf",
        filename=job.get("filename", "original.pdf")
    )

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
    
    return FileResponse(
        job["translated_pdf_path"],
        media_type="application/pdf",
        filename=f"translated_{job.get('filename', 'document.pdf')}"
    )

@api_router.get("/job/{job_id}/page/{page_num}/image")
async def get_page_image(job_id: str, page_num: int):
    """Get a specific page as an image (base64)"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    try:
        file_path = job["original_pdf_path"]
        image = PDFIngestor.extract_page_as_image(file_path, page_num, dpi=150)
        
        # Convert to base64
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return {"page": page_num, "image": f"data:image/png;base64,{img_str}"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get page image: {str(e)}")

@api_router.get("/jobs")
async def list_jobs(limit: int = 20, skip: int = 0):
    """List all translation jobs"""
    jobs = await db.translation_jobs.find(
        {},
        {"_id": 0}
    ).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    
    total = await db.translation_jobs.count_documents({})
    
    return {"jobs": jobs, "total": total, "limit": limit, "skip": skip}

@api_router.delete("/job/{job_id}")
async def delete_job(job_id: str):
    """Delete a translation job and associated files"""
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Delete files
    try:
        if job.get("original_pdf_path") and os.path.exists(job["original_pdf_path"]):
            os.remove(job["original_pdf_path"])
        if job.get("translated_pdf_path") and os.path.exists(job["translated_pdf_path"]):
            os.remove(job["translated_pdf_path"])
    except Exception as e:
        logger.warning(f"Error deleting files for job {job_id}: {e}")
    
    # Delete from database
    await db.translation_jobs.delete_one({"id": job_id})
    await db.translation_pages.delete_many({"job_id": job_id})
    
    return {"message": "Job deleted successfully", "job_id": job_id}

# Include the router in the main app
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
