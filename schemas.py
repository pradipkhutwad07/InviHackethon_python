from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import date, datetime

class UserBase(BaseModel):
    name: str
    email: EmailStr

class UserCreate(UserBase):
    password: str
    fcmToken: Optional[str] = None
    default_reminder_days: int = 3
    preferred_categories: List[str] = ["Grocery", "Medicine", "Cosmetics"]
    default_unit: str = "pieces"

class UserLogin(BaseModel):
    email: EmailStr
    password: str
    fcmToken: Optional[str] = None # Added fcmToken here

class Token(BaseModel):
    access_token: str
    token_type: str

class UserSettingsBase(BaseModel):
    fcmToken: Optional[str] = None
    default_reminder_days: int = 3
    default_unit: str = "pieces"
    push_notifications_enabled: bool = True
    preferred_categories: List[str] = ["Grocery", "Medicine", "Cosmetics"]

class UserSettings(UserSettingsBase):
    user_id: int

    class Config:
        orm_mode = True

class User(UserBase):
    id: int
    settings: UserSettings # Now UserSettings is defined

    class Config:
        orm_mode = True

# --- Item Schemas ---
class ItemBase(BaseModel):
    name: str
    category: Optional[str] = None
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    quantity: Optional[int] = 1
    notes: Optional[str] = None

class ItemCreate(ItemBase):
    pass # Inherits all fields from ItemBase

class Item(ItemBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- User Settings Update Schema ---
class UserSettingsUpdate(BaseModel):
    default_reminder_days: Optional[int] = None
    push_notifications_enabled: Optional[bool] = None
    # Add other settings fields if you want to update them individually

# --- Notification Schema ---
class NotificationRequest(BaseModel):
    # token: Optional[str] = None # Removed token as it will be fetched from user settings
    title: str
    body: str
