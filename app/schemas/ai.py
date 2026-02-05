"""
Schemas for AI-powered resume parsing and candidate data extraction
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class PersonalInfo(BaseModel):
    dob: Optional[str] = None
    gender: Optional[str] = None
    maritalStatus: Optional[str] = None
    nationality: Optional[str] = None


class Education(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    grade: Optional[str] = None


class Experience(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None


class PreviousJob(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[List[str]] = None


class Language(BaseModel):
    language: str
    proficiency: Optional[str] = None


class Certification(BaseModel):
    title: str
    issuer: Optional[str] = None
    date: Optional[str] = None


class Project(BaseModel):
    title: str
    description: Optional[str] = None
    url: Optional[str] = None


class ParsedResumeData(BaseModel):
    """Schema for AI-extracted resume data"""
    # Basic Info
    name: Optional[str] = None  # For backward compatibility
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    alt_phone: Optional[str] = None

    # Date of Birth
    dob_day: Optional[str] = None
    dob_month: Optional[str] = None
    dob_year: Optional[str] = None

    # Personal Info
    gender: Optional[str] = None
    marital_status: Optional[str] = None

    # Location
    current_location: Optional[str] = None
    permanent_location: Optional[str] = None

    # Position
    interested_position: Optional[str] = None

    # Education
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    branch: Optional[str] = None
    college: Optional[str] = None
    university: Optional[str] = None
    year_passed: Optional[str] = None

    # Employment
    current_employer: Optional[str] = None
    current_designation: Optional[str] = None
    employment_type: Optional[str] = None
    total_exp_years: Optional[int] = 0
    total_exp_months: Optional[int] = 0

    # Salary
    current_ctc: Optional[str] = None
    expected_ctc: Optional[str] = None
    notice_period: Optional[str] = None

    # Skills & Certifications
    skills: Optional[List[str]] = Field(default_factory=list)
    certifications: Optional[List[str]] = Field(default_factory=list)
    languages: Optional[List[str]] = Field(default_factory=list)

    # Other
    disabilities: Optional[str] = None
    resume_url: Optional[str] = None
    summary: Optional[str] = None

    # Legacy fields (keeping for backward compatibility)
    address: Optional[List[str]] = Field(default_factory=list)
    location: Optional[str] = None
    personalInfo: Optional[PersonalInfo] = Field(default_factory=PersonalInfo)
    education: Optional[List[Education]] = Field(default_factory=list)
    experience: Optional[List[Experience]] = Field(default_factory=list)
    previousJobs: Optional[List[PreviousJob]] = Field(default_factory=list)
    internships: Optional[List[str]] = Field(default_factory=list)
    technicalSkills: Optional[List[str]] = Field(default_factory=list)
    softSkills: Optional[List[str]] = Field(default_factory=list)
    projects: Optional[List[Project]] = Field(default_factory=list)
    hobbies: Optional[List[str]] = Field(default_factory=list)
    salaryExpectation: Optional[int] = None
    department: Optional[str] = None
    resume: Optional[str] = None
    portfolio: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    isGuest: bool = False


class CandidatePreviewResponse(BaseModel):
    """Response for candidate preview without saving to DB"""
    status: str
    message: str
    resume_id: str
    filename: str
    candidate_data: ParsedResumeData


class MatchedCandidate(BaseModel):
    """Schema for matched candidate result"""
    resume_id: str
    candidate_id: str
    filename: str
    name: str
    email: str
    overall_semantic_score: float
    categories: dict
