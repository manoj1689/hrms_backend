from pydantic import BaseModel


class CandidateBase(BaseModel):
    recruiter_id: int | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    alt_phone: str | None = None
    dob_day: str | None = None
    dob_month: str | None = None
    dob_year: str | None = None
    gender: str | None = None
    marital_status: str | None = None
    interested_position: str | None = None
    current_location: str | None = None
    permanent_location: str | None = None
    languages: list[str] | None = None
    qualification: str | None = None
    specialization: str | None = None
    branch: str | None = None
    college: str | None = None
    university: str | None = None
    year_passed: str | None = None
    current_employer: str | None = None
    current_designation: str | None = None
    employment_type: str | None = None
    total_exp_years: int | None = None
    total_exp_months: int | None = None
    current_ctc: str | None = None
    expected_ctc: str | None = None
    notice_period: str | None = None
    skills: list[str] | None = None
    certifications: list[str] | None = None
    resume_url: str | None = None
    disabilities: str | None = None


class CandidateCreate(CandidateBase):
    tenant_id: int


class CandidateUpdate(CandidateBase):
    pass


class CandidateOut(CandidateBase):
    id: int
    tenant_id: int
    recruiter_name: str | None = None

    class Config:
        from_attributes = True
