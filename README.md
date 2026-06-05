# ⚡ Zero-Install ATS Resume Optimizer & Portable Studio

A privacy-focused, zero-install, and zero-runtime-cost desktop-grade web application to optimize resumes for Applicant Tracking Systems (ATS).

Developed in alignment with the [ATS Resume Optimizer Architecture Blueprint](ats_resume_optimizer_architecture_guide.md).

---

## 🌟 Key Features

*   **Zero Technical Friction**: Double-click execution launchers (`run.sh` for macOS/Linux and `run.bat` for Windows) automatically check, download, and configure isolated python virtual environments (using the high-performance `uv` package manager). No manual installer is required.
*   **Privacy-Aware**: Uses Microsoft's `markitdown` library to parse and deconstruct PDF resumes locally. Only the raw, visual-noise-free text content is transmitted to the AI, reducing context size by up to 75%.
*   **Gemini 2.5 Flash Free Tier**: Leverages the high-performance `gemini-2.5-flash` model for zero-cost operation.
*   **Structured AI Generation**: Employs JSON schema output boundaries to ensure deterministic response streams containing before-and-after ATS scores, keyword match tables, improvement summaries, and optimized markdown.
*   **Pure Python PDF Compiler**: Compiles responsive HTML templates directly to standard-compliant PDFs using the PyMuPDF `fitz.Story` canvas. It does not require complex system libraries like Pango, Cairo, or `wkhtmltopdf` which are notoriously hard to install cross-platform.
*   **Conflict-Free Startup**: Dynamically scans for available ports starting at `5050` to prevent crashes when ports are locked by other processes, automatically directing your default browser to the correct page.
*   **Self-Healing API Calls**: Implements automated exponential backoff retries to gracefully handle `429 (Resource Exhausted)` rate-limiting exceptions under the Gemini Free Tier.

---

## 🛠️ Architecture Workflow

```mermaid
graph TD
    A[Upload PDF Resume] --> B[Local MarkItDown Deconstruction]
    B -->|Text Markdown| C[Gemini 2.5 Flash API]
    D[Target Job Description] --> C
    C -->|Structured JSON Output| E[Parsed Results & Score Comparison]
    E -->|Optimized Resume Markdown| F[Markdown to HTML Converter]
    F -->|Injected HTML Template| G[PyMuPDF Story Layout Canvas]
    G -->|ATS-parseable PDF| H[Output Download File]
```

---

## 🚀 Quick Start

Ensure you have a **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/).

### On macOS / Linux:
1. Open your terminal and navigate to the directory:
   ```bash
   cd ats-resume-optimizer
   ```
2. Run the launcher script:
   ```bash
   ./run.sh
   ```
   *(Alternatively, double-click `run.sh` from Finder)*

### On Windows:
1. Double-click `run.bat` in File Explorer.

*The launcher will bootstrap the local python sandbox, sync all package requirements, start the Flask server, and automatically open your default browser to the web interface.*

### On Vercel (Cloud Hosting):
1. Install the Vercel CLI:
   ```bash
   npm install -g vercel
   ```
2. Navigate to the project root folder and run:
   ```bash
   vercel
   ```
3. Follow the CLI prompts to link and deploy your project. Vercel will build the serverless Python environment automatically.

---

## 🧰 Technology Stack

*   **Core Backend**: Python 3.12 (sandboxed via [uv](https://github.com/astral-sh/uv))
*   **Web Framework**: Flask (lightweight port listener)
*   **Deconstruction Engine**: Microsoft [MarkItDown](https://github.com/microsoft/markitdown)
*   **AI Engine**: Gemini 2.5 Flash (via [google-genai](https://github.com/google/generative-ai-python) SDK)
*   **PDF Compiler**: PyMuPDF [fitz.Story](https://github.com/pymupdf/PyMuPDF)
*   **Markdown Utility**: markdown-it-py (python-markdown)
*   **Frontend UI**: HTML5 / CSS3 (Inter/Outfit fonts, Glassmorphic Theme, responsive styling)

---

## 🎨 Visual Themes Included

*   **Minimalist (Executive)**: Classic, formal Georgia serif layout. Excellent for senior leadership and traditional fields.
*   **Modern Accent**: Sans-serif (Helvetica/Arial) layout with bold left-border color accents on section headers. Ideal for tech, product, and design roles.

*Note: Both templates follow strict ATS parser-compliance rules (omitting flexbox and grid tags inside the PDF body to guarantee flawless left-to-right parsing order).*

---

## 🧪 Running the Tests

To verify PDF text extraction (using `markitdown`) and HTML-to-PDF conversion consistency (using `PyMuPDF`), you can run the `pytest` suite:

```bash
# If using uv (fastest)
uv run pytest

# If using standard python virtual environment
source .venv/bin/activate
pytest
```

## 🐳 Docker Deployment

The application includes a multi-platform-ready, highly optimized Dockerfile using `python:3.11-slim` as the base image. It takes care of compiling PyMuPDF dependencies and isolates the runtime.

### Build the Docker Image
```bash
docker build -t ats-resume-optimizer .
```

### Run the Docker Container
Run the container, mapping port 5050 on your host to 5050 in the container:
```bash
docker run -d -p 5050:5050 ats-resume-optimizer
```

*Note: The Flask application in the container binds to `0.0.0.0` (all network interfaces) and uses `DOCKER_ENV=true` to skip automated browser execution inside the headless container. Access the web interface on `http://localhost:5050`.*

---
Designed for portability, privacy, and zero runtime cost.

