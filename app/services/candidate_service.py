"""
Candidate service for AI resume parsing operations
"""
from sqlalchemy.orm import Session
from typing import Tuple, Optional, Dict, Any

from app.models.candidate import Candidate
from app.models.user import User
from app.models.enums import UserRole
from app.schemas.ai import ParsedResumeData


def map_parsed_data_to_candidate_fields(parsed_data: ParsedResumeData) -> Dict[str, Any]:
    """
    Map AI-extracted resume data to Candidate model fields

    Args:
        parsed_data: Parsed resume data from AI extraction

    Returns:
        Dictionary with Candidate model fields
    """
    # Use direct fields from parsed_data (new format)
    first_name = parsed_data.first_name or None
    last_name = parsed_data.last_name or None

    # Fallback: If first/last name not available, try splitting name field
    if not first_name and not last_name and parsed_data.name:
        name_parts = parsed_data.name.strip().split(maxsplit=1)
        first_name = name_parts[0] if name_parts else None
        last_name = name_parts[1] if len(name_parts) > 1 else None

    # Get skills from new direct field (not legacy technicalSkills/softSkills)
    all_skills = []
    if parsed_data.skills:
        all_skills = parsed_data.skills
    # Fallback to legacy fields if new field is empty
    elif parsed_data.technicalSkills or parsed_data.softSkills:
        if parsed_data.technicalSkills:
            all_skills.extend(parsed_data.technicalSkills)
        if parsed_data.softSkills:
            all_skills.extend(parsed_data.softSkills)

    # Extract language names (handle both string array and Language objects)
    language_names = []
    if parsed_data.languages:
        for lang in parsed_data.languages:
            if isinstance(lang, str):
                language_names.append(lang)
            else:
                language_names.append(lang.language)

    # Extract certification titles (handle both string array and Certification objects)
    certification_titles = []
    if parsed_data.certifications:
        for cert in parsed_data.certifications:
            if isinstance(cert, str):
                certification_titles.append(cert)
            else:
                certification_titles.append(cert.title)

    # Map to Candidate fields using new direct fields
    return {
        "first_name": first_name,
        "last_name": last_name,
        "email": parsed_data.email,
        "phone": parsed_data.phone,
        "alt_phone": parsed_data.alt_phone,
        "dob_day": parsed_data.dob_day,
        "dob_month": parsed_data.dob_month,
        "dob_year": parsed_data.dob_year,
        "gender": parsed_data.gender,
        "marital_status": parsed_data.marital_status,
        "current_location": parsed_data.current_location,
        "permanent_location": parsed_data.permanent_location,
        "interested_position": parsed_data.interested_position,
        "languages": language_names,
        "qualification": parsed_data.qualification,
        "specialization": parsed_data.specialization,
        "branch": parsed_data.branch,
        "college": parsed_data.college,
        "university": parsed_data.university,
        "year_passed": parsed_data.year_passed,
        "current_employer": parsed_data.current_employer,
        "current_designation": parsed_data.current_designation,
        "employment_type": parsed_data.employment_type,
        "total_exp_years": parsed_data.total_exp_years,
        "total_exp_months": parsed_data.total_exp_months,
        "current_ctc": parsed_data.current_ctc,
        "expected_ctc": parsed_data.expected_ctc,
        "notice_period": parsed_data.notice_period,
        "skills": all_skills,
        "certifications": certification_titles,
        "disabilities": parsed_data.disabilities,
        "resume_url": parsed_data.resume_url,
    }


async def create_or_update_candidate_from_parsed_data(
    parsed_data: ParsedResumeData,
    current_user: User,
    db: Session,
    resume_id: Optional[str] = None,
    resume_name: Optional[str] = None
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Create or update a candidate from parsed resume data

    Args:
        parsed_data: Parsed resume data from AI
        current_user: Current authenticated user
        db: Database session
        resume_id: Optional MongoDB resume ID
        resume_name: Optional resume filename

    Returns:
        Tuple of (success, message, candidate_info)
    """
    try:
        # Map parsed data to candidate fields
        candidate_fields = map_parsed_data_to_candidate_fields(parsed_data)

        # Add tenant_id based on user role
        if current_user.role != UserRole.super_admin and current_user.tenant_id:
            candidate_fields["tenant_id"] = current_user.tenant_id
        elif current_user.role == UserRole.super_admin:
            # Super admin must provide tenant_id explicitly or default to first tenant
            if not candidate_fields.get("tenant_id"):
                return (False, "Super admin must specify tenant_id", None)

        # Add recruiter_id
        candidate_fields["recruiter_id"] = current_user.id

        # Check if candidate already exists by email
        existing_candidate = None
        if parsed_data.email:
            query = db.query(Candidate).filter(Candidate.email == parsed_data.email)
            if current_user.role != UserRole.super_admin and current_user.tenant_id:
                query = query.filter(Candidate.tenant_id == current_user.tenant_id)
            existing_candidate = query.first()

        if existing_candidate:
            # Update existing candidate
            for key, value in candidate_fields.items():
                if value is not None:  # Only update non-null values
                    setattr(existing_candidate, key, value)

            db.commit()
            db.refresh(existing_candidate)

            return (
                True,
                "Candidate updated successfully",
                {
                    "candidate_id": existing_candidate.id,
                    "candidate_name": f"{existing_candidate.first_name} {existing_candidate.last_name}".strip(),
                    "email": existing_candidate.email,
                    "is_new": False,
                }
            )
        else:
            # Create new candidate
            new_candidate = Candidate(**candidate_fields)
            db.add(new_candidate)
            db.commit()
            db.refresh(new_candidate)

            return (
                True,
                "Candidate created successfully",
                {
                    "candidate_id": new_candidate.id,
                    "candidate_name": f"{new_candidate.first_name} {new_candidate.last_name}".strip(),
                    "email": new_candidate.email,
                    "is_new": True,
                }
            )

    except Exception as e:
        db.rollback()
        return (False, f"Error processing candidate: {str(e)}", None)


def generate_resume_text_from_candidate(candidate_data: dict) -> str:
    """
    Generate resume-like text from candidate form data for MongoDB chunking.
    Covers all candidate fields to create a comprehensive text representation.
    """
    sections = []

    # ==================== PERSONAL INFORMATION ====================
    personal_info = []

    # Full Name
    if candidate_data.get("first_name") or candidate_data.get("last_name"):
        name = f"{candidate_data.get('first_name', '')} {candidate_data.get('last_name', '')}".strip()
        personal_info.append(f"Name: {name}")

    # Contact Information
    if candidate_data.get("email"):
        personal_info.append(f"Email: {candidate_data['email']}")

    if candidate_data.get("phone"):
        personal_info.append(f"Phone: {candidate_data['phone']}")

    if candidate_data.get("alt_phone"):
        personal_info.append(f"Alternate Phone: {candidate_data['alt_phone']}")

    # Date of Birth
    dob_parts = []
    if candidate_data.get("dob_day"):
        dob_parts.append(candidate_data["dob_day"])
    if candidate_data.get("dob_month"):
        dob_parts.append(candidate_data["dob_month"])
    if candidate_data.get("dob_year"):
        dob_parts.append(candidate_data["dob_year"])
    if dob_parts:
        personal_info.append(f"Date of Birth: {'/'.join(dob_parts)}")

    # Gender & Marital Status
    if candidate_data.get("gender"):
        personal_info.append(f"Gender: {candidate_data['gender']}")

    if candidate_data.get("marital_status"):
        personal_info.append(f"Marital Status: {candidate_data['marital_status']}")

    # Location
    if candidate_data.get("current_location"):
        personal_info.append(f"Current Location: {candidate_data['current_location']}")

    if candidate_data.get("permanent_location"):
        personal_info.append(f"Permanent Location: {candidate_data['permanent_location']}")

    # Languages
    if candidate_data.get("languages"):
        langs = ", ".join(candidate_data["languages"]) if isinstance(candidate_data["languages"], list) else candidate_data["languages"]
        personal_info.append(f"Languages: {langs}")

    # Disabilities
    if candidate_data.get("disabilities"):
        personal_info.append(f"Disabilities: {candidate_data['disabilities']}")

    if personal_info:
        sections.append("PERSONAL INFORMATION\n" + "\n".join(personal_info))

    # ==================== PROFESSIONAL SUMMARY ====================
    professional = []

    if candidate_data.get("interested_position"):
        professional.append(f"Interested Position: {candidate_data['interested_position']}")

    # Experience
    exp_parts = []
    years = candidate_data.get("total_exp_years", 0)
    months = candidate_data.get("total_exp_months", 0)
    if years or months:
        exp_parts.append(f"Total Experience: {years} years {months} months")

    if candidate_data.get("current_employer"):
        exp_parts.append(f"Current Employer: {candidate_data['current_employer']}")

    if candidate_data.get("current_designation"):
        exp_parts.append(f"Current Designation: {candidate_data['current_designation']}")

    if candidate_data.get("employment_type"):
        exp_parts.append(f"Employment Type: {candidate_data['employment_type']}")

    if exp_parts:
        professional.extend(exp_parts)

    # Compensation
    if candidate_data.get("current_ctc"):
        professional.append(f"Current CTC: {candidate_data['current_ctc']}")

    if candidate_data.get("expected_ctc"):
        professional.append(f"Expected CTC: {candidate_data['expected_ctc']}")

    if candidate_data.get("notice_period"):
        professional.append(f"Notice Period: {candidate_data['notice_period']}")

    if professional:
        sections.append("\nPROFESSIONAL SUMMARY\n" + "\n".join(professional))

    # ==================== SKILLS ====================
    if candidate_data.get("skills"):
        skills_text = ", ".join(candidate_data["skills"]) if isinstance(candidate_data["skills"], list) else candidate_data["skills"]
        sections.append(f"\nSKILLS\n{skills_text}")

    # ==================== EDUCATION ====================
    education = []

    if candidate_data.get("qualification"):
        education.append(f"Qualification: {candidate_data['qualification']}")

    if candidate_data.get("specialization"):
        education.append(f"Specialization: {candidate_data['specialization']}")

    if candidate_data.get("branch"):
        education.append(f"Branch: {candidate_data['branch']}")

    if candidate_data.get("college"):
        education.append(f"College: {candidate_data['college']}")

    if candidate_data.get("university"):
        education.append(f"University: {candidate_data['university']}")

    if candidate_data.get("year_passed"):
        education.append(f"Year of Passing: {candidate_data['year_passed']}")

    if education:
        sections.append("\nEDUCATION\n" + "\n".join(education))

    # ==================== CERTIFICATIONS ====================
    if candidate_data.get("certifications"):
        cert_text = ", ".join(candidate_data["certifications"]) if isinstance(candidate_data["certifications"], list) else candidate_data["certifications"]
        sections.append(f"\nCERTIFICATIONS\n{cert_text}")

    # ==================== ADDITIONAL INFORMATION ====================
    additional = []

    if candidate_data.get("resume_url"):
        additional.append(f"Resume URL: {candidate_data['resume_url']}")

    if candidate_data.get("recruiter_id"):
        additional.append(f"Recruiter ID: {candidate_data['recruiter_id']}")

    if additional:
        sections.append("\nADDITIONAL INFORMATION\n" + "\n".join(additional))

    # Combine all sections
    resume_text = "\n\n".join(sections)

    # Add a header
    header = "CANDIDATE PROFILE\n" + "=" * 50 + "\n\n"

    return header + resume_text
