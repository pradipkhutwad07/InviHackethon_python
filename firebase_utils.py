import firebase_admin
from firebase_admin import credentials, messaging
import os
from dotenv import load_dotenv
from firebase_admin import exceptions

load_dotenv()

# Initialize Firebase Admin SDK if it hasn't been initialized yet
if not firebase_admin._apps:
    try:
        cred_path_env = os.getenv("FIREBASE_CREDENTIALS_PATH")
        if not cred_path_env:
            raise ValueError("FIREBASE_CREDENTIALS_PATH environment variable not set.")
        
        # Get the absolute path of the current script's directory
        script_directory = os.path.dirname(os.path.abspath(__file__))
        
        # Construct the path to the project root.
        # Assuming firebase_utils.py is in c:\data\projects\Hackathon\InviHackethon_python\
        # and serviceAccountKey.json is in c:\data\projects\Hackathon\InviHackethon_python\
        # So, we can directly use the script's directory as the base for the credentials file.
        
        # If cred_path_env is './serviceAccountKey.json' or 'serviceAccountKey.json'
        # os.path.join(script_directory, cred_path_env) should correctly form the path.
        full_cred_path = os.path.join(script_directory, cred_path_env)
        
        # Normalize the path to handle potential './' or '../' and ensure consistency
        full_cred_path = os.path.normpath(full_cred_path)

        if not os.path.exists(full_cred_path):
            raise FileNotFoundError(f"Firebase credentials file not found at: {full_cred_path}")

        cred = credentials.Certificate(full_cred_path)
        firebase_admin.initialize_app(cred)
        print("Firebase Admin SDK initialized successfully.")
    except FileNotFoundError as e:
        print(f"Firebase initialization error: {e}")
    except ValueError as e:
        print(f"Firebase initialization error: {e}")
    except Exception as e:
        print(f"Error initializing Firebase Admin SDK: {e}")

def send_fcm_notification(token: str, title: str, body: str):
    """Sends a push notification to a specific device token."""
    if not firebase_admin._apps:
        print("Firebase Admin SDK not initialized. Cannot send notification.")
        return False

    message = messaging.Message(
        notification=messaging.Notification(
            title=title,
            body=body,
        ),
        token=token,
        # For high priority, you might need to configure platform-specific options:
        # android=messaging.AndroidConfig(priority='high'),
        # apns=messaging.APNSConfig(payload=messaging.APNSPayload(aps=messaging.Aps(alert=messaging.ApsAlert(title=title, body=body), sound='default', content_available=True)))
    )

    try:
        response = messaging.send(message)
        print(f'Successfully sent message: {response}')
        return True
    except exceptions.FirebaseError as e:
        print(f'Firebase error sending message: {e}')
        # You can inspect e.code and e.message for more details
        # For "Requested entity was not found", it's often an invalid token or project issue.
        if e.code == 'not-found': # Example: checking for a specific error code
            print("Error: The FCM token or project configuration might be invalid.")
        return False
    except Exception as e:
        print(f'An unexpected error occurred: {e}')
        return False

