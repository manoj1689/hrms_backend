from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload
import logging

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.candidate import Candidate
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.candidate import CandidateCreate, CandidateOut, CandidateUpdate
from app.api.mongoDb.resume_embeddings import (
    save_resume_with_embeddings_from_text,
    delete_resumes_by_candidate_id
)
from app.services.candidate_service import generate_resume_text_from_candidate

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/", response_model=list[CandidateOut])
def list_candidates(
    q: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    interested_position: str | None = None,
    recruiter_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Candidate).options(joinedload(Candidate.recruiter))
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(Candidate.tenant_id == current_user.tenant_id)

    if first_name:
        query = query.filter(Candidate.first_name.ilike(f"%{first_name.strip()}%"))
    if last_name:
        query = query.filter(Candidate.last_name.ilike(f"%{last_name.strip()}%"))
    if email:
        query = query.filter(Candidate.email.ilike(f"%{email.strip()}%"))
    if phone:
        query = query.filter(Candidate.phone.ilike(f"%{phone.strip()}%"))
    if interested_position:
        query = query.filter(Candidate.interested_position.ilike(f"%{interested_position.strip()}%"))
    if recruiter_id:
        query = query.filter(Candidate.recruiter_id == recruiter_id)

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Candidate.first_name.ilike(term),
                Candidate.last_name.ilike(term),
                Candidate.email.ilike(term),
                Candidate.phone.ilike(term),
                Candidate.interested_position.ilike(term),
            )
        )
    return query.all()


@router.post("/", response_model=CandidateOut)
def create_candidate(
    payload: CandidateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create candidate manually from form data.
    Saves candidate to PostgreSQL and generates resume text chunks for MongoDB.
    """
    # Prepare candidate data
    data = payload.model_dump()
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        data["tenant_id"] = current_user.tenant_id

    # Create candidate in PostgreSQL
    candidate = Candidate(**data)
    db.add(candidate)
    db.commit()
    db.refresh(candidate)

    logger.info(f"Created candidate {candidate.id} in PostgreSQL")

    # Generate resume-like text from form data
    try:
        logger.info(f"Generating resume text for candidate {candidate.id}")
        resume_text = generate_resume_text_from_candidate(data)

        # Save to MongoDB with embeddings
        logger.info(f"Saving resume chunks to MongoDB for candidate {candidate.id}")
        resume_id = save_resume_with_embeddings_from_text(
            filename=f"manual_candidate_{candidate.id}.txt",
            resume_text=resume_text,
            user_id=str(current_user.id),
            candidate_id=str(candidate.id)
        )
        logger.info(f"Resume chunks saved to MongoDB with ID: {resume_id}")

    except ValueError as e:
        # Resume already exists (shouldn't happen for new candidate, but handle it)
        logger.warning(f"Resume already exists in MongoDB for candidate {candidate.id}: {str(e)}")
    except Exception as e:
        # Log error but don't fail the request - candidate is already created
        logger.error(f"Failed to save resume chunks to MongoDB for candidate {candidate.id}: {str(e)}", exc_info=True)

    return candidate


@router.get("/{candidate_id}", response_model=CandidateOut)
def get_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    candidate = db.query(Candidate).get(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if candidate.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate


@router.put("/{candidate_id}", response_model=CandidateOut)
def update_candidate(
    candidate_id: int,
    payload: CandidateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update candidate data in PostgreSQL and refresh resume chunks in MongoDB.
    Deletes old chunks and creates new ones with updated data.
    """
    # Get existing candidate
    candidate = db.query(Candidate).get(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Validate tenant access
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if candidate.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Candidate not found")

    # Update candidate in PostgreSQL
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(candidate, key, value)

    db.commit()
    db.refresh(candidate)

    logger.info(f"Updated candidate {candidate_id} in PostgreSQL")

    # Update MongoDB chunks with new data
    try:
        # Step 1: Delete old resume chunks from MongoDB
        logger.info(f"Deleting old resume chunks for candidate {candidate_id}")
        delete_result = delete_resumes_by_candidate_id(str(candidate_id))
        logger.info(f"Delete result: {delete_result}")

        # Step 2: Generate new resume text from updated candidate data
        # Convert SQLAlchemy model to dict for text generation
        candidate_dict = {
            "recruiter_id": candidate.recruiter_id,
            "first_name": candidate.first_name,
            "last_name": candidate.last_name,
            "email": candidate.email,
            "phone": candidate.phone,
            "alt_phone": candidate.alt_phone,
            "dob_day": candidate.dob_day,
            "dob_month": candidate.dob_month,
            "dob_year": candidate.dob_year,
            "gender": candidate.gender,
            "marital_status": candidate.marital_status,
            "interested_position": candidate.interested_position,
            "current_location": candidate.current_location,
            "permanent_location": candidate.permanent_location,
            "languages": candidate.languages,
            "qualification": candidate.qualification,
            "specialization": candidate.specialization,
            "branch": candidate.branch,
            "college": candidate.college,
            "university": candidate.university,
            "year_passed": candidate.year_passed,
            "current_employer": candidate.current_employer,
            "current_designation": candidate.current_designation,
            "employment_type": candidate.employment_type,
            "total_exp_years": candidate.total_exp_years,
            "total_exp_months": candidate.total_exp_months,
            "current_ctc": candidate.current_ctc,
            "expected_ctc": candidate.expected_ctc,
            "notice_period": candidate.notice_period,
            "skills": candidate.skills,
            "certifications": candidate.certifications,
            "resume_url": candidate.resume_url,
            "disabilities": candidate.disabilities,
        }

        logger.info(f"Generating new resume text for candidate {candidate_id}")
        resume_text = generate_resume_text_from_candidate(candidate_dict)

        # Step 3: Save new chunks to MongoDB with embeddings
        logger.info(f"Saving new resume chunks to MongoDB for candidate {candidate_id}")
        resume_id = save_resume_with_embeddings_from_text(
            filename=f"manual_candidate_{candidate_id}_updated.txt",
            resume_text=resume_text,
            user_id=str(current_user.id),
            candidate_id=str(candidate_id)
        )
        logger.info(f"New resume chunks saved to MongoDB with ID: {resume_id}")

    except Exception as e:
        # Log error but don't fail the request - candidate is already updated in PostgreSQL
        logger.error(f"Failed to update resume chunks in MongoDB for candidate {candidate_id}: {str(e)}", exc_info=True)

    return candidate


@router.delete("/{candidate_id}", status_code=204)
def delete_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Delete candidate from both PostgreSQL and MongoDB.
    Removes candidate record and all associated resume chunks.
    """
    # Get candidate
    candidate = db.query(Candidate).get(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Validate tenant access
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if candidate.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Candidate not found")

    # Step 1: Delete resume chunks from MongoDB
    try:
        logger.info(f"Deleting resume chunks from MongoDB for candidate {candidate_id}")
        delete_result = delete_resumes_by_candidate_id(str(candidate_id))
        logger.info(f"MongoDB delete result: {delete_result}")
    except Exception as e:
        # Log error but continue with PostgreSQL deletion
        logger.error(f"Failed to delete resume chunks from MongoDB for candidate {candidate_id}: {str(e)}", exc_info=True)

    # Step 2: Delete candidate from PostgreSQL
    logger.info(f"Deleting candidate {candidate_id} from PostgreSQL")
    db.delete(candidate)
    db.commit()

    logger.info(f"Successfully deleted candidate {candidate_id} from both databases")

    return {"status": "success", "message": f"Candidate {candidate_id} deleted from both PostgreSQL and MongoDB"}
