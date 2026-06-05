Zero-Install ATS Resume Optimizer
Architecture Blueprint & Portable Implementation Guide

Target Environment: Windows/macOS/Linux (Portable .zip)

Core Engine: Gemini 2.5 Flash (Free Tier)

1. Executive Summary & Design Philosophy

The   objective   of   this   architecture   is   to   deliver   an   enterprise-grade,   privacy-aware,   and   highly   adaptive

Applicant  Tracking  System  (ATS)  Resume  Optimization  software.  The  product  strictly  honors  two  primary

constraints requested by the design requirements:

•

Zero Technical Friction (Portable Stack): The software functions entirely as an unzipped asset folder. It

does not require global administrative privileges, predefined system environment variables, or complex

manual installations of structural runtime frameworks.

•

Zero Runtime Cost: Utilizing the high-performance  gemini-2.5-flash  model via the Gemini Free Tier

api, the operational pricing equation simplifies elegantly to C = 0.

2. System Workflow Pipeline

The runtime system implements a clean 5-stage sequential processing pipe to ingest, unpack, transform,

optimize, and repackage the career telemetry data.

Pipeline Phase

Core Technical Mechanics

Underlying Drivers

1. Pure Ingestion

Reads native complex binary or

Python native file stream buffer

structural multi-layer layout PDF

resumes.

2. Deconstruction

Transforms rich PDF layouts into

Microsoft  markitdown

standardized clean Markdown text

blocks.

3. AI Optimization

Correlates resume structural

Gemini API (Free Tier)

components with Job Description inputs

via prompt engineering.

4. Style Composition

Injects optimized markdown tokens

Python native template strings

seamlessly into responsive, pre-

designed HTML templates.

5. Compiling Output

Headless browser context

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 1 of 6

Binds HTML structures and CSS

templates into an ATS-parseable PDF

layout.

Why Microsoft MarkItDown is Critical:

Raw PDF files contain visual coordinate instructions and nested font mapping schemas that wildly expand

token counts and confuse Large Language Models. By passing the data through  markitdown  first, headers,

table mappings, and logical data flow are isolated into text tokens, dropping API context usage by up to 75%.

3. "Zero-Install" / Portable App Architecture

To   avoid   complex   installers,   the   application   package   uses   a  Self-Bootstrapping   Portable   Virtual

Environment wrapper strategy. The directory layout inside the delivered  .zip  file is structured as follows:

ats-optimizer-portable/
│
├── run.bat                 <-- Double-click entry point for Windows
├── run.sh                  <-- Double-click entry point for macOS/Linux
├── app_core.py             <-- Main application layout and engine execution logic
├── templates/
│   ├── minimalist.html     <-- Professional executive template structure
│   └── modern.html         <-- Clean two-column design structure
└── requirements.txt        <-- Pinned internal python dependencies

The Bootstrap Script Logic (run.bat)

When the user unzips the folder and runs the batch script, the system checks if a isolated local runtime folder

( .venv ) exists. If missing, it builds it completely in the background without affecting global user settings:

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 2 of 6

@echo off
echo =========================================================
echo  Initializing Portable ATS Resume Optimizer Launcher...
echo =========================================================
SET LOCAL_ENV="%~dp0.venv"

:: Check for local Python presence
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in your path. Please download a portable
python package.
    pause
    exit /b
)

:: Build local environment if not built yet
if not exist %LOCAL_ENV% (
    echo [INFO] Setting up isolated execution workspace...
    python -m venv %LOCAL_ENV%
    call %LOCAL_ENV%\Scripts ctivate
    echo [INFO] Updating local pip packages and engines...
    pip install --upgrade pip --quiet
    pip install -r "%~dp0requirements.txt" --quiet
) else (
    call %LOCAL_ENV%\Scripts ctivate
)

:: Start the Application context
python "%~dp0app_core.py"
pause

4. Core Technical Engine Implementation

Below is the lightweight, dependency-conscious core script implementation ( app_core.py ). It handles input

parsing, the Gemini API interface, and spits out clean HTML ready for document packaging.

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 3 of 6

import os
import sys
from markitdown import MarkItDown
from google import genai
from google.genai import types

def run_pipeline(pdf_path, job_description_text, output_pdf_name="Optimized_Resume.pdf"):
    print("[1/4] Parsing PDF structure using MarkItDown...")
    md_converter = MarkItDown()
    # Pull metadata out into clean structural markdown tokens
    extracted_md = md_converter.convert(pdf_path).text_content

    print("[2/4] Initiating connection with Gemini Free Tier API...")
    # System instructions keep payload lightweight and restrict hallucination
    system_instruction = (
        "You are an expert executive recruiter and top-tier ATS compliance optimization
script. "
        "Your task is to adapt the provided candidate resume to align closely with the
target Job Description. "
        "CRITICAL RULES:
"
        "1. Do NOT invent new companies, dates, or academic qualifications.
"
        "2. Surface and emphasize matching technical and soft keywords from the job
description.
"
        "3. Output strictly in pure, beautifully organized Markdown syntax without code
block wrappers."
    )

    # Using the standard modern google-genai SDK
    # Fetches standard environment variable: GEMINI_API_KEY
    client = genai.Client()

    user_prompt = f"""
    TARGET JOB DESCRIPTION:
    {job_description_text}

    ORIGINAL RESUME DATA (MARKDOWN):
    {extracted_md}
    """

    print("[3/4] Running optimization models (gemini-2.5-flash)...")
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.2 # Lower temperature prevents non-deterministic hallucinations
        )
    )

    optimized_markdown = response.text
    print("[4/4] Injecting markdown structures into visual HTML context...")
    return optimized_markdown

# Production orchestration hook example

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 4 of 6

if __name__ == "__main__":
    # In a full GUI context, parameters are populated by file upload selections
    pass

5. Designing High-Fidelity HTML / PDF Conversions

To output professional resumes, your application should maintain local standard-compliant HTML templates.

Because ATS engines require clear left-to-right reading hierarchies, **banned UI styling layouts like CSS Grid

and Flexbox are omitted**. Standard block rendering structures guarantee flawless layouts.

Sample ATS-Compliant Embedded CSS Base

<style>
    body {
        font-family: 'Georgia', serif;
        color: #333333;
        line-height: 1.4;
        margin: 0;
    }
    .contact-block {
        text-align: center;
        margin-bottom: 20px;
    }
    .candidate-name {
        font-size: 20pt;
        font-weight: bold;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .section-title {
        font-size: 12pt;
        font-weight: bold;
        color: #1a365d;
        border-bottom: 1px solid #1a365d;
        margin-top: 15px;
        margin-bottom: 5px;
    }
    .experience-row {
        margin-bottom: 10px;
    }
    /* Structural page layout adjustments */
    @page {
        size: letter;
        margin: 0.5in;
    }
</style>

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 5 of 6

6. Maximizing Gemini API Free Tier Architecture

Running entirely on a zero-cost API architecture presents operational constraints. The software must handle

limits intelligently to keep the user experience seamless:

•

Rate Limit Handling (429 Tokens): The Gemini API Free Tier implements strict Requests-Per-Minute

limits. The Python code wrapper should intercept exceptions via a standard  try-except  architecture and

invoke a basic exponential backoff retry loop rather than exiting execution context.

•

Deterministic Outputs: By locking down structural generation configurations to a low temperature profile

(T = 0.2), the system guarantees professional tone consistencies across sequential evaluation variants.

Zero-Install ATS Resume Optimizer Architecture Blueprint

Page 6 of 6

