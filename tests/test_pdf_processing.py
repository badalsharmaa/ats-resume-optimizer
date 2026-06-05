import os
import sys
from pathlib import Path
import pytest
import fitz
from markitdown import MarkItDown

# Adjust path so app_core can be imported from the root directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app_core import convert_html_to_pdf

# Mock HTML content representing a standard resume format
MOCK_RESUME_HTML = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Resume - Jane Doe</title>
    <style>
        body { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; font-size: 11pt; line-height: 1.4; color: #333; }
        h1 { font-size: 22pt; margin-bottom: 2px; text-transform: uppercase; color: #1a365d; }
        h2 { font-size: 14pt; border-bottom: 2px solid #2b6cb0; margin-top: 15px; color: #2b6cb0; padding-bottom: 2px; }
        p { margin: 4px 0; }
        .contact { font-size: 10pt; color: #4a5568; margin-bottom: 12px; }
        .job-title { font-weight: bold; color: #2d3748; }
        .job-company { font-style: italic; color: #4a5568; }
    </style>
</head>
<body>
    <h1>Jane Doe</h1>
    <p class="contact">Email: jane.doe@example.com | Phone: +1-555-019-2834 | Location: New York, NY</p>
    
    <h2>Professional Summary</h2>
    <p>Experienced software engineer specializing in Python, Flask applications, and PDF document workflows. Proven track record of optimizing ATS resumes, parsing complex text formats, and deploying containers.</p>
    
    <h2>Experience</h2>
    <p>
        <span class="job-title">Senior Software Developer</span> - 
        <span class="job-company">Tech Solutions Inc.</span> (2022 - Present)
    </p>
    <p>Led development of an enterprise document parsing pipeline utilizing PyMuPDF and MarkItDown, improving keyword extraction accuracy by 45%.</p>
    
    <h2>Skills</h2>
    <p>Python, Flask, PyMuPDF, Docker, CI/CD, Pytest, Markdown, REST APIs</p>
</body>
</html>
"""

def test_html_to_pdf_conversion_exists_and_readable(tmp_path):
    """
    Test that convert_html_to_pdf successfully converts HTML to a PDF file
    on disk and that it's a valid readable PDF.
    """
    pdf_path = tmp_path / "test_resume.pdf"
    
    # 1. Convert the HTML to PDF
    convert_html_to_pdf(MOCK_RESUME_HTML, str(pdf_path))
    
    # 2. Assert file exists and is non-empty
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0
    
    # 3. Check readability with fitz
    doc = fitz.open(str(pdf_path))
    assert len(doc) >= 1
    
    # Inspect first page
    page = doc[0]
    rect = page.rect
    assert rect.width == 612
    assert rect.height == 792
    
    doc.close()


def test_fitz_text_extraction_consistency(tmp_path):
    """
    Test that the generated PDF's layout and text are accurately preserved
    when extracted directly using PyMuPDF (fitz).
    """
    pdf_path = tmp_path / "test_resume.pdf"
    convert_html_to_pdf(MOCK_RESUME_HTML, str(pdf_path))
    
    doc = fitz.open(str(pdf_path))
    page = doc[0]
    extracted_text = page.get_text()
    
    # Check that critical keywords and details are parsed correctly
    assert "Jane Doe" in extracted_text
    assert "jane.doe@example.com" in extracted_text
    assert "Tech Solutions Inc." in extracted_text
    assert "Senior Software Developer" in extracted_text
    assert "PyMuPDF" in extracted_text
    assert "Flask" in extracted_text
    
    doc.close()


def test_markitdown_markdown_extraction_consistency(tmp_path):
    """
    Test that MarkItDown correctly parses the PDF and returns Markdown text
    preserving standard structural semantic representations.
    """
    pdf_path = tmp_path / "test_resume.pdf"
    convert_html_to_pdf(MOCK_RESUME_HTML, str(pdf_path))
    
    # Run MarkItDown converter
    md_converter = MarkItDown()
    extracted_md = md_converter.convert(str(pdf_path)).text_content
    
    # Assert extracted result is markdown string with content
    assert isinstance(extracted_md, str)
    assert len(extracted_md.strip()) > 0
    
    # Verify presence of text and structural markers
    assert "Jane Doe" in extracted_md
    assert "jane.doe@example.com" in extracted_md
    assert "Tech Solutions Inc." in extracted_md
    assert "Senior Software Developer" in extracted_md
    assert "Flask" in extracted_md
    assert "Docker" in extracted_md


def test_unicode_and_special_character_consistency(tmp_path):
    """
    Verify that internationalized characters, accents, and special symbols
    do not cause issues in the HTML -> PDF -> MarkItDown extraction pipeline.
    """
    special_html = """<!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body>
        <h1>Résumé - François Müller</h1>
        <p>Email: francois.muller@domain.de</p>
        <p>Expertise: Software Architecture & Machine Learning (机器学习 / AI)</p>
    </body>
    </html>
    """
    pdf_path = tmp_path / "unicode_test.pdf"
    convert_html_to_pdf(special_html, str(pdf_path))
    
    # Extract using MarkItDown
    md_converter = MarkItDown()
    extracted_md = md_converter.convert(str(pdf_path)).text_content
    
    # Ensure spelling/characters are retained and not garbled
    assert "François Müller" in extracted_md or "Francois Muller" in extracted_md
    assert "Résumé" in extracted_md or "Resume" in extracted_md
    assert "francois.muller@domain.de" in extracted_md
    assert "Software Architecture" in extracted_md
    
    # Check with fitz directly
    doc = fitz.open(str(pdf_path))
    raw_text = doc[0].get_text()
    assert "François Müller" in raw_text or "Francois Muller" in raw_text
    doc.close()


def test_empty_html_handling(tmp_path):
    """
    Verify the robustness of the converter when handling completely empty or minimal HTML.
    """
    pdf_path = tmp_path / "empty.pdf"
    minimal_html = "<html><body></body></html>"
    
    # This should complete without throwing exceptions
    convert_html_to_pdf(minimal_html, str(pdf_path))
    
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0
    
    # Verify it generates a valid PDF
    doc = fitz.open(str(pdf_path))
    assert len(doc) == 1
    doc.close()
