from datetime import datetime
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
import openai
from pydantic import BaseModel, Field, ValidationError
from typing import List, Dict, Any, Optional, Union
import json
import logging
import re
from sqlalchemy.orm import Session

# Resume parsing imports
import fitz  # PyMuPDF
import os
import tempfile
from pathlib import Path

# Local imports
from app.api.mongoDb.jd_parser import process_jd
from app.api.mongoDb.resume_embeddings import (
    get_resume_text_by_candidate_id,
    save_resume_with_embeddings,
    save_resume_with_embeddings_from_text,
    load_documents
)
from app.services.candidate_service import create_or_update_candidate_from_parsed_data
from app.core.config import settings
from app.db.deps import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.ai import (
    ParsedResumeData,
    CandidatePreviewResponse,
)

router = APIRouter()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_openai_client():
    """Get OpenAI client instance (lazy initialization)"""
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is not set in environment variables")
    return openai.OpenAI(api_key=settings.openai_api_key)

def clean_extracted_text(text: str) -> str:
    text = re.sub(r'\n{2,}', '\n\n', text).strip()
    return text

def extract_text_with_pymupdf(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    return "\n".join(page.get_text() for page in doc)


# Utility: extract structured data from a PDF using OpenAI
MODEL_PRICING_PER_1M_TOKENS = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4": {"input": 30.00, "output": 60.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
}


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> dict:
    """Calculate cost based on model and token usage"""
    pricing = MODEL_PRICING_PER_1M_TOKENS.get(model, MODEL_PRICING_PER_1M_TOKENS.get("gpt-4o-mini"))
    input_cost = (prompt_tokens / 1_000_000) * pricing["input"]
    output_cost = (completion_tokens / 1_000_000) * pricing["output"]
    return {
        "input_cost_usd": round(input_cost, 6),
        "output_cost_usd": round(output_cost, 6),
        "total_cost_usd": round(input_cost + output_cost, 6),
    }


def extract_resume_data(text: str) -> tuple[ParsedResumeData, dict]:
    prompt = f"""Extract information from the resume below and return a JSON object.

RESUME TEXT:
{text}

Extract these fields and return as JSON:

NAME & CONTACT:
- Extract full name, split into first_name and last_name
- Extract email, phone number
- Extract current location (city/country)

SKILLS (MOST IMPORTANT):
- Look for "Skills", "Technical Skills", "Core Skills" section
- Also look in job descriptions and project descriptions
- Extract EVERY skill mentioned (programming languages, tools, frameworks, technologies)
- Return as array: ["Python", "AWS", "Docker", "Kubernetes", "JavaScript"]

EDUCATION:
- qualification: Degree like "B.Tech", "MCA", "Bachelor of Engineering"
- specialization: Field like "Computer Science", "Information Technology"
- college: College/institution name
- university: University name
- year_passed: Graduation year

EXPERIENCE:
- current_employer: Most recent company name
- current_designation: Most recent job title
- total_exp_years: Add all job durations (calculate from dates)
- employment_type: "Full Time", "Part Time", or "Contract"

CERTIFICATIONS:
- Extract all certifications mentioned
- Return as array: ["AWS Certified", "Kubernetes Admin"]

LANGUAGES:
- Programming languages or spoken languages
- Return as array: ["English", "Hindi", "Python", "Java"]

Return JSON with this structure:
{{
  "name": "",
  "first_name": "",
  "last_name": "",
  "email": "",
  "phone": "",
  "alt_phone": "",
  "dob_day": "",
  "dob_month": "",
  "dob_year": "",
  "gender": "",
  "marital_status": "",
  "interested_position": "",
  "current_location": "",
  "permanent_location": "",
  "languages": [],
  "qualification": "",
  "specialization": "",
  "branch": "",
  "college": "",
  "university": "",
  "year_passed": "",
  "current_employer": "",
  "current_designation": "",
  "employment_type": "",
  "total_exp_years": 0,
  "total_exp_months": 0,
  "current_ctc": "",
  "expected_ctc": "",
  "notice_period": "",
  "skills": [],
  "certifications": [],
  "resume_url": "",
  "disabilities": "No"
}}"""
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert resume parser. Extract ALL information from resumes.\n"
                "\n"
                "SKILLS EXTRACTION (CRITICAL):\n"
                "- Search the ENTIRE resume for skills (not just skills section)\n"
                "- Look in: Skills section, Technical Skills, Core Competencies, job descriptions, project descriptions\n"
                "- Extract programming languages (Python, Java, JavaScript, etc.)\n"
                "- Extract frameworks (React, Angular, Django, Spring, etc.)\n"
                "- Extract tools (Git, Docker, Kubernetes, Jenkins, etc.)\n"
                "- Extract cloud platforms (AWS, Azure, GCP, etc.)\n"
                "- Extract databases (MySQL, MongoDB, PostgreSQL, etc.)\n"
                "- Return as array of strings\n"
                "\n"
                "OTHER FIELDS:\n"
                "- Extract name, email, phone from contact section\n"
                "- Extract education: degree type + specialization + college + year\n"
                "- Extract experience: company name + job title + calculate total years\n"
                "- Extract certifications and languages as arrays\n"
                "\n"
                "Return valid JSON only, no markdown."
            )
        },
        {"role": "user", "content": prompt}
    ]

    try:
        client = get_openai_client()
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            temperature=0.2,
            max_tokens=4000,
            response_format={"type": "json_object"}
        )
        content = response.choices[0].message.content.strip()

        # Capture token usage
        usage = response.usage
        prompt_tokens = usage.prompt_tokens
        completion_tokens = usage.completion_tokens
        total_tokens = usage.total_tokens
        cost = calculate_cost(settings.openai_model, prompt_tokens, completion_tokens)

        token_usage = {
            "model": settings.openai_model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            **cost,
        }

        logger.info(
            f"OpenAI Token Usage - Model: {settings.openai_model}, "
            f"Prompt: {prompt_tokens}, Completion: {completion_tokens}, "
            f"Total: {total_tokens}, Cost: ${cost['total_cost_usd']}"
        )

        # Log the raw response for debugging
        logger.info(f"OpenAI raw response (first 500 chars): {content[:500]}")

        # Strip ```json ... ``` wrappers if present
        content = re.sub(r"^```(json)?|```$", "", content.strip(), flags=re.MULTILINE).strip()

        parsed_data = json.loads(content)

        # Log what was parsed
        logger.info(f"Parsed fields - Name: {parsed_data.get('name')}, Email: {parsed_data.get('email')}, Skills count: {len(parsed_data.get('skills', []))}")
        logger.info(f"Extracted skills: {parsed_data.get('skills', [])}")
        logger.info(f"Extracted certifications: {parsed_data.get('certifications', [])}")
        logger.info(f"Extracted languages: {parsed_data.get('languages', [])}")
        logger.info(f"Education - Qualification: {parsed_data.get('qualification')}, Specialization: {parsed_data.get('specialization')}")
        logger.info(f"Experience - Employer: {parsed_data.get('current_employer')}, Designation: {parsed_data.get('current_designation')}, Years: {parsed_data.get('total_exp_years')}")

        parsed_data["isGuest"] = False
        return ParsedResumeData(**parsed_data), token_usage
    except Exception as e:
        logger.error("OpenAI API call failed", exc_info=True)
        raise HTTPException(status_code=500, detail=f"OpenAI API failed: {str(e)}")

