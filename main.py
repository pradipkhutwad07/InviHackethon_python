from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from passlib.context import CryptContext
from datetime import timedelta
from auth import get_current_user, oauth2_scheme # Ensure oauth2_scheme is also imported if used directly
from database import get_db, create_tables
from models import User, UserSettings
from schemas import UserCreate, UserLogin, Token, User as UserSchema
from auth import create_access_token, verify_password, get_password_hash, ACCESS_TOKEN_EXPIRE_MINUTES

app = FastAPI()

# Create tables on startup
@app.on_event("startup")
def startup_event():
    create_tables()

# Password hashing setup
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
ACCESS_TOKEN_EXPIRE_MINUTES = 30 # Or load from .env

# --- User Onboarding ---

@app.post("/signup", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
def signup(user_create: UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_create.email).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    # Hash the password
    hashed_password = get_password_hash(user_create.password)

    # Create user
    db_user = User(
        name=user_create.name,
        email=user_create.email,
        password_hash=hashed_password
    )
    db.add(db_user)
    db.flush() # Flush to get the user ID before creating settings

    # Create user settings
    db_user_settings = UserSettings(
        user_id=db_user.id,
        fcmToken=user_create.fcmToken,
        default_reminder_days=user_create.default_reminder_days,
        default_unit=user_create.default_unit,
        # preferred_categories and push_notifications_enabled are handled by defaults in model
    )
    db.add(db_user_settings)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Error creating user or settings")

    # Refresh the user object to include settings
    db.refresh(db_user)
    db.refresh(db_user_settings)

    return db_user

@app.post("/login", response_model=Token)
def login(user_login: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_login.email).first()
    if not user or not verify_password(user_login.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Update FCM token if provided in login payload
    if user_login.fcmToken and user.settings:
        user.settings.fcmToken = user_login.fcmToken
        db.commit()
        db.refresh(user) # Refresh to reflect the updated token

    # Removed expires_delta as it's not a parameter for create_access_token
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

# Example protected endpoint
@app.get("/users/me", response_model=UserSchema)
def read_users_me(current_user_email: str = Depends(get_current_user), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == current_user_email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

# Endpoint to update user profile (including settings)
@app.put("/users/me/profile", response_model=UserSchema)
def update_user_profile(
    user_update: UserCreate, # Using UserCreate for simplicity, could create a dedicated Update model
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Update user details
    user.name = user_update.name
    # Password update would require current password verification and re-hashing

    # Update user settings
    if user.settings:
        user.settings.fcmToken = user_update.fcmToken
        user.settings.default_reminder_days = user_update.default_reminder_days
        user.settings.default_unit = user_update.default_unit
        user.settings.preferred_categories = user_update.preferred_categories
        # push_notifications_enabled can also be updated if needed
    else:
        # This case should ideally not happen if settings are created on signup
        # but as a fallback:
        new_settings = UserSettings(
            user_id=user.id,
            fcmToken=user_update.fcmToken,
            default_reminder_days=user_update.default_reminder_days,
            default_unit=user_update.default_unit,
            preferred_categories=user_update.preferred_categories
        )
        db.add(new_settings)
        user.settings = new_settings # Associate new settings with user

    try:
        db.commit()
        db.refresh(user)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error updating profile: {e}")

    return user

# Add a placeholder for get_current_user in auth.py if it's not there yet

@app.get("/")
def read_root():
    return {"message": "ShelfLife API is running 🚀"}

@app.get("/ping")
def ping():
    return {"status": "ok"}