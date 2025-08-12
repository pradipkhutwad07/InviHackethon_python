from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from passlib.context import CryptContext
from datetime import timedelta, date # Import date
from auth import get_current_user, oauth2_scheme # Ensure oauth2_scheme is also imported if used directly
from database import get_db, create_tables
from models import User, UserSettings, Item # Import Item model
from schemas import UserCreate, UserLogin, Token, User as UserSchema, ItemCreate, Item as ItemSchema, UserSettingsUpdate, NotificationRequest # Import NotificationRequest
from auth import create_access_token, verify_password, get_password_hash, ACCESS_TOKEN_EXPIRE_MINUTES
from typing import List # Import List
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from firebase_utils import send_fcm_notification # Import the Firebase utility function
from scheduler import send_expiring_item_notifications # Import the scheduler function
import asyncio # Import asyncio for scheduler management

# Import Firebase related modules
import firebase_admin
from firebase_admin import credentials, messaging
import os
from dotenv import load_dotenv

load_dotenv() # Load environment variables

# Initialize Firebase Admin SDK if it hasn't been initialized yet
if not firebase_admin._apps:
    try:
        cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
        if not cred_path:
            raise ValueError("FIREBASE_CREDENTIALS_PATH environment variable not set.")
        
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
        print("Firebase Admin SDK initialized successfully.")
    except Exception as e:
        print(f"Error initializing Firebase Admin SDK: {e}")
        # Handle initialization errors appropriately

app = FastAPI()

# Initialize the scheduler
scheduler = AsyncIOScheduler()

# Create tables on startup
@app.on_event("startup")
async def startup_event():
    create_tables()
    
    # Start the scheduler when the application starts
    if not scheduler.running:
        # Schedule the job to run daily at 6:36 PM (18:36)
        scheduler.add_job(
            send_expiring_item_notifications,
            trigger=CronTrigger(hour=19, minute=14), # Changed to 18:36 for 6:36 PM
            id="expiring_items_notification_job",
            name="Send notifications for expiring items daily",
            replace_existing=True
        )
        scheduler.start()
        print("Scheduler started. Job 'expiring_items_notification_job' scheduled for daily execution at 19:14.")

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
            fcmToken=user.settings.fcmToken if user.settings else None, # Use existing token if available
            default_reminder_days=user.settings.default_reminder_days if user.settings else 3,
            default_unit=user.settings.default_unit if user.settings else "pieces",
            preferred_categories=user.settings.preferred_categories if user.settings else ["Grocery", "Medicine", "Cosmetics"]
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

# Endpoint to update specific user settings
@app.put("/users/me/settings", response_model=UserSchema)
def update_user_settings(
    settings_update: UserSettingsUpdate,
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if not user.settings:
        # If settings don't exist, create them (though this should ideally be handled during signup)
        user.settings = UserSettings(user_id=user.id)
        db.add(user.settings)

    # Update only the fields that are provided in the request
    if settings_update.default_reminder_days is not None:
        user.settings.default_reminder_days = settings_update.default_reminder_days
    if settings_update.push_notifications_enabled is not None:
        user.settings.push_notifications_enabled = settings_update.push_notifications_enabled

    try:
        db.commit()
        db.refresh(user) # Refresh to get the updated settings
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error updating settings: {e}")

    return user

# --- Item Management ---

@app.post("/items", response_model=ItemSchema, status_code=status.HTTP_201_CREATED)
def create_item(
    item: ItemCreate,
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    db_item = Item(
        name=item.name,
        category=item.category,
        purchase_date=item.purchase_date,
        expiry_date=item.expiry_date,
        quantity=item.quantity,
        notes=item.notes,
        user_id=user.id
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

@app.get("/items", response_model=List[ItemSchema])
def get_user_items(
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    items = db.query(Item).filter(Item.user_id == user.id).all()
    return items

@app.get("/items/expiring-soon", response_model=List[ItemSchema])
def get_expiring_soon_items(
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    today = date.today()
    seven_days_from_now = today + timedelta(days=7)

    expiring_items = db.query(Item).filter(
        Item.user_id == user.id,
        Item.expiry_date >= today, # Ensure it's not already expired
        Item.expiry_date <= seven_days_from_now
    ).all()
    return expiring_items

@app.put("/items/{item_id}", response_model=ItemSchema)
def update_item(
    item_id: int,
    item_update: ItemCreate, # Using ItemCreate for simplicity, could create a dedicated ItemUpdate model
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    db_item = db.query(Item).filter(Item.id == item_id, Item.user_id == user.id).first()
    if not db_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found or does not belong to the user")

    # Update item fields
    db_item.name = item_update.name
    db_item.category = item_update.category
    db_item.purchase_date = item_update.purchase_date
    db_item.expiry_date = item_update.expiry_date
    db_item.quantity = item_update.quantity
    db_item.notes = item_update.notes
    # db_item.updated_at will be handled by the ORM if configured with onupdate

    db.commit()
    db.refresh(db_item)
    return db_item

@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: int,
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    db_item = db.query(Item).filter(Item.id == item_id, Item.user_id == user.id).first()
    if not db_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found or does not belong to the user")

    db.delete(db_item)
    db.commit()
    # No content to return on successful deletion, hence status_code=204

def get_expiring_items_for_notification(user_id: int, db: Session, reminder_days: int) -> List[str]:
    """
    Fetches items expiring within the user's reminder days and formats them into a list of strings.
    """
    today = date.today()
    reminder_date = today + timedelta(days=reminder_days)

    expiring_items = db.query(Item).filter(
        Item.user_id == user_id,
        Item.expiry_date >= today,
        Item.expiry_date <= reminder_date
    ).order_by(Item.expiry_date).all()

    if not expiring_items:
        return []

    # Format the list of expiring items
    item_list_str = "\n".join([f"- {item.name} (Expires: {item.expiry_date.strftime('%Y-%m-%d')})" for item in expiring_items])
    return [item_list_str] # Return as a list containing one string for the body

# --- Notifications ---
@app.post("/send-notification")
def send_notification_endpoint(
    notification_request: NotificationRequest, # Use the Pydantic model for validation
    current_user_email: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == current_user_email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if not user.settings:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User settings not found. Please ensure settings are created.")

    device_token = user.settings.fcmToken
    if not device_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User has no FCM token configured in settings.")

    # Fetch expiring items based on user's reminder days
    expiring_items_list = get_expiring_items_for_notification(
        user.id,
        db,
        user.settings.default_reminder_days
    )

    if not expiring_items_list:
        notification_body = "No items are expiring soon."
    else:
        notification_body = f"Items expiring soon:\n{expiring_items_list[0]}"

    notification_title = notification_request.title

    try:
        success = send_fcm_notification(device_token, notification_title, notification_body)
        if success:
            return {"message": "Notification sent successfully"}
        else:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to send notification. Check server logs for details.")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"An unexpected error occurred: {e}")


@app.get("/")
def read_root():
    return {"message": "ShelfLife API is running 🚀"}

@app.get("/ping")
def ping():
    return {"status": "ok"}