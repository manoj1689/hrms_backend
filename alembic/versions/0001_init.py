"""init

Revision ID: 0001_init
Revises: 
Create Date: 2026-02-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


user_role_enum = sa.Enum("super_admin", "org_admin", "recruiter", name="userrole")
requirement_status_enum = sa.Enum("pending", "active", "inactive", "suspended", "closed", name="requirementstatus")
requirement_priority_enum = sa.Enum("low", "normal", "high", name="requirementpriority")
candidate_status_enum = sa.Enum(
    "sourced",
    "screened",
    "submitted",
    "shortlisted",
    "interview_scheduled",
    "selected",
    "offered",
    "joined",
    "rejected",
    "on_hold",
    "pending",
    name="candidatestatus",
)
interview_status_enum = sa.Enum("scheduled", "completed", "cancelled", name="interviewstatus")


def upgrade() -> None:
    user_role_enum.create(op.get_bind(), checkfirst=True)
    requirement_status_enum.create(op.get_bind(), checkfirst=True)
    requirement_priority_enum.create(op.get_bind(), checkfirst=True)
    candidate_status_enum.create(op.get_bind(), checkfirst=True)
    interview_status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("industry", sa.String(length=120)),
        sa.Column("email", sa.String(length=255)),
        sa.Column("plan", sa.String(length=60)),
        sa.Column("seats", sa.Integer()),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id")),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=120)),
        sa.Column("last_name", sa.String(length=120)),
        sa.Column("phone", sa.String(length=40)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"]) 

    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("website", sa.String(length=255)),
        sa.Column("address", sa.Text()),
        sa.Column("city", sa.String(length=120)),
        sa.Column("state", sa.String(length=120)),
        sa.Column("pincode", sa.String(length=20)),
        sa.Column("contact_first_name", sa.String(length=120)),
        sa.Column("contact_last_name", sa.String(length=120)),
        sa.Column("email", sa.String(length=255)),
        sa.Column("phone", sa.String(length=40)),
    )
    op.create_index("ix_companies_tenant_id", "companies", ["tenant_id"]) 

    op.create_table(
        "requirements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("skills", postgresql.ARRAY(sa.String())),
        sa.Column("min_exp", sa.Integer()),
        sa.Column("max_exp", sa.Integer()),
        sa.Column("positions", sa.Integer()),
        sa.Column("filled", sa.Integer()),
        sa.Column("requirement_date", sa.String(length=20)),
        sa.Column("validity_days", sa.Integer()),
        sa.Column("status", requirement_status_enum, nullable=False),
        sa.Column("priority", requirement_priority_enum, nullable=False),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_requirements_tenant_id", "requirements", ["tenant_id"]) 
    op.create_index("ix_requirements_company_id", "requirements", ["company_id"]) 

    op.create_table(
        "candidates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("first_name", sa.String(length=120)),
        sa.Column("last_name", sa.String(length=120)),
        sa.Column("email", sa.String(length=255)),
        sa.Column("phone", sa.String(length=40)),
        sa.Column("alt_phone", sa.String(length=40)),
        sa.Column("dob_day", sa.String(length=2)),
        sa.Column("dob_month", sa.String(length=2)),
        sa.Column("dob_year", sa.String(length=4)),
        sa.Column("gender", sa.String(length=40)),
        sa.Column("marital_status", sa.String(length=40)),
        sa.Column("interested_position", sa.String(length=200)),
        sa.Column("current_location", sa.String(length=200)),
        sa.Column("permanent_location", sa.String(length=200)),
        sa.Column("languages", postgresql.ARRAY(sa.String())),
        sa.Column("qualification", sa.String(length=200)),
        sa.Column("specialization", sa.String(length=200)),
        sa.Column("branch", sa.String(length=200)),
        sa.Column("college", sa.String(length=200)),
        sa.Column("university", sa.String(length=200)),
        sa.Column("year_passed", sa.String(length=4)),
        sa.Column("current_employer", sa.String(length=200)),
        sa.Column("current_designation", sa.String(length=200)),
        sa.Column("employment_type", sa.String(length=80)),
        sa.Column("total_exp_years", sa.Integer()),
        sa.Column("total_exp_months", sa.Integer()),
        sa.Column("current_ctc", sa.String(length=40)),
        sa.Column("expected_ctc", sa.String(length=40)),
        sa.Column("notice_period", sa.String(length=80)),
        sa.Column("skills", postgresql.ARRAY(sa.String())),
        sa.Column("certifications", postgresql.ARRAY(sa.String())),
        sa.Column("resume_url", sa.Text()),
        sa.Column("disabilities", sa.String(length=80)),
    )
    op.create_index("ix_candidates_tenant_id", "candidates", ["tenant_id"]) 
    op.create_index("ix_candidates_email", "candidates", ["email"]) 
    op.create_index("ix_candidates_phone", "candidates", ["phone"]) 

    op.create_table(
        "interviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.id"), nullable=False),
        sa.Column("requirement_id", sa.Integer(), sa.ForeignKey("requirements.id")),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("scheduled_at", sa.String(length=40)),
        sa.Column("mode", sa.String(length=80)),
        sa.Column("notes", sa.Text()),
        sa.Column("status", interview_status_enum, nullable=False),
    )
    op.create_index("ix_interviews_tenant_id", "interviews", ["tenant_id"]) 
    op.create_index("ix_interviews_candidate_id", "interviews", ["candidate_id"]) 

    op.create_table(
        "candidate_requirement_statuses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.id"), nullable=False),
        sa.Column("requirement_id", sa.Integer(), sa.ForeignKey("requirements.id"), nullable=False),
        sa.Column("status", candidate_status_enum, nullable=False),
    )
    op.create_index(
        "ix_candidate_requirement_statuses_candidate_id",
        "candidate_requirement_statuses",
        ["candidate_id"],
    )
    op.create_index(
        "ix_candidate_requirement_statuses_requirement_id",
        "candidate_requirement_statuses",
        ["requirement_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_candidate_requirement_statuses_requirement_id", table_name="candidate_requirement_statuses")
    op.drop_index("ix_candidate_requirement_statuses_candidate_id", table_name="candidate_requirement_statuses")
    op.drop_table("candidate_requirement_statuses")

    op.drop_index("ix_interviews_candidate_id", table_name="interviews")
    op.drop_index("ix_interviews_tenant_id", table_name="interviews")
    op.drop_table("interviews")

    op.drop_index("ix_candidates_phone", table_name="candidates")
    op.drop_index("ix_candidates_email", table_name="candidates")
    op.drop_index("ix_candidates_tenant_id", table_name="candidates")
    op.drop_table("candidates")

    op.drop_index("ix_requirements_company_id", table_name="requirements")
    op.drop_index("ix_requirements_tenant_id", table_name="requirements")
    op.drop_table("requirements")

    op.drop_index("ix_companies_tenant_id", table_name="companies")
    op.drop_table("companies")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_table("tenants")

    interview_status_enum.drop(op.get_bind(), checkfirst=True)
    candidate_status_enum.drop(op.get_bind(), checkfirst=True)
    requirement_priority_enum.drop(op.get_bind(), checkfirst=True)
    requirement_status_enum.drop(op.get_bind(), checkfirst=True)
    user_role_enum.drop(op.get_bind(), checkfirst=True)
