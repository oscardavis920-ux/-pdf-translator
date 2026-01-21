# PDF Translator 🌍📄

**Traductor de PDFs profesional - 100% GRATUITO, SIN LÍMITES, FUNCIONA OFFLINE**

![PDF Translator](docs/screenshot.png)

## ✨ Características

- ✅ **100% Gratuito** - Sin API keys, sin créditos, sin pagos
- ✅ **Sin límites** - Traduce todos los PDFs que quieras
- ✅ **Funciona offline** - No necesita internet después de instalado
- ✅ **Cualquier PDF** - Escaneados, texto, corruptos, multi-idioma
- ✅ **10 idiomas** - Inglés, Español, Japonés, Chino, Coreano, Francés, Alemán, Portugués, Ruso, Árabe
- ✅ **UI Gaming** - Interfaz futurista con tema oscuro y neón

## 🚀 Instalación Rápida

### Opción 1: Docker (Recomendado - Más fácil)

```bash
git clone https://github.com/TU-USUARIO/pdf-translator.git
cd pdf-translator
docker-compose up -d
```
Abrir: http://localhost:3000

### Opción 2: Instalación Manual

Ver [INSTALLATION.md](INSTALLATION.md) para instrucciones detalladas en:
- Windows
- Linux/Ubuntu
- macOS

## 📋 Requisitos

| Requisito | Versión |
|-----------|---------|
| Python | 3.11+ |
| Node.js | 20+ |
| MongoDB | 7+ |
| Tesseract OCR | 5+ |

## 🎯 Uso

1. Abrir http://localhost:3000
2. Seleccionar idioma origen y destino
3. Arrastrar PDF o hacer clic para subir
4. Esperar traducción (ver progreso)
5. Descargar PDF traducido

## 🌐 Idiomas Soportados

| Idioma | Código |
|--------|--------|
| 🇬🇧 English | en |
| 🇪🇸 Español | es |
| 🇯🇵 日本語 | ja |
| 🇨🇳 中文 | zh |
| 🇰🇷 한국어 | ko |
| 🇫🇷 Français | fr |
| 🇩🇪 Deutsch | de |
| 🇵🇹 Português | pt |
| 🇷🇺 Русский | ru |
| 🇸🇦 العربية | ar |

## 🔧 Motor de Traducción

Usa **Argos Translate** - Motor de traducción neural open-source:
- 🆓 100% gratuito
- 🔒 100% privado (todo local)
- ♾️ Sin límites de uso
- 🌐 Funciona sin internet

## 📁 Estructura

```
pdf-translator/
├── backend/           # API FastAPI + Argos Translate
├── frontend/          # React + TailwindCSS
├── docker-compose.yml # Instalación con Docker
├── INSTALLATION.md    # Guía detallada
└── README.md
```

## 📄 Licencia

MIT License - Uso libre personal y comercial.

## ⭐ Créditos

- [Argos Translate](https://github.com/argosopentech/argos-translate) - Motor de traducción
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) - OCR
- [PyMuPDF](https://pymupdf.readthedocs.io/) - Procesamiento PDF
