"""
Hybrid Multi-Weight Candidate Scoring System

Combines semantic similarity with structured scoring for explainable,
business-friendly candidate-job matching.

Scoring Weights (Total = 100%):
- Skills Match:        40%
- Experience Match:    25%
- Semantic Match:      25%
- Location Match:      10%
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from langchain_openai import OpenAIEmbeddings
from app.core.config import settings


def calculate_skills_match(
    candidate_skills: List[str],
    required_skills: List[str],
    embeddings: Optional[OpenAIEmbeddings] = None
) -> Tuple[float, Dict]:
    """
    Calculate skills match score using semantic similarity for fuzzy matching.

    Args:
        candidate_skills: List of skills from candidate
        required_skills: List of required skills from job
        embeddings: OpenAI embeddings model for semantic matching

    Returns:
        Tuple of (score out of 40, details dict)
    """
    if not required_skills:
        return 40.0, {"matched_skills": [], "missing_skills": [], "match_rate": 1.0}

    if not candidate_skills:
        return 0.0, {"matched_skills": [], "missing_skills": required_skills, "match_rate": 0.0}

    # Normalize skills to lowercase
    candidate_skills_lower = [s.lower().strip() for s in candidate_skills]
    required_skills_lower = [s.lower().strip() for s in required_skills]

    matched_skills = []
    missing_skills = []

    # If embeddings provided, use semantic similarity
    if embeddings:
        try:
            # Get embeddings for all skills
            candidate_embeddings = embeddings.embed_documents(candidate_skills_lower)
            required_embeddings = embeddings.embed_documents(required_skills_lower)

            # For each required skill, find best match in candidate skills
            for idx, req_skill in enumerate(required_skills_lower):
                req_embedding = required_embeddings[idx]
                best_similarity = 0.0
                best_match = None

                for c_idx, cand_skill in enumerate(candidate_skills_lower):
                    cand_embedding = candidate_embeddings[c_idx]
                    # Cosine similarity
                    similarity = np.dot(req_embedding, cand_embedding) / (
                        np.linalg.norm(req_embedding) * np.linalg.norm(cand_embedding)
                    )

                    # Consider it a match if similarity > 0.6 (60%)
                    # Lowered from 0.8 to catch variations like "Agile" vs "Agile Methodologies"
                    if similarity > 0.6 and similarity > best_similarity:
                        best_similarity = similarity
                        best_match = candidate_skills[c_idx]  # Original case

                if best_match:
                    matched_skills.append(f"{required_skills[idx]} → {best_match}")
                else:
                    missing_skills.append(required_skills[idx])

        except Exception as e:
            print(f"⚠️ Semantic skills matching failed, falling back to exact match: {e}")
            # Fall back to exact matching
            for req_skill in required_skills_lower:
                if req_skill in candidate_skills_lower:
                    matched_skills.append(req_skill)
                else:
                    missing_skills.append(req_skill)
    else:
        # Exact matching
        for req_skill in required_skills_lower:
            if req_skill in candidate_skills_lower:
                matched_skills.append(req_skill)
            else:
                missing_skills.append(req_skill)

    # Calculate score
    match_rate = len(matched_skills) / len(required_skills) if required_skills else 0
    score = match_rate * 40.0

    details = {
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_rate": round(match_rate, 2),
        "total_required": len(required_skills),
        "total_matched": len(matched_skills)
    }

    return round(score, 2), details


def calculate_experience_match(
    candidate_exp: Optional[float],
    min_exp: Optional[int],
    max_exp: Optional[int]
) -> Tuple[float, Dict]:
    """
    Calculate experience match score with penalties for under/over qualified.

    Args:
        candidate_exp: Years of experience (float)
        min_exp: Minimum required experience
        max_exp: Maximum required experience

    Returns:
        Tuple of (score out of 25, details dict)
    """
    if min_exp is None and max_exp is None:
        return 25.0, {"status": "not_specified", "penalty": 0}

    if candidate_exp is None:
        return 12.5, {"status": "unknown", "penalty": 12.5}

    # Set defaults if only one bound specified
    if min_exp is None:
        min_exp = 0
    if max_exp is None:
        max_exp = min_exp + 10  # Reasonable upper bound

    # Perfect match
    if min_exp <= candidate_exp <= max_exp:
        return 25.0, {"status": "perfect_match", "penalty": 0}

    # Underqualified
    if candidate_exp < min_exp:
        gap = min_exp - candidate_exp
        penalty = min(gap * 5, 25)  # 5 points penalty per year, max 25
        score = max(0, 25 - penalty)
        return round(score, 2), {
            "status": "underqualified",
            "gap_years": gap,
            "penalty": round(penalty, 2)
        }

    # Overqualified
    if candidate_exp > max_exp:
        gap = candidate_exp - max_exp
        penalty = min(gap * 2, 10)  # 2 points penalty per year, max 10
        score = max(15, 25 - penalty)  # Minimum 15 points for overqualified
        return round(score, 2), {
            "status": "overqualified",
            "gap_years": gap,
            "penalty": round(penalty, 2)
        }

    return 25.0, {"status": "match", "penalty": 0}


def calculate_location_match(
    candidate_location: Optional[str],
    required_location: Optional[str]
) -> Tuple[float, Dict]:
    """
    Calculate location match score.

    Args:
        candidate_location: Candidate's location
        required_location: Required location

    Returns:
        Tuple of (score out of 10, details dict)
    """
    if not required_location:
        return 10.0, {"status": "not_specified"}

    if not candidate_location:
        return 5.0, {"status": "unknown"}

    cand_loc = candidate_location.lower().strip()
    req_loc = required_location.lower().strip()

    # Exact match
    if cand_loc == req_loc:
        return 10.0, {"status": "exact_match"}

    # Check for city match (if format is "City, State" or "City, Country")
    cand_parts = [p.strip() for p in cand_loc.split(',')]
    req_parts = [p.strip() for p in req_loc.split(',')]

    # City match
    if cand_parts[0] == req_parts[0]:
        return 10.0, {"status": "city_match"}

    # State/Region match (if both have multiple parts)
    if len(cand_parts) > 1 and len(req_parts) > 1:
        if cand_parts[1] == req_parts[1]:
            return 6.0, {"status": "region_match"}

    # Check for remote keywords
    remote_keywords = ['remote', 'wfh', 'work from home', 'anywhere']
    if any(keyword in req_loc for keyword in remote_keywords):
        return 10.0, {"status": "remote_ok"}

    # No match
    return 0.0, {"status": "no_match"}


def calculate_hybrid_score(
    candidate_data: Dict,
    requirement_data: Dict,
    semantic_score: float,
    embeddings: Optional[OpenAIEmbeddings] = None
) -> Dict:
    """
    Calculate hybrid score combining semantic similarity with structured scoring.

    Weights:
    - Skills: 40%
    - Experience: 25%
    - Semantic: 25%
    - Location: 10%

    Args:
        candidate_data: Dict with candidate info (skills, experience, location, etc.)
        requirement_data: Dict with requirement info
        semantic_score: Semantic similarity score (0-1 scale)
        embeddings: OpenAI embeddings for skills matching

    Returns:
        Dict with overall score and breakdown
    """
    # Extract data
    candidate_skills = candidate_data.get("skills", [])
    candidate_exp = candidate_data.get("experience_years")
    candidate_location = candidate_data.get("location")

    required_skills = requirement_data.get("skills", [])
    min_exp = requirement_data.get("min_exp")
    max_exp = requirement_data.get("max_exp")
    required_location = requirement_data.get("location")

    # Calculate individual scores
    skills_score, skills_details = calculate_skills_match(
        candidate_skills, required_skills, embeddings
    )

    exp_score, exp_details = calculate_experience_match(
        candidate_exp, min_exp, max_exp
    )

    location_score, location_details = calculate_location_match(
        candidate_location, required_location
    )

    # Semantic score (convert from 0-1 to 0-25)
    semantic_score_points = semantic_score * 25.0

    # Calculate overall score
    overall_score = skills_score + exp_score + semantic_score_points + location_score

    # Determine match category
    if overall_score >= 90:
        category = "Excellent Match"
    elif overall_score >= 75:
        category = "Good Match"
    elif overall_score >= 60:
        category = "Fair Match"
    elif overall_score >= 40:
        category = "Weak Match"
    else:
        category = "Poor Match"

    return {
        "overall_score": round(overall_score, 2),
        "category": category,
        "breakdown": {
            "skills": {
                "score": skills_score,
                "max": 40,
                "weight": "40%",
                "details": skills_details
            },
            "experience": {
                "score": exp_score,
                "max": 25,
                "weight": "25%",
                "details": exp_details
            },
            "semantic_similarity": {
                "score": round(semantic_score_points, 2),
                "max": 25,
                "weight": "25%",
                "raw_similarity": round(semantic_score, 4)
            },
            "location": {
                "score": location_score,
                "max": 10,
                "weight": "10%",
                "details": location_details
            }
        }
    }
