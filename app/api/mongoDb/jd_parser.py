import numpy as np
import re
from typing import Dict, List, Optional
from collections import defaultdict

from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.mongodb import get_resumes_collection
from app.api.mongoDb.resume_embeddings import get_vector_store, get_embeddings_model
from app.api.mongoDb.candidate_scorer import calculate_hybrid_score

def categorize_jd(jd_text: str) -> Dict[str, str]:
    """
    Basic categorization of Job Description text.
    You can enhance this later using NLP keyword matching or regex.
    """
    categories = {
        "skills": "",
        "experience": "",
        "education": "",
        "responsibilities": "",
        "summary": ""
    }

    lines = jd_text.split("\n")
    current_category = "summary"

    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        line_lower = line_strip.lower()

        if "responsibilit" in line_lower:
            current_category = "responsibilities"
        elif "skill" in line_lower:
            current_category = "skills"
        elif "experience" in line_lower:
            current_category = "experience"
        elif "education" in line_lower:
            current_category = "education"

        categories[current_category] += " " + line_strip

    return categories


def chunk_jd_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[str]:
    """
    Chunk text using LangChain's RecursiveCharacterTextSplitter.
    """
    if not text or not text.strip():
        return []

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", " ", ""]
    )

    chunks = text_splitter.split_text(text)
    return chunks


def process_jd(
    jd_text: str,
    user_id: str,
    requirement_data: Optional[Dict] = None,
    db: Optional[Session] = None,
    top_k: int = 50,
    score_threshold: float = 0.4
):
    """
    HYBRID Multi-Weight Candidate Matching System

    Combines semantic vector search with structured multi-weight scoring for
    explainable, business-friendly candidate-job matching.

    Scoring Weights (Total = 100%):
    - Skills Match:        40%
    - Experience Match:    25%
    - Semantic Match:      25%
    - Location Match:      10%

    Args:
        jd_text: Job description text
        user_id: User ID to filter resumes
        requirement_data: Dict with requirement details (skills, min_exp, max_exp, location)
        db: Database session for fetching candidate data
        top_k: Number of top matches to retrieve per category
        score_threshold: Minimum hybrid score (0-1 scale, default 0.4 = 40%)

    Returns:
        Dictionary with matched results and detailed score breakdowns
    """
    vector_store = get_vector_store()
    embeddings = get_embeddings_model()

    # 1️⃣ Categorize JD text
    categories = categorize_jd(jd_text)

    # 2️⃣ Collect semantic matches by candidate
    candidate_semantic_scores = defaultdict(lambda: {
        "candidateId": "",
        "filename": "",
        "name": "Unknown",
        "email": "Not Provided",
        "scores": []
    })

    # 3️⃣ Perform semantic vector search for each category
    for category, cat_text in categories.items():
        if not cat_text or not cat_text.strip():
            continue

        cat_chunks = chunk_jd_text(cat_text, chunk_size=1000, chunk_overlap=200)

        for chunk in cat_chunks:
            if not chunk.strip():
                continue

            try:
                results = vector_store.similarity_search_with_score(
                    query=chunk,
                    k=top_k,
                    pre_filter={"userId": user_id}
                )

                for doc, score in results:
                    metadata = doc.metadata
                    candidate_id = metadata.get("candidateId", "")

                    if not candidate_id:
                        continue

                    # Convert distance to similarity (0-1)
                    similarity = 1 / (1 + score) if score >= 0 else 0

                    candidate_semantic_scores[candidate_id]["candidateId"] = candidate_id
                    candidate_semantic_scores[candidate_id]["filename"] = metadata.get("filename", "")
                    candidate_semantic_scores[candidate_id]["name"] = metadata.get("name", "Unknown")
                    candidate_semantic_scores[candidate_id]["email"] = metadata.get("email", "Not Provided")
                    candidate_semantic_scores[candidate_id]["scores"].append(similarity)

            except Exception as e:
                print(f"⚠️ Error searching category '{category}': {e}")
                continue

    # 4️⃣ Fetch candidate structured data and apply hybrid scoring
    all_results = []

    for candidate_id, semantic_data in candidate_semantic_scores.items():
        if not semantic_data["scores"]:
            continue

        # Calculate average semantic similarity
        avg_semantic_similarity = float(np.mean(semantic_data["scores"]))

        # Fetch candidate structured data from database
        candidate_structured_data = {}
        if db:
            try:
                from app.models.candidate import Candidate
                candidate = db.query(Candidate).filter(Candidate.id == int(candidate_id)).first()
                if candidate:
                    # Calculate total experience in years (including months as decimal)
                    exp_years = (candidate.total_exp_years or 0)
                    exp_months = (candidate.total_exp_months or 0)
                    total_exp = exp_years + (exp_months / 12)

                    candidate_structured_data = {
                        "skills": candidate.skills or [],
                        "experience_years": total_exp if total_exp > 0 else None,
                        "location": candidate.current_location,
                        "education": candidate.qualification
                    }
            except Exception as e:
                print(f"⚠️ Error fetching candidate {candidate_id}: {e}")

        # Apply hybrid scoring
        hybrid_result = calculate_hybrid_score(
            candidate_data=candidate_structured_data,
            requirement_data=requirement_data or {},
            semantic_score=avg_semantic_similarity,
            embeddings=embeddings
        )

        # Only include if above threshold (convert 0-100 to 0-1 for comparison)
        if hybrid_result["overall_score"] / 100 >= score_threshold:
            all_results.append({
                "candidate_id": candidate_id,
                "filename": semantic_data["filename"],
                "name": semantic_data["name"],
                "email": semantic_data["email"],
                "overall_score": hybrid_result["overall_score"],
                "category": hybrid_result["category"],
                "breakdown": hybrid_result["breakdown"],
                # Keep semantic score for reference
                "semantic_similarity": round(avg_semantic_similarity, 4)
            })

    # 5️⃣ Keep only highest-score resume per email
    unique_results = {}
    for res in all_results:
        email = res["email"].lower().strip()
        if email == "not provided" or not email:
            email = res["candidate_id"]

        if (
            email not in unique_results
            or res["overall_score"] > unique_results[email]["overall_score"]
        ):
            unique_results[email] = res

    # 6️⃣ Sort by overall hybrid score (descending)
    final_results = sorted(
        unique_results.values(),
        key=lambda x: x["overall_score"],
        reverse=True
    )

    return {
        "results": final_results,
        "summary": {
            "total_matches": len(all_results),
            "unique_candidates": len(final_results),
            "score_threshold": score_threshold * 100,
            "top_k_per_category": top_k,
            "scoring_method": "hybrid_multi_weight",
            "weights": {
                "skills": "40%",
                "experience": "25%",
                "semantic": "25%",
                "location": "10%"
            }
        }
    }
