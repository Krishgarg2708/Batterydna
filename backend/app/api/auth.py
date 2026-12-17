from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.authentication import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import AuditLog, Organization, Role, User
from app.schemas import LoginRequest, RegisterOrgRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _login(db: Session, email: str, password: str) -> TokenResponse:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    db.add(AuditLog(organization_id=user.organization_id, user_id=user.id,
                    action="login", entity_type="user", entity_id=user.id))
    db.commit()
    return TokenResponse(access_token=create_access_token(user), role=user.role,
                         full_name=user.full_name, organization_id=user.organization_id)


@router.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return _login(db, form.username, form.password)


@router.post("/login-json", response_model=TokenResponse)
def login_json(body: LoginRequest, db: Session = Depends(get_db)):
    return _login(db, body.email, body.password)


@router.post("/register-organization", response_model=TokenResponse)
def register_org(body: RegisterOrgRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    if db.query(Organization).filter(Organization.name == body.organization_name).first():
        raise HTTPException(status_code=409, detail="Organization name taken")
    org = Organization(name=body.organization_name, org_type=body.org_type)
    db.add(org)
    db.flush()
    user = User(organization_id=org.id, email=body.email.lower(),
                full_name=body.full_name,
                hashed_password=hash_password(body.password),
                role=Role.platform_admin)
    db.add(user)
    db.commit()
    return TokenResponse(access_token=create_access_token(user), role=user.role,
                         full_name=user.full_name, organization_id=org.id)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
