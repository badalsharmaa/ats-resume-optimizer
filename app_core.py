import os
import sys
import uuid
import json
import time
import tempfile
import webbrowser
from threading import Timer
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory, Response
from markitdown import MarkItDown
import markdown
from pydantic import BaseModel, Field
from typing import List
from google import genai
from google.genai import types
import requests

app = Flask(__name__)

# Base directories
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"

if os.environ.get("VERCEL"):
    OUTPUTS_DIR = Path("/tmp")
else:
    OUTPUTS_DIR = BASE_DIR / "outputs"
    OUTPUTS_DIR.mkdir(exist_ok=True)

# Accent color mapping for template customization
COLOR_MAP = {
    "blue": {"primary": "#1a365d", "accent": "#2b6cb0"},
    "emerald": {"primary": "#064e3b", "accent": "#10b981"},
    "purple": {"primary": "#4c1d95", "accent": "#8b5cf6"},
    "crimson": {"primary": "#7f1d1d", "accent": "#ef4444"},
    "slate": {"primary": "#1e293b", "accent": "#64748b"}
}

# Pydantic Schemas for Gemini Structured JSON output
class KeywordAnalysisItem(BaseModel):
    keyword: str = Field(description="The keyword or technology being analyzed")
    category: str = Field(description="The category of the skill/keyword: 'Hard Skills', 'Soft Skills', or 'Tools/Platforms'")
    found_before: bool = Field(description="Whether the keyword was present in the original resume")
    found_after: bool = Field(description="Whether the keyword is present in the optimized resume")
    importance: str = Field(description="Importance level: High, Medium, or Low")
    recommended_placement: str = Field(description="Where this keyword should be placed in the resume")

class LinkedInProfileOptimization(BaseModel):
    headline: str = Field(description="An optimized, high-impact LinkedIn Headline (max 220 characters) incorporating key search terms and value proposition")
    about: str = Field(description="An optimized, engaging, and professional LinkedIn 'About' summary section (written in first-person, structured with spacing, highlighting key achievements and skills, approx 3-4 paragraphs)")

class OptimizationResponse(BaseModel):
    optimized_resume_markdown: str = Field(description="The full optimized resume content formatted in clean, standard Markdown. Do not include markdown code block wrappers (like ```markdown). Start directly with the candidate's name as H1.")
    ats_score_before: int = Field(description="Estimated ATS match score for the original resume (0 to 100)")
    ats_score_after: int = Field(description="Estimated ATS match score for the optimized resume (0 to 100)")
    keyword_analysis: List[KeywordAnalysisItem] = Field(description="List of key technical and soft keywords analyzed from the job description")
    critical_missing_skills: List[str] = Field(description="List of critical skills/requirements from the job description that are completely missing or weak in the original resume and are highly important for the role")
    nice_to_have_missing_skills: List[str] = Field(description="List of nice-to-have or secondary skills/requirements from the job description that are missing or weak in the original resume")
    linkedin_optimization: LinkedInProfileOptimization = Field(description="Optimized LinkedIn Headline and About section content")
    improvement_summary: str = Field(description="A brief summary of key improvements made to align the resume with the job description")

def call_ollama(url, model, system_instruction, user_prompt):
    is_chat = "/api/chat" in url
    headers = {"Content-Type": "application/json"}
    
    if is_chat:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt}
            ],
            "format": "json",
            "stream": False
        }
    else:
        # api/generate
        payload = {
            "model": model,
            "system": system_instruction,
            "prompt": user_prompt,
            "format": "json",
            "stream": False
        }
        
    response = requests.post(url, json=payload, headers=headers, timeout=120)
    response.raise_for_status()
    resp_json = response.json()
    
    if is_chat:
        content = resp_json.get("message", {}).get("content", "")
    else:
        content = resp_json.get("response", "")
        
    return content

def extract_json_content(content):
    content = content.strip()
    first_idx = content.find('{')
    last_idx = content.rfind('}')
    if first_idx != -1 and last_idx != -1 and last_idx > first_idx:
        json_str = content[first_idx:last_idx+1]
        return json.loads(json_str)
    return json.loads(content)


def normalize_ollama_response(data):
    normalized = {}
    
    # Handle scores
    try:
        normalized["ats_score_before"] = int(data.get("ats_score_before", 0))
    except Exception:
        normalized["ats_score_before"] = 0
        
    try:
        normalized["ats_score_after"] = int(data.get("ats_score_after", 0))
    except Exception:
        normalized["ats_score_after"] = 0
        
    normalized["optimized_resume_markdown"] = data.get("optimized_resume_markdown", "")
    normalized["improvement_summary"] = data.get("improvement_summary", "")
    
    # Handle keywords
    keywords = data.get("keyword_analysis", [])
    normalized_keywords = []
    if isinstance(keywords, list):
        for kw in keywords:
            if isinstance(kw, dict):
                normalized_keywords.append({
                    "keyword": kw.get("keyword", ""),
                    "category": kw.get("category", "Hard Skills"),
                    "found_before": bool(kw.get("found_before", False)),
                    "found_after": bool(kw.get("found_after", False)),
                    "importance": kw.get("importance", "Medium"),
                    "recommended_placement": kw.get("recommended_placement", "")
                })
    normalized["keyword_analysis"] = normalized_keywords
    
    # Handle missing skills
    normalized["critical_missing_skills"] = [str(x) for x in data.get("critical_missing_skills", [])]
    normalized["nice_to_have_missing_skills"] = [str(x) for x in data.get("nice_to_have_missing_skills", [])]
    
    # Handle LinkedIn
    linkedin = data.get("linkedin_optimization", {})
    if not isinstance(linkedin, dict):
        linkedin = {}
    
    headline = linkedin.get("headline", data.get("linkedin_headline", ""))
    about = linkedin.get("about", data.get("linkedin_about", ""))
    
    normalized["linkedin_optimization"] = {
        "headline": headline,
        "about": about
    }
    
    return normalized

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
            yield ("result", response)
            return
        except Exception as e:
            err_str = str(e)
            is_rate_limit = "429" in err_str or "ResourceExhausted" in err_str or "RESOURCE_EXHAUSTED" in err_str
            rate_limit_msg = " (Rate limit hit)" if is_rate_limit else ""
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                yield ("log", f"[RETRY] API Call failed{rate_limit_msg}: {err_str}. Retrying in {delay:.1f} seconds... (Attempt {attempt+1}/{max_retries})")
                time.sleep(delay)
            else:
                raise e
    raise Exception("Exceeded maximum retry attempts for Gemini API call.")

def run_llm_optimization(provider, api_key, model, ollama_url, system_instruction, user_prompt):
    if provider == "gemini":
        model_name = model or 'gemini-2.5-flash'
        try:
            client = genai.Client(api_key=api_key)
            for event_type, val in call_gemini_with_retry(
                client=client,
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=OptimizationResponse,
                )
            ):
                if event_type == "log":
                    yield ("log", val)
                elif event_type == "result":
                    try:
                        data = json.loads(val.text)
                        normalized_data = normalize_ollama_response(data)
                        yield ("result", normalized_data)
                    except Exception as e:
                        yield ("error", f"Failed to parse Gemini response: {str(e)}")
        except Exception as e:
            yield ("error", str(e))
    elif provider == "openai":
        model_name = model or 'gpt-4o-mini'
        yield ("log", f"Connecting to OpenAI API with model {model_name}...")
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2
            }
            response = requests.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            resp_json = response.json()
            content = resp_json["choices"][0]["message"]["content"]
            data = extract_json_content(content)
            normalized_data = normalize_ollama_response(data)
            yield ("result", normalized_data)
        except Exception as e:
            yield ("error", f"OpenAI execution failed: {str(e)}")
    elif provider == "anthropic":
        model_name = model or 'claude-3-5-sonnet-20241022'
        yield ("log", f"Connecting to Anthropic API with model {model_name}...")
        try:
            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "system": system_instruction,
                "messages": [
                    {"role": "user", "content": user_prompt}
                ],
                "max_tokens": 4000,
                "temperature": 0.2
            }
            response = requests.post("https://api.anthropic.com/v1/messages", json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            resp_json = response.json()
            content = resp_json["content"][0]["text"]
            data = extract_json_content(content)
            normalized_data = normalize_ollama_response(data)
            yield ("result", normalized_data)
        except Exception as e:
            yield ("error", f"Anthropic execution failed: {str(e)}")
    elif provider == "groq":
        model_name = model or 'llama-3.3-70b-versatile'
        yield ("log", f"Connecting to Groq API with model {model_name}...")
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2
            }
            response = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            resp_json = response.json()
            content = resp_json["choices"][0]["message"]["content"]
            data = extract_json_content(content)
            normalized_data = normalize_ollama_response(data)
            yield ("result", normalized_data)
        except Exception as e:
            yield ("error", f"Groq execution failed: {str(e)}")
    elif provider == "deepseek":
        model_name = model or 'deepseek-chat'
        yield ("log", f"Connecting to DeepSeek API with model {model_name}...")
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2
            }
            response = requests.post("https://api.deepseek.com/v1/chat/completions", json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            resp_json = response.json()
            content = resp_json["choices"][0]["message"]["content"]
            data = extract_json_content(content)
            normalized_data = normalize_ollama_response(data)
            yield ("result", normalized_data)
        except Exception as e:
            yield ("error", f"DeepSeek execution failed: {str(e)}")
    elif provider == "ollama":
        model_name = model or 'llama3'
        yield ("log", f"Connecting to Ollama local server at {ollama_url} with model {model_name}...")
        try:
            content = call_ollama(ollama_url, model_name, system_instruction, user_prompt)
            data = extract_json_content(content)
            normalized_data = normalize_ollama_response(data)
            yield ("result", normalized_data)
        except Exception as e:
            yield ("error", f"Ollama execution failed: {str(e)}")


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
    provider = request.form.get("provider", "gemini")
    api_key = request.form.get("api_key")
    ollama_url = request.form.get("ollama_url", "http://localhost:11434/api/generate")
    model = request.form.get("model") or request.form.get("ollama_model")
    job_description = request.form.get("job_description")
    template_name = request.form.get("template", "minimalist")
    accent_color = request.form.get("accent_color", "blue")
    custom_instructions = request.form.get("custom_instructions", "")
    
    if provider in ["gemini", "openai", "anthropic", "groq", "deepseek"] and not api_key:
        return jsonify({"error": f"{provider.capitalize()} API Key is required."}), 400
    if provider == "ollama" and not model:
        return jsonify({"error": "Ollama Model Name is required."}), 400
    if not job_description:
        return jsonify({"error": "Job description is required."}), 400
    if "resume" not in request.files:
        return jsonify({"error": "Resume file is required."}), 400
        
    resume_file = request.files["resume"]
    if resume_file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    temp_dir = tempfile.gettempdir()
    temp_pdf_path = os.path.join(temp_dir, f"upload_{uuid.uuid4().hex}.pdf")
    resume_file.save(temp_pdf_path)

    def generate_events():
        try:
            yield json.dumps({"type": "log", "message": "Reading PDF structure using MarkItDown..."}) + "\n"
            md_converter = MarkItDown()
            extracted_md = md_converter.convert(temp_pdf_path).text_content
            
            system_instruction = (
                "You are an expert executive recruiter and top-tier ATS compliance optimization system. "
                "Your task is to adapt the provided candidate resume to align closely with the target Job Description. "
                "CRITICAL RULES:\n"
                "1. Do NOT invent new companies, work history dates, or academic qualifications. Keep existing ones completely intact.\n"
                "2. Surface, emphasize, and weave in matching technical and soft keywords from the job description into the professional summary and work experience bullets where logically applicable.\n"
                "3. Format the entire optimized resume structure using clean, standard Markdown syntax. Start directly with the candidate's name as H1 (# Name), followed by a contact info paragraph. "
                "Do not use markdown code block wrappers (e.g. ```markdown) in the response.\n"
                "4. Categorize all extracted skills or keywords into 'Hard Skills', 'Soft Skills', or 'Tools/Platforms'.\n"
                "5. Identify missing skills or requirements from the original resume compared to the job description. "
                "Group these gaps into 'critical_missing_skills' (high-impact requirements crucial for the job) and "
                "'nice_to_have_missing_skills' (secondary or preferred qualifications that are missing).\n"
                "6. Generate optimized LinkedIn profile recommendations: a compelling, keyword-rich Headline (up to 220 characters) "
                "and a professional, first-person 'About' summary section (3-4 paragraphs highlighting value proposition, key skills, and impact)."
            )
            
            if provider == "ollama":
                ollama_schema_instruction = (
                    "\nYOU MUST RETURN A JSON OBJECT WITH THE FOLLOWING EXACT STRUCTURE:\n"
                    "{\n"
                    '  "optimized_resume_markdown": "the full optimized resume in standard markdown format (start with H1 # Candidate Name)",\n'
                    '  "ats_score_before": 75,\n'
                    '  "ats_score_after": 95,\n'
                    '  "keyword_analysis": [\n'
                    "    {\n"
                    '      "keyword": "Python",\n'
                    '      "category": "Hard Skills",\n'
                    '      "found_before": true,\n'
                    '      "found_after": true,\n'
                    '      "importance": "High",\n'
                    '      "recommended_placement": "Skills Section"\n'
                    "    }\n"
                    "  ],\n"
                    '  "critical_missing_skills": ["Docker", "Kubernetes"],\n'
                    '  "nice_to_have_missing_skills": ["Jira"],\n'
                    '  "linkedin_optimization": {\n'
                    '    "headline": "Software Engineer | Python & Cloud Expert",\n'
                    '    "about": "Accomplished developer with..."\n'
                    "  },\n"
                    '  "improvement_summary": "Optimized bullet points to highlight cloud and containerization skills."\n'
                    "}\n"
                    "Ensure all JSON values are valid strings, numbers, arrays, or objects. Do not include any text before or after the JSON object."
                )
                system_instruction += ollama_schema_instruction
            
            if custom_instructions:
                system_instruction += f"\nUSER ADJUSTMENTS:\n{custom_instructions}\n"

            user_prompt = f"""
            TARGET JOB DESCRIPTION:
            {job_description}

            ORIGINAL RESUME DATA (MARKDOWN):
            {extracted_md}
            """
            
            yield json.dumps({"type": "log", "message": f"Running {provider.capitalize()} optimization model..."}) + "\n"
            
            result_data = None
            for event_type, val in run_llm_optimization(provider, api_key, model, ollama_url, system_instruction, user_prompt):
                if event_type == "log":
                    yield json.dumps({"type": "log", "message": val}) + "\n"
                elif event_type == "error":
                    yield json.dumps({"type": "error", "message": val}) + "\n"
                    return
                elif event_type == "result":
                    result_data = val
                    
            if not result_data:
                yield json.dumps({"type": "error", "message": "Failed during optimization: No result returned."}) + "\n"
                return
                
            yield json.dumps({"type": "log", "message": "Formatting layout and preparing PDF compilation..."}) + "\n"
            optimized_md = result_data.get("optimized_resume_markdown", "")
            resume_html_body = markdown.markdown(optimized_md)
            
            template_file = TEMPLATES_DIR / f"{template_name}.html"
            if not template_file.exists():
                template_file = TEMPLATES_DIR / "minimalist.html"
                
            with open(template_file, "r", encoding="utf-8") as f:
                template_html = f.read()
                
            colors = COLOR_MAP.get(accent_color.lower(), COLOR_MAP["blue"])
            template_html = template_html.replace("{{ PRIMARY_COLOR }}", colors["primary"])
            template_html = template_html.replace("{{ ACCENT_COLOR }}", colors["accent"])
            
            full_html = template_html.replace("{{ RESUME_CONTENT }}", resume_html_body)
            
            file_id = uuid.uuid4().hex
            pdf_filename = f"Optimized_Resume_{file_id}.pdf"
            md_filename = f"Optimized_Resume_{file_id}.md"
            
            pdf_path = OUTPUTS_DIR / pdf_filename
            md_path = OUTPUTS_DIR / md_filename
            
            convert_html_to_pdf(full_html, str(pdf_path))
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(optimized_md)
                
            yield json.dumps({"type": "log", "message": "Process complete."}) + "\n"
            
            payload = {
                "ats_score_before": result_data.get("ats_score_before", 0),
                "ats_score_after": result_data.get("ats_score_after", 0),
                "keyword_analysis": result_data.get("keyword_analysis", []),
                "critical_missing_skills": result_data.get("critical_missing_skills", []),
                "nice_to_have_missing_skills": result_data.get("nice_to_have_missing_skills", []),
                "linkedin_optimization": result_data.get("linkedin_optimization", {}),
                "improvement_summary": result_data.get("improvement_summary", ""),
                "optimized_resume_markdown": optimized_md,
                "original_resume_markdown": extracted_md,
                "pdf_download_url": f"/download/pdf/{pdf_filename}",
                "md_download_url": f"/download/md/{md_filename}"
            }
            yield json.dumps({"type": "result", "data": payload}) + "\n"
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            yield json.dumps({"type": "error", "message": f"Failed during pipeline execution: {str(e)}"}) + "\n"
        finally:
            if os.path.exists(temp_pdf_path):
                try:
                    os.remove(temp_pdf_path)
                except Exception:
                    pass

    return Response(generate_events(), mimetype='application/x-ndjson')

@app.route("/refine", methods=["POST"])
def refine():
    provider = request.form.get("provider", "gemini")
    api_key = request.form.get("api_key")
    ollama_url = request.form.get("ollama_url", "http://localhost:11434/api/generate")
    model = request.form.get("model") or request.form.get("ollama_model")
    job_description = request.form.get("job_description")
    previous_resume = request.form.get("previous_resume")
    refinement_instructions = request.form.get("refinement_instructions")
    template_name = request.form.get("template", "minimalist")
    accent_color = request.form.get("accent_color", "blue")
    
    if provider in ["gemini", "openai", "anthropic", "groq", "deepseek"] and not api_key:
        return jsonify({"error": f"{provider.capitalize()} API Key is required."}), 400
    if provider == "ollama" and not model:
        return jsonify({"error": "Ollama Model Name is required."}), 400
    if not job_description:
        return jsonify({"error": "Job description is required."}), 400
    if not previous_resume:
        return jsonify({"error": "Previous resume content is required."}), 400
    if not refinement_instructions:
        return jsonify({"error": "Refinement instructions are required."}), 400
        
    def generate_events():
        try:
            yield json.dumps({"type": "log", "message": "Initiating Refinement Pipeline..."}) + "\n"
            
            system_instruction = (
                "You are an expert executive recruiter and top-tier ATS compliance optimization system. "
                "Your task is to refine the previously optimized resume to address the user's specific feedback/refinement request "
                "while maintaining alignment with the target Job Description.\n"
                "CRITICAL RULES:\n"
                "1. Do NOT invent new companies, work history dates, or academic qualifications. Keep existing ones completely intact.\n"
                "2. Surface, emphasize, and weave in matching technical and soft keywords from the job description into the professional summary and work experience bullets where logically applicable.\n"
                "3. Format the entire optimized resume structure using clean, standard Markdown syntax. Start directly with the candidate's name as H1 (# Name), followed by a contact info paragraph. "
                "Do not use markdown code block wrappers (e.g. ```markdown) in the response.\n"
                "4. Categorize all extracted skills or keywords into 'Hard Skills', 'Soft Skills', or 'Tools/Platforms'.\n"
                "5. Identify missing skills or requirements from the original resume compared to the job description. "
                "Group these gaps into 'critical_missing_skills' (high-impact requirements crucial for the job) and "
                "'nice_to_have_missing_skills' (secondary or preferred qualifications that are missing).\n"
                "6. Generate optimized LinkedIn profile recommendations: a compelling, keyword-rich Headline (up to 220 characters) "
                "and a professional, first-person 'About' summary section (3-4 paragraphs highlighting value proposition, key skills, and impact).\n"
                "7. Apply the user's specific refinement feedback to improve the resume."
            )
            
            if provider == "ollama":
                ollama_schema_instruction = (
                    "\nYOU MUST RETURN A JSON OBJECT WITH THE FOLLOWING EXACT STRUCTURE:\n"
                    "{\n"
                    '  "optimized_resume_markdown": "the full optimized resume in standard markdown format (start with H1 # Candidate Name)",\n'
                    '  "ats_score_before": 75,\n'
                    '  "ats_score_after": 95,\n'
                    '  "keyword_analysis": [\n'
                    "    {\n"
                    '      "keyword": "Python",\n'
                    '      "category": "Hard Skills",\n'
                    '      "found_before": true,\n'
                    '      "found_after": true,\n'
                    '      "importance": "High",\n'
                    '      "recommended_placement": "Skills Section"\n'
                    "    }\n"
                    "  ],\n"
                    '  "critical_missing_skills": ["Docker", "Kubernetes"],\n'
                    '  "nice_to_have_missing_skills": ["Jira"],\n'
                    '  "linkedin_optimization": {\n'
                    '    "headline": "Software Engineer | Python & Cloud Expert",\n'
                    '    "about": "Accomplished developer with..."\n'
                    "  },\n"
                    '  "improvement_summary": "Optimized bullet points to highlight cloud and containerization skills."\n'
                    "}\n"
                    "Ensure all JSON values are valid strings, numbers, arrays, or objects. Do not include any text before or after the JSON object."
                )
                system_instruction += ollama_schema_instruction
            
            user_prompt = f"""
            TARGET JOB DESCRIPTION:
            {job_description}

            PREVIOUSLY OPTIMIZED RESUME (MARKDOWN):
            {previous_resume}

            USER REFINEMENT INSTRUCTIONS:
            {refinement_instructions}
            """
            
            yield json.dumps({"type": "log", "message": f"Sending refinement request to {provider.capitalize()}..."}) + "\n"
            
            result_data = None
            for event_type, val in run_llm_optimization(provider, api_key, model, ollama_url, system_instruction, user_prompt):
                if event_type == "log":
                    yield json.dumps({"type": "log", "message": val}) + "\n"
                elif event_type == "error":
                    yield json.dumps({"type": "error", "message": val}) + "\n"
                    return
                elif event_type == "result":
                    result_data = val
            
            if not result_data:
                yield json.dumps({"type": "error", "message": "Failed to refine resume: No result returned."}) + "\n"
                return
                
            yield json.dumps({"type": "log", "message": "Formatting refined layout and preparing PDF compilation..."}) + "\n"
            optimized_md = result_data.get("optimized_resume_markdown", "")
            
            resume_html_body = markdown.markdown(optimized_md)
            template_file = TEMPLATES_DIR / f"{template_name}.html"
            if not template_file.exists():
                template_file = TEMPLATES_DIR / "minimalist.html"
                
            with open(template_file, "r", encoding="utf-8") as f:
                template_html = f.read()
                
            colors = COLOR_MAP.get(accent_color.lower(), COLOR_MAP["blue"])
            template_html = template_html.replace("{{ PRIMARY_COLOR }}", colors["primary"])
            template_html = template_html.replace("{{ ACCENT_COLOR }}", colors["accent"])
            
            full_html = template_html.replace("{{ RESUME_CONTENT }}", resume_html_body)
            
            file_id = uuid.uuid4().hex
            pdf_filename = f"Optimized_Resume_{file_id}.pdf"
            md_filename = f"Optimized_Resume_{file_id}.md"
            
            pdf_path = OUTPUTS_DIR / pdf_filename
            md_path = OUTPUTS_DIR / md_filename
            
            convert_html_to_pdf(full_html, str(pdf_path))
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(optimized_md)
                
            yield json.dumps({"type": "log", "message": "Finished refinement pipeline! Outputting updated dashboard..."}) + "\n"
            
            payload = {
                "ats_score_before": result_data.get("ats_score_before", 0),
                "ats_score_after": result_data.get("ats_score_after", 0),
                "keyword_analysis": result_data.get("keyword_analysis", []),
                "critical_missing_skills": result_data.get("critical_missing_skills", []),
                "nice_to_have_missing_skills": result_data.get("nice_to_have_missing_skills", []),
                "linkedin_optimization": result_data.get("linkedin_optimization", {}),
                "improvement_summary": result_data.get("improvement_summary", ""),
                "optimized_resume_markdown": optimized_md,
                "pdf_download_url": f"/download/pdf/{pdf_filename}",
                "md_download_url": f"/download/md/{md_filename}"
            }
            yield json.dumps({"type": "result", "data": payload}) + "\n"
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            yield json.dumps({"type": "error", "message": f"Failed during refinement: {str(e)}"}) + "\n"
            
    return Response(generate_events(), mimetype='application/x-ndjson')


@app.route("/render", methods=["POST"])
def render_markdown():
    edited_md = request.form.get("markdown")
    template_name = request.form.get("template", "minimalist")
    accent_color = request.form.get("accent_color", "blue")
    
    if not edited_md:
        return jsonify({"error": "Markdown content is required."}), 400
        
    try:
        resume_html_body = markdown.markdown(edited_md)
        
        template_file = TEMPLATES_DIR / f"{template_name}.html"
        if not template_file.exists():
            template_file = TEMPLATES_DIR / "minimalist.html"
            
        with open(template_file, "r", encoding="utf-8") as f:
            template_html = f.read()
            
        colors = COLOR_MAP.get(accent_color.lower(), COLOR_MAP["blue"])
        template_html = template_html.replace("{{ PRIMARY_COLOR }}", colors["primary"])
        template_html = template_html.replace("{{ ACCENT_COLOR }}", colors["accent"])
        
        full_html = template_html.replace("{{ RESUME_CONTENT }}", resume_html_body)
        
        file_id = uuid.uuid4().hex
        pdf_filename = f"Optimized_Resume_{file_id}.pdf"
        md_filename = f"Optimized_Resume_{file_id}.md"
        
        pdf_path = OUTPUTS_DIR / pdf_filename
        md_path = OUTPUTS_DIR / md_filename
        
        convert_html_to_pdf(full_html, str(pdf_path))
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(edited_md)
            
        return jsonify({
            "pdf_download_url": f"/download/pdf/{pdf_filename}",
            "md_download_url": f"/download/md/{md_filename}",
            "optimized_resume_markdown": edited_md
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to render: {str(e)}"}), 500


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
    host = os.environ.get("HOST", "127.0.0.1")
    port_env = os.environ.get("PORT")
    if port_env:
        port = int(port_env)
    else:
        port = find_free_port(5050)
    
    print("=========================================================")
    print(f" Starting ATS Resume Optimizer Server at http://{host}:{port}/")
    print("=========================================================")
    
    # Only open browser if we are running locally and not in Docker
    if host == "127.0.0.1" and not os.environ.get("DOCKER_ENV"):
        Timer(1.5, open_browser, args=[port]).start()
        
    app.run(host=host, port=port, debug=False)

