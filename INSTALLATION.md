# PDF Translator - Guía Completa de Instalación

## 🎯 ¿Qué es PDF Translator?

Una aplicación profesional para traducir documentos PDF de cualquier tipo:
- ✅ PDFs con texto nativo
- ✅ PDFs escaneados (imágenes)
- ✅ PDFs corruptos o mal formados
- ✅ PDFs con múltiples idiomas mezclados
- ✅ Documentos técnicos, legales, académicos

**Idiomas soportados:** Japonés, Inglés, Español, Chino (Simplificado/Tradicional), Coreano, Tailandés, Indonesio, Francés, Alemán, Portugués, Ruso, Árabe, Hindi, Vietnamita

---

## 🖥️ Instalación en Windows

### Requisitos Previos

1. **Python 3.11+**
   - Descargar de: https://www.python.org/downloads/
   - ⚠️ Marcar "Add Python to PATH" durante instalación

2. **Node.js 20+**
   - Descargar de: https://nodejs.org/
   - Instalar versión LTS

3. **MongoDB**
   - Descargar de: https://www.mongodb.com/try/download/community
   - Instalar MongoDB Community Server
   - El servicio inicia automáticamente

4. **Tesseract OCR**
   - Descargar de: https://github.com/UB-Mannheim/tesseract/wiki
   - Instalar con los paquetes de idiomas adicionales:
     - Japanese, Chinese (Simplified), Chinese (Traditional)
     - Korean, Thai, Spanish, Indonesian
   - Agregar a PATH: `C:\Program Files\Tesseract-OCR`

5. **Poppler** (para pdf2image)
   - Descargar de: https://github.com/osber/poppler-windows/releases
   - Extraer a `C:\poppler`
   - Agregar a PATH: `C:\poppler\bin`

6. **Git**
   - Descargar de: https://git-scm.com/download/win

### Pasos de Instalación

```powershell
# 1. Clonar el repositorio
git clone https://github.com/TU-USUARIO/pdf-translator.git
cd pdf-translator

# 2. Configurar Backend
cd backend

# Crear entorno virtual
python -m venv venv
.\venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt

# Instalar emergentintegrations (para Gemini AI)
pip install emergentintegrations --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/

# Configurar variables de entorno
copy .env.example .env
# Editar .env con notepad y agregar tu EMERGENT_LLM_KEY

# 3. Configurar Frontend
cd ../frontend

# Instalar dependencias
npm install -g yarn
yarn install

# Configurar variables de entorno
copy .env.example .env
# Editar .env - cambiar REACT_APP_BACKEND_URL=http://localhost:8001
```

### Ejecutar la Aplicación

**Terminal 1 - Backend:**
```powershell
cd pdf-translator/backend
.\venv\Scripts\activate
uvicorn server:app --host 0.0.0.0 --port 8001 --reload
```

**Terminal 2 - Frontend:**
```powershell
cd pdf-translator/frontend
yarn start
```

**Abrir navegador:** http://localhost:3000

---

## 🐧 Instalación en Linux (Ubuntu/Debian)

```bash
# 1. Instalar dependencias del sistema
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip nodejs npm
sudo apt install -y tesseract-ocr tesseract-ocr-jpn tesseract-ocr-chi-sim 
sudo apt install -y tesseract-ocr-chi-tra tesseract-ocr-kor tesseract-ocr-tha
sudo apt install -y tesseract-ocr-spa tesseract-ocr-ind poppler-utils

# 2. Instalar MongoDB
curl -fsSL https://pgp.mongodb.com/server-7.0.asc | sudo gpg -o /usr/share/keyrings/mongodb-server-7.0.gpg --dearmor
echo "deb [ signed-by=/usr/share/keyrings/mongodb-server-7.0.gpg ] http://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list
sudo apt update
sudo apt install -y mongodb-org
sudo systemctl start mongod
sudo systemctl enable mongod

# 3. Instalar Yarn
npm install -g yarn

# 4. Clonar y configurar
git clone https://github.com/TU-USUARIO/pdf-translator.git
cd pdf-translator

# Backend
cd backend
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install emergentintegrations --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/
cp .env.example .env
# Editar .env con nano o vim

# Frontend
cd ../frontend
yarn install
cp .env.example .env
# Editar .env
```

### Ejecutar en Linux

```bash
# Terminal 1 - Backend
cd pdf-translator/backend
source venv/bin/activate
uvicorn server:app --host 0.0.0.0 --port 8001 --reload

# Terminal 2 - Frontend
cd pdf-translator/frontend
yarn start
```

---

## 🍎 Instalación en macOS

```bash
# 1. Instalar Homebrew (si no lo tienes)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. Instalar dependencias
brew install python@3.11 node mongodb/brew/mongodb-community tesseract poppler

# Instalar paquetes de idiomas para Tesseract
brew install tesseract-lang

# Iniciar MongoDB
brew services start mongodb-community

# 3. Instalar Yarn
npm install -g yarn

# 4. Clonar y configurar (igual que Linux)
git clone https://github.com/TU-USUARIO/pdf-translator.git
cd pdf-translator

# Seguir mismos pasos que Linux para backend y frontend
```

---

## 🐳 Instalación con Docker (Recomendado)

```bash
# 1. Clonar repositorio
git clone https://github.com/TU-USUARIO/pdf-translator.git
cd pdf-translator

# 2. Configurar variables de entorno
cp backend/.env.example backend/.env
# Editar backend/.env con tu EMERGENT_LLM_KEY

# 3. Ejecutar con Docker Compose
docker-compose up -d

# 4. Abrir navegador
# http://localhost:3000
```

**docker-compose.yml:**
```yaml
version: '3.8'

services:
  mongodb:
    image: mongo:7
    volumes:
      - mongo_data:/data/db
    ports:
      - "27017:27017"

  backend:
    build: ./backend
    ports:
      - "8001:8001"
    environment:
      - MONGO_URL=mongodb://mongodb:27017
      - DB_NAME=pdf_translator
    depends_on:
      - mongodb
    volumes:
      - ./backend/uploads:/app/uploads
      - ./backend/outputs:/app/outputs

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      - REACT_APP_BACKEND_URL=http://localhost:8001
    depends_on:
      - backend

volumes:
  mongo_data:
```

---

## ⚙️ Configuración de Variables de Entorno

### Backend (.env)
```env
# MongoDB
MONGO_URL=mongodb://localhost:27017
DB_NAME=pdf_translator

# CORS (permitir frontend)
CORS_ORIGINS=*

# API Key para Gemini AI (obtener en emergent.sh)
EMERGENT_LLM_KEY=tu_clave_aqui
```

### Frontend (.env)
```env
# URL del backend
REACT_APP_BACKEND_URL=http://localhost:8001
```

---

## 🔑 Obtener EMERGENT_LLM_KEY

1. Ir a https://emergent.sh
2. Crear cuenta o iniciar sesión
3. Ir a **Profile → Universal Key**
4. Copiar la clave
5. Pegarla en `backend/.env`

**Nota:** Esta clave tiene créditos que se consumen por uso. Para uso ilimitado gratuito, contactar para integrar Argos Translate.

---

## 📖 Uso de la Aplicación

1. **Abrir** http://localhost:3000
2. **Seleccionar idiomas:**
   - Idioma origen (o "Auto Detect")
   - Idioma destino
3. **Subir PDF:** Arrastrar o hacer clic en la zona de upload
4. **Esperar traducción:** Ver progreso en tiempo real
5. **Descargar:** Clic en "Download Translated PDF"

---

## 🛠️ Solución de Problemas

### Error: Tesseract not found
```bash
# Windows: Agregar a PATH
setx PATH "%PATH%;C:\Program Files\Tesseract-OCR"

# Linux
sudo apt install tesseract-ocr

# macOS
brew install tesseract
```

### Error: MongoDB connection failed
```bash
# Windows: Iniciar servicio
net start MongoDB

# Linux
sudo systemctl start mongod

# macOS
brew services start mongodb-community
```

### Error: poppler/pdfinfo not found
```bash
# Windows: Instalar poppler y agregar a PATH
# Linux
sudo apt install poppler-utils

# macOS
brew install poppler
```

---

## 📁 Estructura del Proyecto

```
pdf-translator/
├── backend/
│   ├── server.py          # API FastAPI
│   ├── requirements.txt   # Dependencias Python
│   ├── .env              # Variables de entorno
│   ├── uploads/          # PDFs originales
│   └── outputs/          # PDFs traducidos
├── frontend/
│   ├── src/
│   │   ├── App.js        # Componente principal
│   │   ├── App.css       # Estilos
│   │   └── components/   # Componentes UI
│   ├── package.json      # Dependencias Node
│   └── .env              # Variables de entorno
├── README.md
└── INSTALLATION.md       # Este archivo
```

---

## 📞 Soporte

- **Issues:** https://github.com/TU-USUARIO/pdf-translator/issues
- **Documentación API:** http://localhost:8001/docs (Swagger UI)

---

## 📄 Licencia

MIT License - Uso libre para proyectos personales y comerciales.
