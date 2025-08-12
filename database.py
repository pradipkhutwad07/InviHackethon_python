from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, User, UserSettings, Item # Import Item model
import os
from dotenv import load_dotenv

load_dotenv() # Load environment variables from .env file

# Get database URL from environment variables
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable not set.")

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_tables():
    # Base.metadata.create_all(bind=engine) will create all tables defined in models
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Call this function to create the tables if they don't exist
# create_tables()
