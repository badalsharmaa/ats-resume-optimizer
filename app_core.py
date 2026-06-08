import os
import sys
import uuid
import json
import time
import tempfile
import webbrowser
from threading import Timer
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory
from markitdown import MarkItDown
import markdown
from pydantic import BaseModel, Field
from typing import List
from google import genai
from google.genai import types

app = Flask(__name__)

# Base directories
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"

if os.environ.get("VERCEL"):
    OUTPUTS_DIR = Path("/tmp")
else:
    OUTPUTS_DIR = BASE_DIR / "outputs"
    OUTPUTS_DIR.mkdir(exist_ok=True)

# Pydantic Schemas for Gemini Structured JSON output
class KeywordAnalysisItem(BaseModel):
    keyword: str = Field(description="The keyword or technology being analyzed")
    found_before: bool = Field(description="Whether the keyword was present in the original resume")
    found_after: bool = Field(description="Whether the keyword is present in the optimized resume")
    importance: str = Field(description="Importance level: High, Medium, or Low")
    recommended_placement: str = Field(description="Where this keyword should be placed in the resume")

class OptimizationResponse(BaseModel):
    optimized_resume_markdown: str = Field(description="The full optimized resume content formatted in clean, standard Markdown. Do not include markdown code block wrappers (like ```markdown). Start directly with the candidate's name as H1.")
    ats_score_before: int = Field(description="Estimated ATS match score for the original resume (0 to 100)")
    ats_score_after: int = Field(description="Estimated ATS match score for the optimized resume (0 to 100)")
    keyword_analysis: List[KeywordAnalysisItem] = Field(description="List of key technical and soft keywords analyzed from the job description")
    improvement_summary: str = Field(description="A brief summary of key improvements made to align the resume with the job description")

def call_gemini_with_retry(client, model, contents, config):
    max_retries = 3
    base_delay = 5.0  # seconds
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=config
            )
            return response
        except Exception as e:
            err_str = str(e)
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                print(f"[RETRY] API Call failed: {err_str}. Retrying in {delay:.1f} seconds... (Attempt {attempt+1}/{max_retries})")
                time.sleep(delay)
            else:
                raise e
    raise Exception("Exceeded maximum retry attempts for Gemini API call.")

def convert_html_to_pdf(html_content, output_path):
    import fitz
    import io
    
    # Letter size is 612 x 792 points.
    rect = fitz.Rect(0, 0, 612, 792)
    # Margins: 36 points = 0.5 inches
    borders = (36, 36, -36, -36)
    where = rect + borders
    
    out_file = io.BytesIO()
    writer = fitz.DocumentWriter(out_file)
    
    # Load HTML structure into Story
    story = fitz.Story(html=html_content)
    
    more = 1
    while more:
        device = writer.begin_page(rect)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
        
    writer.close()
    out_file.seek(0)
    
    doc = fitz.open("pdf", out_file.read())
    doc.save(output_path)
    doc.close()

@app.route("/")
def index():
    # Read and serve templates/index.html
    index_path = TEMPLATES_DIR / "index.html"
    if index_path.exists():
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return "Error: index.html not found.", 404

@app.route("/optimize", methods=["POST"])
def optimize():
    # 1. Parse request parameters
    api_key = request.form.get("api_key")
    job_description = request.form.get("job_description")
    template_name = request.form.get("template", "minimalist")
    custom_instructions = request.form.get("custom_instructions", "")
    
    if not api_key:
        return jsonify({"error": "Gemini API Key is required."}), 400
    if not job_description:
        return jsonify({"error": "Job description is required."}), 400
    if "resume" not in request.files:
        return jsonify({"error": "Resume file is required."}), 400
        
    resume_file = request.files["resume"]
    if resume_file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    # Create temporary file to store the upload
    temp_dir = tempfile.gettempdir()
    temp_pdf_path = os.path.join(temp_dir, f"upload_{uuid.uuid4().hex}.pdf")
    resume_file.save(temp_pdf_path)

    try:
        # Step 1: Deconstruction using MarkItDown
        print("[PIPELINE] Reading PDF structure using MarkItDown...")
        md_converter = MarkItDown()
        extracted_md = md_converter.convert(temp_pdf_path).text_content
        
        # Step 2: Set up Gemini Client and prompt
        print("[PIPELINE] Connecting to Gemini API...")
        client = genai.Client(api_key=api_key)
        
        system_instruction = (
            "You are an expert executive recruiter and top-tier ATS compliance optimization system. "
            "Your task is to adapt the provided candidate resume to align closely with the target Job Description. "
            "CRITICAL RULES:\n"
            "1. Do NOT invent new companies, work history dates, or academic qualifications. Keep existing ones completely intact.\n"
            "2. Surface, emphasize, and weave in matching technical and soft keywords from the job description into the professional summary and work experience bullets where logically applicable.\n"
            "3. Format the entire optimized resume structure using clean, standard Markdown syntax. Start directly with the candidate's name as H1 (# Name), followed by a contact info paragraph. "
            "Do not use markdown code block wrappers (e.g. ```markdown) in the response.\n"
        )
        
        if custom_instructions:
            system_instruction += f"USER ADJUSTMENTS:\n{custom_instructions}\n"

        user_prompt = f"""
        TARGET JOB DESCRIPTION:
        {job_description}

        ORIGINAL RESUME DATA (MARKDOWN):
        {extracted_md}
        """

        # Step 3: Run optimization model with Structured Schema
        print("[PIPELINE] Running Gemini optimization models (gemini-2.5-flash)...")
        response = call_gemini_with_retry(
            client=client,
            model='gemini-2.5-flash',
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=OptimizationResponse,
            )
        )

        result_data = json.loads(response.text)
        optimized_md = result_data.get("optimized_resume_markdown", "")
        
        # Step 4: Convert Markdown to HTML and inject into selected style template
        print("[PIPELINE] Formatting layout and preparing PDF compilation...")
        resume_html_body = markdown.markdown(optimized_md)
        
        # Load style template
        template_file = TEMPLATES_DIR / f"{template_name}.html"
        if not template_file.exists():
            template_file = TEMPLATES_DIR / "minimalist.html"
            
        with open(template_file, "r", encoding="utf-8") as f:
            template_html = f.read()
            
        full_html = template_html.replace("{{ RESUME_CONTENT }}", resume_html_body)
        
        # Generate unique IDs for downloads
        file_id = uuid.uuid4().hex
        pdf_filename = f"Optimized_Resume_{file_id}.pdf"
        md_filename = f"Optimized_Resume_{file_id}.md"
        
        pdf_path = OUTPUTS_DIR / pdf_filename
        md_path = OUTPUTS_DIR / md_filename
        
        # Write files
        convert_html_to_pdf(full_html, str(pdf_path))
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(optimized_md)

        # Return results to frontend
        print("[PIPELINE] Process complete.")
        return jsonify({
            "ats_score_before": result_data.get("ats_score_before", 0),
            "ats_score_after": result_data.get("ats_score_after", 0),
            "keyword_analysis": result_data.get("keyword_analysis", []),
            "improvement_summary": result_data.get("improvement_summary", ""),
            "optimized_resume_markdown": optimized_md,
            "pdf_download_url": f"/download/pdf/{pdf_filename}",
            "md_download_url": f"/download/md/{md_filename}"
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed during pipeline execution: {str(e)}"}), 500
    finally:
        # Clean up temp file
        if os.path.exists(temp_pdf_path):
            os.remove(temp_pdf_path)

@app.route("/download/pdf/<filename>")
def download_pdf(filename):
    # Prevent directory traversal
    safe_filename = Path(filename).name
    return send_from_directory(OUTPUTS_DIR, safe_filename, as_attachment=True, mimetype="application/pdf")

@app.route("/download/md/<filename>")
def download_md(filename):
    safe_filename = Path(filename).name
    return send_from_directory(OUTPUTS_DIR, safe_filename, as_attachment=True, mimetype="text/markdown")

def find_free_port(start_port=5050):
    import socket
    port = start_port
    while port < 65535:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                port += 1
    raise IOError("No free ports found.")

def open_browser(port):
    webbrowser.open_new(f"http://127.0.0.1:{port}/")

if __name__ == "__main__":
    port = find_free_port(5050)
    print("=========================================================")
    print(f" Starting ATS Resume Optimizer Server at http://127.0.0.1:{port}/")
    print("=========================================================")
    Timer(1.5, open_browser, args=[port]).start()
    app.run(host="127.0.0.1", port=port, debug=False)
