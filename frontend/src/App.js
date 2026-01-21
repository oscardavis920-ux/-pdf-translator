import { useState, useEffect, useCallback, useRef } from "react";
import "@/App.css";
import axios from "axios";
import { Toaster } from "@/components/ui/sonner";
import { toast } from "sonner";
import { 
  Upload, 
  FileText, 
  Languages, 
  Download, 
  Loader2, 
  ChevronLeft, 
  ChevronRight,
  ZoomIn,
  ZoomOut,
  RefreshCw,
  Trash2,
  Eye,
  CheckCircle,
  AlertCircle,
  Clock
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/esm/Page/AnnotationLayer.css";
import "react-pdf/dist/esm/Page/TextLayer.css";

// Configure PDF.js worker
pdfjs.GlobalWorkerOptions.workerSrc = `//unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Supported Languages
const LANGUAGES = [
  { code: "auto", name: "Auto Detect", native: "Auto" },
  { code: "ja", name: "Japanese", native: "日本語" },
  { code: "en", name: "English", native: "English" },
  { code: "es", name: "Spanish", native: "Español" },
  { code: "zh-cn", name: "Chinese (Simplified)", native: "简体中文" },
  { code: "zh-tw", name: "Chinese (Traditional)", native: "繁體中文" },
  { code: "ko", name: "Korean", native: "한국어" },
  { code: "th", name: "Thai", native: "ไทย" },
  { code: "id", name: "Indonesian", native: "Bahasa Indonesia" },
];

// Header Component
const Header = () => (
  <header className="h-16 bg-panel/80 backdrop-blur-xl border-b border-white/10 flex items-center px-6 relative corner-decoration">
    <div className="flex items-center gap-3">
      <div className="w-10 h-10 bg-neon-blue/10 border border-neon-blue flex items-center justify-center">
        <FileText className="w-5 h-5 text-neon-blue" />
      </div>
      <div>
        <h1 className="font-rajdhani font-bold text-xl tracking-wider uppercase text-white">
          PDF <span className="text-neon-blue">Translator</span>
        </h1>
        <p className="text-xs text-gray-500 font-mono">v1.0.0 // LOCAL ENGINE</p>
      </div>
    </div>
    
    <div className="ml-auto flex items-center gap-4">
      <div className="flex items-center gap-2 text-xs font-mono text-gray-400">
        <span className="status-dot completed"></span>
        <span>SYSTEM READY</span>
      </div>
    </div>
  </header>
);

// Upload Zone Component
const UploadZone = ({ onUpload, isUploading }) => {
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const files = e.dataTransfer.files;
    if (files.length > 0 && files[0].type === "application/pdf") {
      onUpload(files[0]);
    } else {
      toast.error("Please upload a PDF file");
    }
  };

  const handleFileSelect = (e) => {
    const files = e.target.files;
    if (files.length > 0) {
      onUpload(files[0]);
    }
  };

  return (
    <div
      data-testid="upload-zone"
      className={`drop-zone h-64 flex flex-col items-center justify-center cursor-pointer transition-all duration-300 ${
        isDragging ? "dragging" : ""
      }`}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      onClick={() => fileInputRef.current?.click()}
    >
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf"
        onChange={handleFileSelect}
        className="hidden"
        data-testid="file-input"
      />
      
      {isUploading ? (
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-12 h-12 text-neon-blue animate-spin" />
          <p className="text-neon-blue font-rajdhani font-semibold tracking-wider uppercase">
            Uploading...
          </p>
        </div>
      ) : (
        <>
          <div className="animate-float mb-4">
            <Upload className="w-16 h-16 text-neon-blue/60" />
          </div>
          <p className="font-rajdhani font-semibold text-lg tracking-wider uppercase text-gray-300 mb-2">
            Drop PDF Here
          </p>
          <p className="text-sm text-gray-500">
            or click to browse files
          </p>
          <div className="mt-4 flex items-center gap-2 text-xs text-gray-600">
            <span className="px-2 py-1 bg-white/5 border border-white/10">PDF</span>
            <span>Any size • Scanned OK • Multi-language</span>
          </div>
        </>
      )}
    </div>
  );
};

// Language Selector Component
const LanguageSelector = ({ sourceLang, targetLang, onSourceChange, onTargetChange }) => (
  <div className="flex items-center gap-4 p-4 bg-panel/50 border border-white/10">
    <div className="flex-1">
      <label className="text-xs font-mono text-gray-500 mb-1 block uppercase tracking-wider">
        Source Language
      </label>
      <Select value={sourceLang} onValueChange={onSourceChange}>
        <SelectTrigger 
          data-testid="source-lang-select"
          className="bg-black/50 border-white/10 text-white font-mono h-10"
        >
          <SelectValue />
        </SelectTrigger>
        <SelectContent className="bg-panel border-white/20">
          {LANGUAGES.map((lang) => (
            <SelectItem 
              key={lang.code} 
              value={lang.code}
              className="text-gray-300 focus:bg-neon-blue/20 focus:text-white"
            >
              {lang.native} ({lang.name})
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
    
    <div className="flex items-center justify-center w-12 h-12 bg-neon-purple/10 border border-neon-purple/30">
      <Languages className="w-5 h-5 text-neon-purple" />
    </div>
    
    <div className="flex-1">
      <label className="text-xs font-mono text-gray-500 mb-1 block uppercase tracking-wider">
        Target Language
      </label>
      <Select value={targetLang} onValueChange={onTargetChange}>
        <SelectTrigger 
          data-testid="target-lang-select"
          className="bg-black/50 border-white/10 text-white font-mono h-10"
        >
          <SelectValue />
        </SelectTrigger>
        <SelectContent className="bg-panel border-white/20">
          {LANGUAGES.filter(l => l.code !== "auto").map((lang) => (
            <SelectItem 
              key={lang.code} 
              value={lang.code}
              className="text-gray-300 focus:bg-neon-blue/20 focus:text-white"
            >
              {lang.native} ({lang.name})
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  </div>
);

// Progress Panel Component
const ProgressPanel = ({ job }) => {
  if (!job) return null;

  const getStatusIcon = () => {
    switch (job.status) {
      case "completed":
        return <CheckCircle className="w-5 h-5 text-neon-green" />;
      case "failed":
        return <AlertCircle className="w-5 h-5 text-red-500" />;
      case "processing":
        return <Loader2 className="w-5 h-5 text-neon-blue animate-spin" />;
      default:
        return <Clock className="w-5 h-5 text-yellow-500" />;
    }
  };

  return (
    <div className="p-4 bg-panel/50 border border-white/10 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          {getStatusIcon()}
          <div>
            <p className="font-rajdhani font-semibold uppercase tracking-wider text-white">
              {job.status === "completed" ? "Translation Complete" : 
               job.status === "failed" ? "Translation Failed" :
               job.status === "processing" ? "Translating..." : "Pending"}
            </p>
            <p className="text-xs text-gray-500 font-mono">
              {job.filename}
            </p>
          </div>
        </div>
        <span className="text-neon-blue font-mono text-lg">{job.progress}%</span>
      </div>
      
      <div className="relative">
        <Progress value={job.progress} className="h-2 bg-white/10" />
        {job.status === "processing" && (
          <div 
            className="absolute top-0 left-0 h-2 bg-neon-green progress-animated transition-all duration-300"
            style={{ width: `${job.progress}%` }}
          />
        )}
      </div>
      
      {job.total_pages > 0 && (
        <div className="flex justify-between text-xs font-mono text-gray-500">
          <span>Page {job.current_page || 0} / {job.total_pages}</span>
          <span>{job.status.toUpperCase()}</span>
        </div>
      )}
      
      {job.error_message && (
        <p className="text-red-400 text-sm mt-2">{job.error_message}</p>
      )}
    </div>
  );
};

// PDF Viewer Component
const PDFViewer = ({ pdfUrl, title, pageNumber, setPageNumber, totalPages, zoom, setZoom }) => {
  const containerRef = useRef(null);

  const handleZoomIn = () => setZoom(prev => Math.min(prev + 0.25, 3));
  const handleZoomOut = () => setZoom(prev => Math.max(prev - 0.25, 0.5));
  const handlePrevPage = () => setPageNumber(prev => Math.max(prev - 1, 1));
  const handleNextPage = () => setPageNumber(prev => Math.min(prev + 1, totalPages));

  return (
    <div className="flex flex-col h-full">
      {/* Toolbar */}
      <div className="h-12 bg-surface/80 border-b border-white/10 flex items-center justify-between px-4">
        <span className="font-rajdhani font-semibold text-sm uppercase tracking-wider text-gray-300">
          {title}
        </span>
        
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={handleZoomOut}
            className="h-8 w-8 text-gray-400 hover:text-neon-blue hover:bg-neon-blue/10"
            data-testid={`${title.toLowerCase().replace(' ', '-')}-zoom-out`}
          >
            <ZoomOut className="w-4 h-4" />
          </Button>
          <span className="text-xs font-mono text-gray-400 w-12 text-center">
            {Math.round(zoom * 100)}%
          </span>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleZoomIn}
            className="h-8 w-8 text-gray-400 hover:text-neon-blue hover:bg-neon-blue/10"
            data-testid={`${title.toLowerCase().replace(' ', '-')}-zoom-in`}
          >
            <ZoomIn className="w-4 h-4" />
          </Button>
        </div>
        
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={handlePrevPage}
            disabled={pageNumber <= 1}
            className="h-8 w-8 text-gray-400 hover:text-neon-blue hover:bg-neon-blue/10 disabled:opacity-30"
            data-testid={`${title.toLowerCase().replace(' ', '-')}-prev-page`}
          >
            <ChevronLeft className="w-4 h-4" />
          </Button>
          <span className="text-xs font-mono text-gray-400">
            {pageNumber} / {totalPages || 1}
          </span>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleNextPage}
            disabled={pageNumber >= totalPages}
            className="h-8 w-8 text-gray-400 hover:text-neon-blue hover:bg-neon-blue/10 disabled:opacity-30"
            data-testid={`${title.toLowerCase().replace(' ', '-')}-next-page`}
          >
            <ChevronRight className="w-4 h-4" />
          </Button>
        </div>
      </div>
      
      {/* PDF Content */}
      <ScrollArea className="flex-1 bg-void/50" ref={containerRef}>
        <div className="min-h-full flex items-start justify-center p-4">
          {pdfUrl ? (
            <Document
              file={pdfUrl}
              loading={
                <div className="flex items-center justify-center h-64">
                  <Loader2 className="w-8 h-8 text-neon-blue animate-spin" />
                </div>
              }
              error={
                <div className="flex flex-col items-center justify-center h-64 text-gray-500">
                  <AlertCircle className="w-12 h-12 mb-2" />
                  <p>Failed to load PDF</p>
                </div>
              }
            >
              <Page
                pageNumber={pageNumber}
                scale={zoom}
                className="shadow-2xl"
                renderTextLayer={false}
                renderAnnotationLayer={false}
              />
            </Document>
          ) : (
            <div className="flex flex-col items-center justify-center h-64 text-gray-600">
              <Eye className="w-12 h-12 mb-2 opacity-30" />
              <p className="font-rajdhani uppercase tracking-wider">No PDF Loaded</p>
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
};

// Main App Component
function App() {
  const [currentJob, setCurrentJob] = useState(null);
  const [sourceLang, setSourceLang] = useState("auto");
  const [targetLang, setTargetLang] = useState("en");
  const [isUploading, setIsUploading] = useState(false);
  const [originalPageNum, setOriginalPageNum] = useState(1);
  const [translatedPageNum, setTranslatedPageNum] = useState(1);
  const [originalZoom, setOriginalZoom] = useState(1);
  const [translatedZoom, setTranslatedZoom] = useState(1);
  const [syncScroll, setSyncScroll] = useState(true);
  const pollIntervalRef = useRef(null);

  // Sync page numbers when sync is enabled
  useEffect(() => {
    if (syncScroll) {
      setTranslatedPageNum(originalPageNum);
    }
  }, [originalPageNum, syncScroll]);

  // Poll for job status
  const pollJobStatus = useCallback(async (jobId) => {
    try {
      const response = await axios.get(`${API}/job/${jobId}`);
      const job = response.data;
      setCurrentJob(job);

      if (job.status === "completed" || job.status === "failed") {
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
        
        if (job.status === "completed") {
          toast.success("Translation completed successfully!");
        } else {
          toast.error(`Translation failed: ${job.error_message || "Unknown error"}`);
        }
      }
    } catch (error) {
      console.error("Error polling job status:", error);
    }
  }, []);

  // Handle file upload
  const handleUpload = async (file) => {
    setIsUploading(true);
    
    try {
      const formData = new FormData();
      formData.append("file", file);
      
      const response = await axios.post(
        `${API}/upload?source_lang=${sourceLang}&target_lang=${targetLang}`,
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        }
      );

      const job = response.data;
      setCurrentJob({
        ...job,
        status: "pending",
        progress: 0,
      });
      setOriginalPageNum(1);
      setTranslatedPageNum(1);

      toast.success(`Uploaded: ${file.name}`);

      // Start polling for status
      pollIntervalRef.current = setInterval(() => {
        pollJobStatus(job.job_id);
      }, 1000);
      
    } catch (error) {
      console.error("Upload error:", error);
      toast.error(error.response?.data?.detail || "Upload failed");
    } finally {
      setIsUploading(false);
    }
  };

  // Handle download
  const handleDownload = async () => {
    if (!currentJob || currentJob.status !== "completed") return;

    try {
      const response = await axios.get(
        `${API}/job/${currentJob.job_id || currentJob.id}/pdf/translated`,
        { responseType: "blob" }
      );
      
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `translated_${currentJob.filename}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      toast.success("Download started!");
    } catch (error) {
      toast.error("Download failed");
    }
  };

  // Handle reset
  const handleReset = () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
    setCurrentJob(null);
    setOriginalPageNum(1);
    setTranslatedPageNum(1);
    setOriginalZoom(1);
    setTranslatedZoom(1);
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, []);

  const jobId = currentJob?.job_id || currentJob?.id;
  const originalPdfUrl = jobId ? `${API}/job/${jobId}/pdf/original` : null;
  const translatedPdfUrl = currentJob?.status === "completed" && jobId 
    ? `${API}/job/${jobId}/pdf/translated` 
    : null;

  return (
    <div className="h-screen flex flex-col bg-void overflow-hidden">
      {/* Scanlines overlay */}
      <div className="scanlines"></div>
      
      {/* Grid background */}
      <div className="fixed inset-0 grid-background pointer-events-none"></div>
      
      <Header />
      
      <main className="flex-1 flex flex-col p-4 md:p-6 gap-4 relative z-10 overflow-hidden">
        {/* Control Panel */}
        <div className="bg-panel/80 backdrop-blur-xl border border-white/10 corner-decoration relative">
          <div className="p-4 space-y-4">
            <LanguageSelector
              sourceLang={sourceLang}
              targetLang={targetLang}
              onSourceChange={setSourceLang}
              onTargetChange={setTargetLang}
            />
            
            {!currentJob ? (
              <UploadZone onUpload={handleUpload} isUploading={isUploading} />
            ) : (
              <>
                <ProgressPanel job={currentJob} />
                
                <div className="flex gap-3">
                  {currentJob.status === "completed" && (
                    <Button
                      onClick={handleDownload}
                      className="flex-1 bg-neon-green/10 border border-neon-green text-neon-green hover:bg-neon-green hover:text-black font-rajdhani uppercase tracking-widest h-12 clip-chamfer"
                      data-testid="download-btn"
                    >
                      <Download className="w-4 h-4 mr-2" />
                      Download Translated PDF
                    </Button>
                  )}
                  
                  <Button
                    onClick={handleReset}
                    variant="outline"
                    className="bg-transparent border-white/20 text-gray-400 hover:border-red-500/50 hover:text-red-400 font-rajdhani uppercase tracking-wider h-12"
                    data-testid="reset-btn"
                  >
                    <RefreshCw className="w-4 h-4 mr-2" />
                    New Translation
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
        
        {/* Split View PDF Panels */}
        {currentJob && (
          <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 gap-4 min-h-0">
            {/* Original PDF Panel */}
            <div className="pdf-container corner-decoration min-h-[400px] flex flex-col">
              <PDFViewer
                pdfUrl={originalPdfUrl}
                title="Original PDF"
                pageNumber={originalPageNum}
                setPageNumber={(setter) => {
                  setOriginalPageNum(setter);
                  if (syncScroll) {
                    setTranslatedPageNum(typeof setter === 'function' ? setter(originalPageNum) : setter);
                  }
                }}
                totalPages={currentJob.total_pages}
                zoom={originalZoom}
                setZoom={setOriginalZoom}
              />
            </div>
            
            {/* Translated PDF Panel */}
            <div className="pdf-container corner-decoration min-h-[400px] flex flex-col">
              <PDFViewer
                pdfUrl={translatedPdfUrl}
                title="Translated PDF"
                pageNumber={translatedPageNum}
                setPageNumber={setTranslatedPageNum}
                totalPages={currentJob.total_pages}
                zoom={translatedZoom}
                setZoom={setTranslatedZoom}
              />
            </div>
          </div>
        )}
        
        {/* Empty state message */}
        {!currentJob && (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center text-gray-600">
              <FileText className="w-24 h-24 mx-auto mb-4 opacity-20" />
              <p className="font-rajdhani text-xl uppercase tracking-wider mb-2">
                No Document Loaded
              </p>
              <p className="text-sm">
                Upload a PDF to begin translation
              </p>
            </div>
          </div>
        )}
      </main>
      
      {/* Footer */}
      <footer className="h-10 bg-panel/50 border-t border-white/5 flex items-center justify-between px-6 text-xs font-mono text-gray-600">
        <span>PDF TRANSLATOR // OPEN SOURCE ENGINE</span>
        <span>TESSERACT OCR • LOCAL TRANSLATION</span>
      </footer>
      
      <Toaster 
        position="bottom-right"
        toastOptions={{
          style: {
            background: '#0A0A0C',
            border: '1px solid rgba(255,255,255,0.1)',
            color: '#EDEDED',
          },
        }}
      />
    </div>
  );
}

export default App;
