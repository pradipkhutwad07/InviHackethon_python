# ShelfLife - Expiry Tracking App Backend

This project is a backend for a ShelfLife expiry tracking application, built using Python with FastAPI.

## Tech Stack:
- **API Framework**: FastAPI
- **ORM**: SQLAlchemy
- **Database**: PostgreSQL (for production), SQLite (for local development)
- **Authentication**: JWT with python-jose
- **Password Hashing**: passlib[bcrypt]
- **Background Jobs**: APScheduler
- **Push Notifications**: Firebase Admin SDK (FCM)
- **Configuration**: python-dotenv
- **Tunneling**: ngrok (for Flutter frontend integration)

## Features:
- User Onboarding: Registration (email/password), Login, Profile Setup.
- JWT Authentication: Secure API endpoints.
- User Profile Management: Store name, default reminder settings, preferred categories, and FCM tokens.
- Push Notifications: Integration with Firebase Cloud Messaging for expiry reminders.

## Project Structure:
- `main.py`: FastAPI application setup and main API routes.
- `database.py`: Database connection and session management.
- `models.py`: SQLAlchemy ORM models for database tables (users, user_settings, items, etc.).
- `schemas.py`: Pydantic models for request/response data validation.
- `auth.py`: JWT authentication utilities and password handling.
- `requirements.txt`: Project dependencies.
- `.env`: Environment variables (e.g., database URL, secret key).

## Setup and Running:
1.  Install dependencies: `pip install -r requirements.txt`
2.  Set up your PostgreSQL database and configure the `DATABASE_URL` in a `.env` file.
3.  Run the application using Uvicorn: `uvicorn main:app --reload`
4.  For ngrok tunneling, ensure it's installed and run: `ngrok http 8000` (or your FastAPI port).

## Firebase Integration:
- Ensure you have a `google-services.json` file for your Firebase project.
- The Firebase Admin SDK will be initialized to send push notifications.

## TODO:
- Implement item tracking functionality.
- Develop background jobs for sending expiry notifications.
- Add more robust error handling and logging.
- Implement Google/Apple ID sign-up flows.

#Will work on Shelflife
firebase