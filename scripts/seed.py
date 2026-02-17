from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.tenant import Tenant
from app.models.user import User
from app.models.enums import UserRole
from app.services.security import hash_password


def seed(db: Session):
    existing_admin = db.query(User).filter(User.email == "admin@portalhr.com").first()
    if existing_admin:
        print("Seed already applied; skipping.")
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
    super_admin = User(
        tenant_id=tenant.id,
        role=UserRole.super_admin,
        email="super@portalhr.com",
        password_hash=hash_password("super123"),
        first_name="Super",
        last_name="Admin",
        is_active=True,
    )

    db.add_all([admin, recruiter, super_admin])
    db.commit()

    print("\n" + "=" * 50)
    print("SEEDING COMPLETE. DEMO CREDENTIALS:")
    print("=" * 50)
    print(f"{'ROLE':<15} {'EMAIL':<30} {'PASSWORD'}")
    print("-" * 60)
    print(f"{'Org Admin':<15} {'admin@portalhr.com':<30} {'admin123'}")
    print(f"{'Recruiter':<15} {'recruiter@portalhr.com':<30} {'recruiter123'}")
    print(f"{'Super Admin':<15} {'super@portalhr.com':<30} {'super123'}")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed(db)
        print("Seeded data")
    finally:
        db.close()
