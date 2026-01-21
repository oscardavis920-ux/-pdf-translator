# PDF Translator - Professional PDF Translation Application

A professional PDF translation application with a futuristic gaming UI that can translate any PDF document - whether it's scanned, text-based, corrupted, or contains multiple languages.

![PDF Translator Screenshot](docs/screenshot.png)

## Features

- **Universal PDF Support**: Handles text PDFs, scanned documents, mixed content, and even corrupted files
- **Gemini AI Translation**: Powered by Google's Gemini 2.0 Flash for high-quality contextual translation
- **Visual Overlay**: Translated text is overlaid on original images to preserve document context
- **15+ Languages**: Japanese, English, Spanish, Chinese (Simplified/Traditional), Korean, Thai, Indonesian, French, German, Portuguese, Russian, Arabic, Hindi, Vietnamese
- **Auto Language Detection**: Automatically detects the source language
- **Futuristic Gaming UI**: Dark theme with neon accents, scanline effects, and smooth animations
- **Split View**: Side-by-side comparison of original and translated documents
- **Async Processing**: Non-blocking translation for large documents

## Tech Stack

### Backend
- **FastAPI** - High-performance Python web framework
- **MongoDB** - Document database for job tracking
- **Tesseract OCR** - Text extraction from images
- **PyMuPDF (fitz)** - PDF manipulation and rendering
- **Gemini AI** - Translation via Emergent Integrations

### Frontend
- **React 19** - UI framework
- **TailwindCSS** - Utility-first CSS
- **Shadcn/UI** - Component library
- **react-pdf** - PDF viewer
- **Lucide Icons** - Icon set

## Installation

### Prerequisites
- Python 3.11+
- Node.js 20+
- MongoDB
- Tesseract OCR with language packs

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Tesseract OCR (Ubuntu/Debian)
sudo apt-get install tesseract-ocr tesseract-ocr-jpn tesseract-ocr-chi-sim tesseract-ocr-chi-tra tesseract-ocr-kor tesseract-ocr-tha tesseract-ocr-spa tesseract-ocr-ind poppler-utils

# Configure environment
cp .env.example .env
# Edit .env with your settings

# Run server
uvicorn server:app --host 0.0.0.0 --port 8001 --reload
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
yarn install

# Configure environment
cp .env.example .env
# Edit .env with your backend URL

# Run development server
yarn start
```

## Environment Variables

### Backend (.env)
```env
MONGO_URL=mongodb://localhost:27017
DB_NAME=pdf_translator
CORS_ORIGINS=*
EMERGENT_LLM_KEY=your_emergent_key_here
```

### Frontend (.env)
```env
REACT_APP_BACKEND_URL=http://localhost:8001
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/` | Health check |
| GET | `/api/languages` | List supported languages |
| POST | `/api/upload` | Upload PDF for translation |
| GET | `/api/job/{id}` | Get job status |
| GET | `/api/job/{id}/pdf/original` | Download original PDF |
| GET | `/api/job/{id}/pdf/translated` | Download translated PDF |
| GET | `/api/jobs` | List all jobs |
| DELETE | `/api/job/{id}` | Delete a job |

## Usage

1. **Select Languages**: Choose source language (or Auto Detect) and target language
2. **Upload PDF**: Drag & drop or click to select a PDF file
3. **Wait for Translation**: Progress is shown in real-time
4. **Compare & Download**: View side-by-side comparison and download the translated PDF

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (React)                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │  Upload  │  │ Language │  │   PDF    │  │ Progress │    │
│  │   Zone   │  │ Selector │  │  Viewer  │  │   Panel  │    │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Backend (FastAPI)                       │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                    PDF Ingestor                        │ │
│  │  • Load any PDF type (native, scanned, corrupted)      │ │
│  │  • Extract pages as images                             │ │
│  └────────────────────────────────────────────────────────┘ │
│                              │                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                    OCR Processor                       │ │
│  │  • Tesseract OCR with position data                    │ │
│  │  • Image preprocessing for accuracy                    │ │
│  └────────────────────────────────────────────────────────┘ │
│                              │                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                 Gemini Translator                      │ │
│  │  • Context-aware translation                           │ │
│  │  • Preserves formatting and terminology                │ │
│  └────────────────────────────────────────────────────────┘ │
│                              │                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                  PDF Reconstructor                     │ │
│  │  • Overlay translated text on original images          │ │
│  │  • Generate downloadable PDF                           │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       MongoDB                                │
│  • translation_jobs: Job tracking                           │
│  • translation_pages: Page-by-page data                     │
└─────────────────────────────────────────────────────────────┘
```

## Supported Languages

| Code | Language | Native Name |
|------|----------|-------------|
| ja | Japanese | 日本語 |
| en | English | English |
| es | Spanish | Español |
| zh-cn | Chinese (Simplified) | 简体中文 |
| zh-tw | Chinese (Traditional) | 繁體中文 |
| ko | Korean | 한국어 |
| th | Thai | ไทย |
| id | Indonesian | Bahasa Indonesia |
| fr | French | Français |
| de | German | Deutsch |
| pt | Portuguese | Português |
| ru | Russian | Русский |
| ar | Arabic | العربية |
| hi | Hindi | हिन्दी |
| vi | Vietnamese | Tiếng Việt |

## License

MIT License - See LICENSE file for details.

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

## Acknowledgments

- [Emergent](https://emergent.sh) - Platform and Universal LLM Key
- [Google Gemini](https://ai.google.dev/) - AI Translation Engine
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) - OCR Engine
- [PyMuPDF](https://pymupdf.readthedocs.io/) - PDF Processing
