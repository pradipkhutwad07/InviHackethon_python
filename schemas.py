from pydantic import BaseModel, EmailStr
from typing import Optional, List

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

class User(UserBase):
    id: int
    settings: 'UserSettings' # Forward reference

    class Config:
        orm_mode = True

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

# Update User schema to include settings
class User(UserBase):
    id: int
    settings: UserSettings # Now UserSettings is defined

    class Config:
        orm_mode = True
