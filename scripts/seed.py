from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import random

from app.db.session import SessionLocal
from app.models.tenant import Tenant
from app.models.user import User
from app.models.company import Company
from app.models.requirement import Requirement
from app.models.candidate import Candidate
from app.models.interview import Interview
from app.models.enums import UserRole, RequirementStatus, RequirementPriority, InterviewStatus
from app.services.security import hash_password


def seed(db: Session):
    existing_admin = db.query(User).filter(User.email == "admin@portalhr.com").first()
    if existing_admin:
        print("Seed already applied; skipping.")
        # Optional: For development, you might want to clear and re-seed, 
        # but adhering to the check to avoid duplicate admins.
        return

    # 1. Tenant
    tenant = Tenant(name="Portal HR", industry="Staffing", email="admin@portalhr.com", plan="Growth", seats=10)
    db.add(tenant)
    db.flush()

    # 2. Users
    admin = User(
        tenant_id=tenant.id,
        role=UserRole.org_admin,
        email="admin@portalhr.com",
        password_hash=hash_password("admin123"),
        first_name="Admin",
        last_name="User",
        is_active=True,
    )
    recruiter = User(
        tenant_id=tenant.id,
        role=UserRole.recruiter,
        email="recruiter@portalhr.com",
        password_hash=hash_password("recruiter123"),
        first_name="Sara",
        last_name="Connor",
        is_active=True,
    )
    recruiter2 = User(
        tenant_id=tenant.id,
        role=UserRole.recruiter,
        email="mike@portalhr.com",
        password_hash=hash_password("mike123"),
        first_name="Mike",
        last_name="Ross",
        is_active=True,
    )
    # Super Admin (using org_admin role for now as per enum, or add super_admin if enum allows)
    # Checking enum: super_admin IS in the enum.
    super_admin = User(
        tenant_id=tenant.id,
        role=UserRole.super_admin,
        email="super@portalhr.com",
        password_hash=hash_password("super123"),
        first_name="Super",
        last_name="Admin",
        is_active=True,
    )

    db.add_all([admin, recruiter, recruiter2, super_admin])
    db.flush()
    recruiters = [recruiter, recruiter2]

    # 3. Companies
    companies_data = [
        {"name": "Comviva", "city": "Bangalore", "contact": "Venu H", "email": "venu@comviva.com"},
        {"name": "TechFlow Systems", "city": "Hyderabad", "contact": "Anita Roy", "email": "anita@techflow.io"},
        {"name": "FinServ Global", "city": "Mumbai", "contact": "Rajesh K", "email": "rajesh@finserv.com"},
        {"name": "HealthPlus", "city": "Pune", "contact": "Dr. Sarah", "email": "sarah@healthplus.in"},
        {"name": "EduTech Innovations", "city": "Delhi", "contact": "Vikram Singh", "email": "vikram@edutech.com"},
    ]
    
    companies = []
    for c_data in companies_data:
        comp = Company(
            tenant_id=tenant.id,
            name=c_data["name"],
            city=c_data["city"],
            contact_first_name=c_data["contact"].split()[0],
            contact_last_name=c_data["contact"].split()[1],
            email=c_data["email"],
            phone=f"9{random.randint(100000000, 999999999)}",
            website=f"www.{c_data['name'].lower().replace(' ', '')}.com"
        )
        companies.append(comp)
    
    db.add_all(companies)
    db.flush()

    # 4. Requirements
    roles = [
        ("Software Engineer", ["Python", "SQL", "Docker"], 3, 6),
        ("Product Manager", ["Agile", "Jira", "Roadmapping"], 5, 10),
        ("Data Analyst", ["SQL", "Tableau", "Python"], 2, 5),
        ("UX Designer", ["Figma", "Sketch", "Prototyping"], 3, 7),
        ("DevOps Engineer", ["AWS", "Kubernetes", "CI/CD"], 4, 8),
    ]

    requirements = []
    for _ in range(15):
        role, skills, min_e, max_e = random.choice(roles)
        company = random.choice(companies)
        req_recruiter = random.choice(recruiters)
        
        status = random.choice(list(RequirementStatus))
        priority = random.choice(list(RequirementPriority))
        
        req = Requirement(
            tenant_id=tenant.id,
            company_id=company.id,
            title=role,
            description=f"Looking for a {role} with experience in {', '.join(skills)}",
            skills=skills,
            min_exp=min_e,
            max_exp=max_e,
            positions=random.randint(1, 5),
            filled=random.randint(0, 1),
            requirement_date=(datetime.now() - timedelta(days=random.randint(1, 40))).strftime("%d-%m-%Y"),
            validity_days=45,
            status=status,
            priority=priority,
            recruiter_id=req_recruiter.id,
        )
        requirements.append(req)

    db.add_all(requirements)
    db.flush()

    # 5. Candidates
    first_names = ["Pawan", "Aditi", "Rahul", "Sneha", "Karthik", "Priya", "Amit", "Diya", "Rohan", "Anjali"]
    last_names = ["Kumar", "Sharma", "Verma", "Singh", "Reddy", "Nair", "Patel", "Gupta", "Mishra", "Das"]
    
    candidates = []
    for _ in range(25):
        first = random.choice(first_names)
        last = random.choice(last_names)
        rec = random.choice(recruiters)
        
        cand = Candidate(
            tenant_id=tenant.id,
            recruiter_id=rec.id,
            first_name=first,
            last_name=last,
            email=f"{first.lower()}.{last.lower()}{random.randint(1,99)}@gmail.com",
            phone=f"9{random.randint(100000000, 999999999)}",
            interested_position=random.choice([r[0] for r in roles]),
        )
        candidates.append(cand)
    
    db.add_all(candidates)
    db.flush()

    # 6. Interviews
    interviews = []
    for _ in range(15):
        cand = random.choice(candidates)
        req = random.choice(requirements)
        rec = random.choice(recruiters)
        
        status = random.choice(list(InterviewStatus))
        
        interview = Interview(
            tenant_id=tenant.id,
            candidate_id=cand.id,
            requirement_id=req.id,
            recruiter_id=rec.id,
            scheduled_at=(datetime.now() + timedelta(days=random.randint(1, 10))).strftime("%d-%m-%Y %H:%M"),
            mode=random.choice(["Online", "Face to Face", "Telephonic"]),
            status=status,
        )
        interviews.append(interview)
    
    db.add_all(interviews)
    db.commit()
    
    print("\n" + "="*50)
    print("SEEDING COMPLETE. DEMO CREDENTIALS:")
    print("="*50)
    print(f"{'ROLE':<15} {'EMAIL':<30} {'PASSWORD'}")
    print("-" * 60)
    print(f"{'Org Admin':<15} {'admin@portalhr.com':<30} {'admin123'}")
    print(f"{'Recruiter':<15} {'recruiter@portalhr.com':<30} {'recruiter123'}")
    print(f"{'Super Admin':<15} {'super@portalhr.com':<30} {'super123'}")
    print("="*50 + "\n")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed(db)
        print("Seeded data")
    finally:
        db.close()
