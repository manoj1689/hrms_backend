from pydantic import BaseModel


class CompanyBase(BaseModel):
    name: str
    website: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    pincode: str | None = None
    contact_first_name: str | None = None
    contact_last_name: str | None = None
    email: str | None = None
    phone: str | None = None


class CompanyCreate(CompanyBase):
    tenant_id: int


class CompanyUpdate(CompanyBase):
    pass


class CompanyOut(CompanyBase):
    id: int
    tenant_id: int

    class Config:
        from_attributes = True
