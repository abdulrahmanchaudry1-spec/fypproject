# src/main.py

import sys
import os
import logging
from logging.handlers import RotatingFileHandler  # Import RotatingFileHandler
from cryptography.fernet import Fernet
from datetime import datetime  # Import datetime for handling date and time
from PyQt5.QtCore import Qt

from PyQt5.QtWidgets import QApplication, QMessageBox, QLineEdit, QInputDialog,QSplashScreen
from PyQt5.QtGui import QPixmap,QFont

# Import custom views.
from views.login_form import LoginForm
from views.main_window import MainWindow

# Import models and session
from models import ExpirySetting, SessionLocal, User, initialize_database, UserRoleEnum
import time  # Import the time module

# Initialize Passlib's CryptContext
from passlib.context import CryptContext
from utils.sync_utils import trigger_menu_sync  # Import sync trigger

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def setup_logging():
    """Sets up logging with RotatingFileHandler."""
    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG)

    # File handler for main logs with rotation
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, 'app.log'), maxBytes=5*1024*1024, backupCount=5
    )
    file_formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # Stream handler for console output
    # On Windows, default console encoding can be cp1252 which crashes on emoji.
    # Reconfigure to UTF-8 so logging never throws UnicodeEncodeError.
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    except Exception:
        pass

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_formatter = logging.Formatter('%(levelname)s:%(name)s:%(message)s')
    stream_handler.setFormatter(stream_formatter)
    logger.addHandler(stream_handler)

    return logger

def add_splash_screen():
    """Display the splash screen."""
    # Load the splash screen image using an absolute path
    splash_image_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "views", "pics", "ur.png")
    pixmap = QPixmap(splash_image_path)
    # Scale the image if needed for better visibility (optional)
    pixmap = pixmap.scaled(600, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    splash = QSplashScreen(pixmap, Qt.WindowStaysOnTopHint)
    
    # Set a nicer font for the splash screen message
    splash.setFont(QFont('Arial', 12, QFont.Bold))
    
    # Set stylesheet to add semi-transparent background to the messages
    splash.setStyleSheet("""
        QSplashScreen {
            color: white;
        }
        QSplashScreen QLabel {
            background-color: rgba(0, 0, 0, 150); /* Semi-transparent black */
            border-radius: 5px;
            padding: 5px;
        }
    """)
    
    splash.show()
    # Process events to ensure splash screen is displayed
    QApplication.processEvents()
    return splash

def create_default_admin(session):
    """
    Prompts the user to create a default admin account if none exist.
    """
    QMessageBox.information(None, "No Users Found", "No users found in the system. Please create an admin account.")

    while True:
        # Prompt for admin username
        admin_username, ok = QInputDialog.getText(None, "Create Admin User", "Enter admin username:")
        if not ok or not admin_username.strip():
            QMessageBox.critical(None, "Input Error", "Admin username cannot be empty.")
            continue

        # Prompt for admin password
        admin_password, ok = QInputDialog.getText(None, "Create Admin User", "Enter admin password:", QLineEdit.Password)
        if not ok or not admin_password:
            QMessageBox.critical(None, "Input Error", "Admin password cannot be empty.")
            continue

        # Prompt for admin email
        admin_email, ok = QInputDialog.getText(None, "Create Admin User", "Enter admin email:")
        if not ok or not admin_email.strip():
            QMessageBox.critical(None, "Input Error", "Admin email cannot be empty.")
            continue

        # Prompt for first name
        admin_first_name, ok = QInputDialog.getText(None, "Create Admin User", "Enter admin first name:")
        if not ok or not admin_first_name.strip():
            QMessageBox.critical(None, "Input Error", "Admin first name cannot be empty.")
            continue

        # Prompt for last name
        admin_last_name, ok = QInputDialog.getText(None, "Create Admin User", "Enter admin last name:")
        if not ok or not admin_last_name.strip():
            QMessageBox.critical(None, "Input Error", "Admin last name cannot be empty.")
            continue

        # Hash the password
        hashed_password = pwd_context.hash(admin_password)

        # Create the admin user
        admin_user = User(
            username=admin_username.strip(),
            password_hash=hashed_password,  # Ensure 'password_hash' matches your User model
            email=admin_email.strip(),
            first_name=admin_first_name.strip(),
            last_name=admin_last_name.strip(),
            role=UserRoleEnum.admin  # Ensure 'UserRoleEnum' is imported correctly
        )

        session.add(admin_user)
        try:
            session.commit()
            QMessageBox.information(None, "Success", f"Admin user '{admin_username}' created successfully.")
            break
        except Exception as e:
            session.rollback()
            logger = logging.getLogger()
            logger.exception(f"Failed to create admin user: {e}")
            QMessageBox.critical(None, "Error", f"Failed to create admin user: {e}")
            break  # Exit the loop to prevent infinite prompts
def check_expiry(logger):
    """
    Checks if the current date is on or after the expiration date.
    If expiry_date is NULL, the application runs indefinitely.
    """
    session = SessionLocal()
    expiry = session.query(ExpirySetting).first()
    session.close()

    if not expiry:
        logger.error("Expiry date not set in the database.")
        return

    expiry_datetime = expiry.expiry_date
    if expiry_datetime is None:
        logger.info("Lifetime license detected. No expiry date set.")
        return  # No expiry check for lifetime licenses

    current_datetime = datetime.now()
    logger.debug(f"Checking application expiry. Current datetime: {current_datetime}, Expiry datetime: {expiry_datetime}")

    if current_datetime >= expiry_datetime:
        logger.info("Application has expired. Attempting to delete system.dll.")
        dll_path = os.path.join("C:\\Users\\Public", "system.dll")
        if os.path.exists(dll_path):
            try:
                os.remove(dll_path)
                logger.info(f"Deleted expired system.dll file at {dll_path}.")
            except Exception as e:
                logger.exception(f"Failed to delete system.dll: {e}")
        else:
            logger.warning(f" No need to delete.")
    else:
        logger.debug("Application has not expired yet.")

key = b'RNViJtq_VAwEsyUQ0d4WyuuVX22bMQRLjt0wPI7dUU4='

def read_encrypted_data_from_dll(file_path: str) -> bytes:
    """Read encrypted data from the specified .dll file."""
    try:
        with open(file_path, 'rb') as file:  # Open file in binary mode to handle bytes
            encrypted_data = file.read()
            return encrypted_data
    except FileNotFoundError:
        raise FileNotFoundError(f"The file '{file_path}' does not exist.")
    except Exception as e:
        raise RuntimeError(f"An error occurred while reading the file: {e}")

def decrypt_number(file_path: str) -> str:
    """Decrypt the encrypted data read from the .dll file."""
    fernet = Fernet(key)
    
    # Read encrypted data from the .dll file
    encrypted_data = read_encrypted_data_from_dll(file_path)
    
    # Decrypt the data
    decrypted = fernet.decrypt(encrypted_data).decode('utf-8')
    
    # Validate the decrypted output
    if len(decrypted) != 14 or not decrypted.isdigit():
        raise ValueError("Decrypted data is not a valid 14-digit number")
    return decrypted

def check_license(logger):
    """Check if the license is valid."""
    file_path = os.path.join("C:\\Users\\Public", "system.dll")  # Path to the .dll file
    valid_license = "74589632145674"  # Replace with your expected valid license number
    try:
        decrypted_value = decrypt_number(file_path)
        logger.debug(f"Decrypted license value: {decrypted_value}")
        if decrypted_value == valid_license:
            logger.info("License validation successful.")
            return True
        else:
            logger.warning("License validation failed: Invalid license number.")
            return False
    except Exception as e:
        logger.error(f"License validation error: {e}")
        return False

def show_license_error():
    """Display a popup message for invalid license."""
    app = QApplication(sys.argv)
    msg = QMessageBox()
    msg.setIcon(QMessageBox.Critical)
    msg.setWindowTitle("License Error")
    msg.setText("Please use a valid license to run this application.")
    msg.exec_()

    """Main application logic."""
    print("Application is running...")  # Replace with your main application logic

def main():
    # Setup logging
    logger = setup_logging()
    logger.info("Starting RMS(OT) System.")

    # Initialize the database (creates tables and default data if necessary)
    initialize_database()
    logger.info("Database initialized.")

    # Trigger Menu Sync on Launch
    try:
        logger.info("Triggering initial menu sync...")
        trigger_menu_sync()
    except Exception as e:
        logger.error(f"Failed to trigger initial sync: {e}")

    # Create the application
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Add the splash screen
    splash = add_splash_screen()

    # Simulate some loading tasks with better styled messages
    loading_messages = [
        "Initializing system...",
        "Loading database...",
        "Preparing modules...",
        "Setting up interface...",
        "Almost ready..."
    ]
    
    for i, message in enumerate(loading_messages):
        percentage = f"{(i+1) * 20}%"
        splash.showMessage(f"{message} {percentage}", 
                          Qt.AlignBottom | Qt.AlignCenter, 
                          Qt.white)  # Use white text for better visibility
        time.sleep(0.7)
        app.processEvents()  # Process events to keep splash screen responsive

    # Start a session
    session = SessionLocal()

    try:
        # Check if any users exist
        user_exists = session.query(User).first()
        if not user_exists:
            create_default_admin(session)

        # Show the login form
        login_form = LoginForm()
        login_form.setWindowTitle("UR Pharmacy System - Login")
        login_form.setFixedSize(800, 600)
        login_form.show()

        # Close the splash screen and show the main window
        splash.finish(login_form)

        # Execute the application event loop
        sys.exit(app.exec())

    except Exception as e:
        logger.exception(f"An unhandled exception occurred: {e}")
        QMessageBox.critical(None, "Application Error", f"An unexpected error occurred: {e}")
        sys.exit(1)
    finally:
        session.close()
        
if __name__ == "__main__":
    # Setup logging first to ensure all logs are captured
    logger = setup_logging()

    # Check application expiry before any other operations
    check_expiry(logger)

    # Proceed to check license and run the main application accordingly
    if check_license(logger):
        main()
    else:
        show_license_error()


