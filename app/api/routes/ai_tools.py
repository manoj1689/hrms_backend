from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from typing import Any
from app.models.user import User
from app.api.deps import get_current_user
from app.db.deps import get_db
from app.api.mongoDb.jd_parser import process_jd
from app.api.mongoDb.resume_embeddings import save_resume_with_embeddings_from_text, update_resume_candidate_id
from app.services.ai_service import extract_text_with_pymupdf, clean_extracted_text, extract_resume_data
from app.services.candidate_service import create_or_update_candidate_from_parsed_data
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/upload-resume", response_model=Any)
async def upload_resume_and_create_candidate(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload resume PDF, extract data using AI, and create candidate"""
    try:
        # Validate file type
        if not file.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

        # Read PDF file
        pdf_bytes = await file.read()

        # Extract text from PDF
        logger.info(f"Extracting text from resume: {file.filename}")
        raw_text = extract_text_with_pymupdf(pdf_bytes)
        cleaned_text = clean_extracted_text(raw_text)

        if not cleaned_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract text from PDF")

        # Extract structured data using AI
        logger.info("Parsing resume data with AI")
        parsed_data, token_usage = extract_resume_data(cleaned_text)

        warnings = []
        resume_id = None
        embedding_usage = None
        mongo_error = None

        # Step 1: Save resume to MongoDB with embeddings (first)
        try:
            logger.info(f"Saving resume to MongoDB for email: {parsed_data.email}")
            resume_id, embedding_usage = save_resume_with_embeddings_from_text(
                filename=file.filename,
                resume_text=cleaned_text,
                user_id=str(current_user.id),
                email=parsed_data.email,
            )
            logger.info(f"Resume saved to MongoDB with ID: {resume_id}")
            if embedding_usage and embedding_usage.get("was_replaced"):
                warnings.append(f"Replaced existing resume embeddings for {parsed_data.email}")
        except Exception as e:
            mongo_error = str(e)
            logger.error(f"Failed to save resume to MongoDB: {mongo_error}", exc_info=True)
            warnings.append(f"MongoDB save failed: {mongo_error}")

        # Step 2: Create/update candidate in PostgreSQL
        logger.info("Creating candidate in database")
        success, message, candidate_dict = await create_or_update_candidate_from_parsed_data(
            parsed_data=parsed_data,
            current_user=current_user,
            db=db,
            resume_name=file.filename
        )

        if not success:
            raise HTTPException(status_code=400, detail=message)

        is_duplicate = candidate_dict.get("is_new") is False
        candidate_id = candidate_dict.get("candidate_id")

        # Step 3: Update MongoDB chunks with actual candidate_id
        if candidate_id and not mongo_error:
            try:
                update_resume_candidate_id(parsed_data.email, str(candidate_id))
                candidate_dict["resume_id"] = resume_id
            except Exception as e:
                logger.error(f"Failed to update MongoDB candidate_id: {e}", exc_info=True)
                warnings.append(f"MongoDB candidate_id update failed: {str(e)}")

        if is_duplicate:
            warnings.append(f"Duplicate email: candidate '{candidate_dict.get('email')}' already existed and was updated")

        # Combine all costs
        total_cost = token_usage["total_cost_usd"]
        if embedding_usage:
            total_cost += embedding_usage["total_cost_usd"]

        return {
            "status": "success",
            "message": message,
            "warnings": warnings if warnings else None,
            "candidate_data": candidate_dict,
            "extracted_data": {
                "first_name": parsed_data.first_name,
                "last_name": parsed_data.last_name,
                "email": parsed_data.email,
                "phone": parsed_data.phone,
                "current_location": parsed_data.current_location,
                "qualification": parsed_data.qualification,
                "current_employer": parsed_data.current_employer,
                "current_designation": parsed_data.current_designation,
                "total_exp_years": parsed_data.total_exp_years,
                "total_exp_months": parsed_data.total_exp_months,
                "skills": parsed_data.skills,
            },
            "token_usage": {
                "extraction": token_usage,
                "embedding": embedding_usage,
                "total_cost_usd": round(total_cost, 6),
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing resume: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing resume: {str(e)}")


@router.get("/match/{requirement_id}", response_model=Any)
async def get_matched_candidates(
    requirement_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get candidates matched to a specific requirement using JD embeddings"""
    from app.models.requirement import Requirement
    from app.models.enums import UserRole

    # Query requirement
    query = db.query(Requirement).filter(Requirement.id == requirement_id)

    # Apply tenant filter
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(Requirement.tenant_id == current_user.tenant_id)

    requirement = query.first()
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement not found")

    # Build JD text from requirement
    jd_text = (
        f"Job Title: {requirement.title}\n"
        f"Skills: {', '.join(requirement.skills or [])}\n"
        f"Experience: {requirement.min_exp} - {requirement.max_exp} years\n"
        f"Description: {requirement.description}\n"
    )

    # Prepare requirement data for hybrid scoring
    requirement_data = {
        "title": requirement.title,
        "skills": requirement.skills or [],
        "min_exp": requirement.min_exp,
        "max_exp": requirement.max_exp,
        "location": None,  # Add location if available in your Requirement model
        "description": requirement.description
    }

    # ✅ Process JD with hybrid multi-weight scoring
    match_results = process_jd(
        jd_text=jd_text,
        user_id=str(current_user.id),
        requirement_data=requirement_data,
        db=db,
        score_threshold=0.3  # 30% threshold to show more matches
    )

    # ✅ Handle empty or error case
    if "error" in match_results:
        raise HTTPException(status_code=404, detail=match_results["error"])

    if not match_results.get("results"):
        raise HTTPException(status_code=404, detail="No matched resumes found.")

    # Results are already sorted by overall_score (hybrid score)
    sorted_resumes = match_results["results"]

    # Paginate
    return {
        "results": sorted_resumes[skip : skip + limit],
        "summary": match_results["summary"],
        "pagination": {
            "skip": skip,
            "limit": limit,
            "total": len(sorted_resumes)
        }
    }



   
