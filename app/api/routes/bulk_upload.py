import asyncio
import logging
from datetime import datetime
from typing import Any, List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.db.session import SessionLocal
from app.models.bulk_upload_job import BulkUploadJob
from app.models.enums import BulkUploadStatus
from app.models.user import User
from app.services.ai_service import extract_text_with_pymupdf, clean_extracted_text, extract_resume_data
from app.services.candidate_service import create_or_update_candidate_from_parsed_data
from app.api.mongoDb.resume_embeddings import save_resume_with_embeddings_from_text, update_resume_candidate_id

router = APIRouter()
logger = logging.getLogger(__name__)


def process_single_resume(
    file_name: str,
    pdf_bytes: bytes,
    user_id: int,
) -> dict:
    """Process a single resume: MongoDB first, then PostgreSQL.
    Each call creates its own DB session for thread safety."""
    db = SessionLocal()
    result = {"file_name": file_name, "status": "pending", "warnings": []}
    try:
        # Load user in this thread's session
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            result["status"] = "failed"
            result["error"] = "User not found"
            return result

        raw_text = extract_text_with_pymupdf(pdf_bytes)
        cleaned_text = clean_extracted_text(raw_text)

        if not cleaned_text.strip():
            result["status"] = "failed"
            result["error"] = "Could not extract text from PDF"
            return result

        parsed_data, token_usage = extract_resume_data(cleaned_text)

        # Step 1: Save resume to MongoDB with embeddings (first)
        embedding_usage = None
        mongo_error = None
        try:
            _, embedding_usage = save_resume_with_embeddings_from_text(
                filename=file_name,
                resume_text=cleaned_text,
                user_id=str(user.id),
                email=parsed_data.email,
            )
            if embedding_usage and embedding_usage.get("was_replaced"):
                result["warnings"].append(f"Replaced existing resume embeddings for {parsed_data.email}")
        except Exception as e:
            mongo_error = str(e)
            logger.warning(f"MongoDB save failed for {file_name}: {e}")
            result["warnings"].append(f"MongoDB save failed: {mongo_error}")

        # Step 2: Create/update candidate in PostgreSQL
        success, message, candidate_dict = asyncio.run(
            create_or_update_candidate_from_parsed_data(
                parsed_data=parsed_data,
                current_user=user,
                db=db,
                resume_name=file_name,
            )
        )

        if not success:
            result["status"] = "failed"
            result["error"] = message
            result["token_usage"] = token_usage
            return result

        is_duplicate = candidate_dict.get("is_new") is False
        candidate_id = candidate_dict.get("candidate_id")

        # Step 3: Update MongoDB chunks with actual candidate_id
        if candidate_id and not mongo_error:
            try:
                update_resume_candidate_id(parsed_data.email, str(candidate_id))
            except Exception as e:
                logger.warning(f"MongoDB candidate_id update failed for {file_name}: {e}")
                result["warnings"].append(f"MongoDB candidate_id update failed: {str(e)}")

        if is_duplicate:
            result["warnings"].append(f"Duplicate email: '{candidate_dict.get('email')}' already existed and was updated")

        total_cost = token_usage.get("total_cost_usd", 0)
        if embedding_usage:
            total_cost += embedding_usage.get("total_cost_usd", 0)

        result["status"] = "success"
        result["candidate_id"] = candidate_dict.get("candidate_id")
        result["candidate_name"] = candidate_dict.get("candidate_name")
        result["email"] = candidate_dict.get("email")
        result["is_new"] = candidate_dict.get("is_new")
        result["token_usage"] = {
            "extraction": token_usage,
            "embedding": embedding_usage,
            "total_cost_usd": round(total_cost, 6),
        }
        return result

    except Exception as e:
        logger.error(f"Failed to process {file_name}: {e}", exc_info=True)
        result["status"] = "failed"
        result["error"] = str(e)
        return result
    finally:
        db.close()


def _is_job_paused(job_id: int) -> bool:
    """Check if job is paused using a fresh session (avoids stale cache)."""
    check_db = SessionLocal()
    try:
        status = (
            check_db.query(BulkUploadJob.status)
            .filter(BulkUploadJob.id == job_id)
            .scalar()
        )
        return status == BulkUploadStatus.paused
    finally:
        check_db.close()


def run_bulk_processing(job_id: int, files_data: list[tuple[str, bytes]], user_id: int):
    """Background task: process resumes one by one, checking pause between each."""
    db = SessionLocal()
    try:
        job = db.query(BulkUploadJob).filter(BulkUploadJob.id == job_id).first()
        if not job:
            return

        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return

        total_cost = float(job.total_cost_usd or 0)

        for i in range(job.processed, len(files_data)):
            # Check for pause using a fresh session (before processing)
            if _is_job_paused(job_id):
                logger.info(f"Bulk job {job_id} paused before file {i + 1}/{job.total_files}")
                return

            file_name, pdf_bytes = files_data[i]
            logger.info(f"Bulk job {job_id}: processing {i + 1}/{job.total_files} - {file_name}")

            result = process_single_resume(file_name, pdf_bytes, user_id)

            # Update job progress
            results = list(job.results or [])
            results.append(result)
            job.results = results
            job.processed = i + 1

            if result["status"] == "failed":
                job.failed_count = (job.failed_count or 0) + 1
            else:
                file_cost = result.get("token_usage", {}).get("total_cost_usd", 0)
                total_cost += file_cost

            job.total_cost_usd = str(round(total_cost, 6))
            db.commit()

            # Check for pause again after processing (file may have taken a while)
            if _is_job_paused(job_id):
                logger.info(f"Bulk job {job_id} paused after file {i + 1}/{job.total_files}")
                return

        # All done — only mark completed if not paused (atomic update)
        updated = (
            db.query(BulkUploadJob)
            .filter(
                BulkUploadJob.id == job_id,
                BulkUploadJob.status == BulkUploadStatus.processing,
            )
            .update({"status": BulkUploadStatus.completed})
        )
        db.commit()

        if updated:
            logger.info(f"Bulk job {job_id} completed: {job.processed}/{job.total_files}, failed: {job.failed_count}")
        else:
            logger.info(f"Bulk job {job_id} finished processing but status was already changed")

    except Exception as e:
        logger.error(f"Bulk job {job_id} crashed: {e}", exc_info=True)
        job = db.query(BulkUploadJob).filter(BulkUploadJob.id == job_id).first()
        if job:
            job.status = BulkUploadStatus.failed
            db.commit()
    finally:
        db.close()


# Store file data in memory keyed by job_id (cleared on completion)
_job_files: dict[int, list[tuple[str, bytes]]] = {}


@router.post("/bulk-upload", response_model=Any)
async def bulk_upload_resumes(
    files: List[UploadFile] = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload multiple resume PDFs and process them in the background."""
    # Validate files
    pdf_files = []
    for f in files:
        if not f.filename or not f.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Only PDF files supported. Got: {f.filename}")
        pdf_bytes = await f.read()
        pdf_files.append((f.filename, pdf_bytes))

    if not pdf_files:
        raise HTTPException(status_code=400, detail="No PDF files provided")

    # Create job record
    job = BulkUploadJob(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        status=BulkUploadStatus.processing,
        total_files=len(pdf_files),
        processed=0,
        failed_count=0,
        file_names=[name for name, _ in pdf_files],
        results=[],
        total_cost_usd="0",
        created_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Store files in memory for background task
    _job_files[job.id] = pdf_files

    # Start background processing
    background_tasks.add_task(run_bulk_processing, job.id, pdf_files, current_user.id)

    return {
        "status": "success",
        "message": f"Bulk upload started for {len(pdf_files)} files",
        "job_id": job.id,
        "total_files": len(pdf_files),
    }


@router.get("/bulk-upload", response_model=Any)
async def list_bulk_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all bulk upload jobs for current user."""
    jobs = (
        db.query(BulkUploadJob)
        .filter(BulkUploadJob.user_id == current_user.id)
        .order_by(BulkUploadJob.id.desc())
        .all()
    )
    return [
        {
            "id": j.id,
            "status": j.status.value if j.status else None,
            "total_files": j.total_files,
            "processed": j.processed,
            "failed_count": j.failed_count,
            "total_cost_usd": j.total_cost_usd,
            "created_at": j.created_at,
        }
        for j in jobs
    ]


@router.get("/bulk-upload/{job_id}", response_model=Any)
async def get_bulk_job_status(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed status of a bulk upload job."""
    job = (
        db.query(BulkUploadJob)
        .filter(BulkUploadJob.id == job_id, BulkUploadJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "id": job.id,
        "status": job.status.value if job.status else None,
        "total_files": job.total_files,
        "processed": job.processed,
        "failed_count": job.failed_count,
        "file_names": job.file_names,
        "results": job.results,
        "total_cost_usd": job.total_cost_usd,
        "created_at": job.created_at,
    }


@router.patch("/bulk-upload/{job_id}/pause", response_model=Any)
async def pause_bulk_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Pause a running bulk upload job."""
    job = (
        db.query(BulkUploadJob)
        .filter(BulkUploadJob.id == job_id, BulkUploadJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != BulkUploadStatus.processing:
        raise HTTPException(status_code=400, detail=f"Cannot pause job with status: {job.status.value}")

    job.status = BulkUploadStatus.paused
    db.commit()
    return {"status": "paused", "processed": job.processed, "total_files": job.total_files}


@router.patch("/bulk-upload/{job_id}/resume", response_model=Any)
async def resume_bulk_job(
    job_id: int,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Resume a paused bulk upload job."""
    job = (
        db.query(BulkUploadJob)
        .filter(BulkUploadJob.id == job_id, BulkUploadJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != BulkUploadStatus.paused:
        raise HTTPException(status_code=400, detail=f"Cannot resume job with status: {job.status.value}")

    # Check if files are still in memory
    files_data = _job_files.get(job.id)
    if not files_data:
        raise HTTPException(
            status_code=400,
            detail="File data no longer in memory. Please re-upload the remaining files.",
        )

    job.status = BulkUploadStatus.processing
    db.commit()

    background_tasks.add_task(run_bulk_processing, job.id, files_data, current_user.id)

    return {
        "status": "processing",
        "processed": job.processed,
        "total_files": job.total_files,
        "remaining": job.total_files - job.processed,
    }
