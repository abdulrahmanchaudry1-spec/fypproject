# src/views/backup_settings_view.py

from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib
import sys
import shutil
import subprocess
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QCheckBox,
    QTimeEdit, QFileDialog, QGroupBox, QGridLayout, QLineEdit, QProgressBar, QMessageBox,
    QSpacerItem, QSizePolicy
)
from PyQt5.QtCore import Qt, QTime, QTimer, QObject, pyqtSignal, QThread, QProcess,QProcessEnvironment
from PyQt5.QtGui import QIcon, QFont
from models import BackupSetting, Base, CompanyDetails  # Ensure Base is imported for metadata access
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import create_engine, text
import os
from datetime import datetime, timedelta
from sqlalchemy.engine.url import make_url

def parse_database_url(db_url):
    url = make_url(db_url)
    return {
        'username': url.username,
        'password': url.password,
        'host': url.host,
        'port': url.port or 3306,
        'database': url.database,
    }

class BackupSettingsView(QWidget):
    """
    The main Backup Settings View for configuring and managing backups.
    """

    def __init__(self, session: Session, main_window):
        super().__init__()
        self.session = session
        self.logger = self.setup_logger()
        self.main_window = main_window

        self.backup_setting = self.get_backup_setting()
        self.init_ui()
        self.setup_auto_backup()

    def setup_logger(self):
        """Setup the logger for the backup settings."""
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.DEBUG)
        handler = logging.FileHandler('backup_settings.log')
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
        handler.setFormatter(formatter)
        if not logger.handlers:
            logger.addHandler(handler)
        return logger

    def get_backup_setting(self) -> BackupSetting:
        """Retrieve the backup settings from the database."""
        setting = self.session.query(BackupSetting).first()
        if not setting:
            # If not found, create default settings
            default_backup_dir = os.path.join(os.getcwd(), 'backups')
            os.makedirs(default_backup_dir, exist_ok=True)  # Ensure the backup directory exists
            setting = BackupSetting(
                auto_backup_enabled=False,
                daily_backup_time="02:00",  # Default time in HH:MM format
                instant_backup_enabled=False,
                backup_on_close=False,
                backup_directory=default_backup_dir,
                last_backup_date=None
            )
            self.session.add(setting)
            try:
                self.session.commit()
                ##self.logger.info("Default BackupSetting instance created.")
            except SQLAlchemyError as e:
                self.session.rollback()
               # #self.logger.exception("Failed to create BackupSetting instance.")
                self.display_status("Failed to create backup settings.", success=False)
        return setting

    def init_ui(self):
        """Initialize the Backup Settings UI with enhanced styling and layout."""
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        # Title
        title_label = QLabel("Backup Settings")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #374A5E;")
        layout.addWidget(title_label)

        # Manual Backup Group
        manual_backup_group = QGroupBox("Manual Backup")
        manual_backup_layout = QHBoxLayout()
        manual_backup_group.setLayout(manual_backup_layout)

        btn_manual_backup = QPushButton("Generate Backup Now")
        btn_manual_backup.setIcon(QIcon.fromTheme("document-save"))
        btn_manual_backup.setToolTip("Click to create a backup immediately.")
        btn_manual_backup.clicked.connect(self.perform_backup)
        btn_email_backup = QPushButton("Email Backup")
        btn_email_backup.setIcon(QIcon.fromTheme("document-save"))
        btn_email_backup.setToolTip("Send  a backup on Email immediately.")
        btn_email_backup.clicked.connect(self.send_email)

        manual_backup_layout.addWidget(btn_manual_backup)
        manual_backup_layout.addWidget(btn_email_backup)
        manual_backup_layout.addStretch()
        layout.addWidget(manual_backup_group)

        # Restore Backup Group
        restore_backup_group = QGroupBox("Restore Backup")
        restore_backup_layout = QHBoxLayout()
        restore_backup_group.setLayout(restore_backup_layout)

        btn_restore_backup = QPushButton("Restore Backup")
        btn_restore_backup.setIcon(QIcon.fromTheme("document-open"))
        btn_restore_backup.setToolTip("Click to restore a backup from a .sql file.")
        btn_restore_backup.clicked.connect(self.perform_restore)

        restore_backup_layout.addWidget(btn_restore_backup)
        restore_backup_layout.addStretch()
        layout.addWidget(restore_backup_group)

        # Automatic Backup Group
        auto_backup_group = QGroupBox("Automatic Backup Settings")
        auto_backup_layout = QGridLayout()
        auto_backup_group.setLayout(auto_backup_layout)

        self.checkbox_auto_backup_enabled = QCheckBox("Enable Daily Automatic Backup")
        self.checkbox_auto_backup_enabled.setChecked(self.backup_setting.auto_backup_enabled)
        self.checkbox_auto_backup_enabled.stateChanged.connect(self.toggle_auto_backup_settings)
        auto_backup_layout.addWidget(self.checkbox_auto_backup_enabled, 0, 0, 1, 2)

        time_label = QLabel("Backup Time:")
        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        # Convert daily_backup_time string to QTime
        try:
            backup_time = datetime.strptime(self.backup_setting.daily_backup_time, "%H:%M").time()
            self.time_edit.setTime(QTime(backup_time.hour, backup_time.minute))
        except (ValueError, TypeError):
            # Set default time if parsing fails
            self.time_edit.setTime(QTime(2, 0))
        self.time_edit.setEnabled(self.backup_setting.auto_backup_enabled)
        auto_backup_layout.addWidget(time_label, 1, 0)
        auto_backup_layout.addWidget(self.time_edit, 1, 1)

        # Backup Directory Selection
        dir_label = QLabel("Backup Directory:")
        self.dir_display = QLineEdit()
        self.dir_display.setReadOnly(True)
        self.dir_display.setText(self.backup_setting.backup_directory)
        btn_browse = QPushButton("Browse")
        btn_browse.setIcon(QIcon.fromTheme("folder-open"))
        btn_browse.setToolTip("Select a directory to store backups.")
        btn_browse.clicked.connect(self.browse_backup_directory)
        auto_backup_layout.addWidget(dir_label, 2, 0)
        auto_backup_layout.addWidget(self.dir_display, 2, 1)
        auto_backup_layout.addWidget(btn_browse, 2, 2)

        layout.addWidget(auto_backup_group)

        # Instant Backup Option
        self.checkbox_instant_backup_enabled = QCheckBox("Enable Instant Backup on Critical Events")
        self.checkbox_instant_backup_enabled.setChecked(self.backup_setting.instant_backup_enabled)
        layout.addWidget(self.checkbox_instant_backup_enabled)

        # Backup on Close
        self.checkbox_backup_on_close = QCheckBox("Perform Backup When Closing Application")
        self.checkbox_backup_on_close.setChecked(self.backup_setting.backup_on_close)
        layout.addWidget(self.checkbox_backup_on_close)

        # Reset Database Group
        #reset_db_group = QGroupBox("Reset Database")
        #reset_db_layout = QHBoxLayout()
       # reset_db_group.setLayout(reset_db_layout)

       # btn_reset_database = QPushButton("Reset Database")
        #btn_reset_database.setIcon(QIcon.fromTheme("edit-clear"))
        #btn_reset_database.setToolTip("Click to erase all data from the database.")
        '''btn_reset_database.setStyleSheet("""
            QPushButton {
                background-color: #C0392B;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #E74C3C;
            }
        """)
        btn_reset_database.clicked.connect(self.reset_database)

        reset_db_layout.addWidget(btn_reset_database)
        reset_db_layout.addStretch()
        layout.addWidget(reset_db_group)'''

        # Save Settings Button
        btn_save_settings = QPushButton("Save Settings")
        btn_save_settings.setIcon(QIcon.fromTheme("document-save"))
        btn_save_settings.setToolTip("Save the current backup settings.")
        btn_save_settings.clicked.connect(self.save_settings)
        btn_save_settings.setFont(QFont("Arial", 14))
        btn_save_settings.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #0069d9;
            }
        """)
        layout.addWidget(btn_save_settings)

        # Last Backup Information
        self.last_backup_label = QLabel()
        self.last_backup_label.setFont(QFont("Arial", 12))
        self.update_last_backup_label()
        layout.addWidget(self.last_backup_label)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # Status Label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px;")
        layout.addWidget(self.status_label)

        # Spacer to push everything up
        layout.addStretch()
        company_details = self.session.query(CompanyDetails).first()
        self.email_sender = "pos@ursoftsolutions.com"  # Replace with your email
        self.email_password = "Usman677!@#$"  # Replace with your password
        self.email_recipient = company_details.email
    def send_email(self):
        backup_subject = "Database Backup"
        backup_body = " Success Fully Received the backup file"
        backup_file_path = self.generate_backup()
        if self.send_email_with_pdf(backup_subject, backup_body, backup_file_path,):
            QMessageBox.information(self, "Backup Email Sent", "The database backup has been emailed successfully.")
        else:
            QMessageBox.warning(self, "Backup Email Failed", "The backup was generated but the email failed to send.")
        if os.path.exists(backup_file_path):
            os.remove(backup_file_path)
    
    def send_email_with_pdf(self, subject, body, pdf_path):
        """Sends an email with a PDF attachment using SSL encryption."""
        try:
            # Set up the SMTP server and port for SSL
            smtp_server = "smtp.hostinger.com"
            smtp_port = 465  # SSL port

            # Create the email
            message = MIMEMultipart()
            message['From'] = self.email_sender
            message['To'] = self.email_recipient
            message['Subject'] = subject

            # Email body
            message.attach(MIMEText(body, 'plain'))

            # Attach PDF
            with open(pdf_path, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={os.path.basename(pdf_path)}')
                message.attach(part)

            # Connect to SMTP server using SSL
            with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
                server.login(self.email_sender, self.email_password)
                server.send_message(message)

            return True  # Email sent successfully
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            return False
    
    
    def generate_backup(self):
        """Generate a database backup and return the file path."""
        try:
            backup_dir = os.path.join(os.path.expanduser("~"), "Documents", "Backups")
            if not os.path.exists(backup_dir):
                os.makedirs(backup_dir)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file_path = os.path.join(backup_dir, f"backup_{timestamp}.sql")

            db_url = self.session.bind.url
            db_params = parse_database_url(db_url)

            mysqldump_path = shutil.which('mysqldump')
            if not mysqldump_path:
                QMessageBox.critical(self, "Backup Failed", "mysqldump executable not found.")
                return None

            command = [
                mysqldump_path,
                '-u', db_params['username'],
                f"-p{db_params['password']}",
                '-h', db_params['host'],
                db_params['database']
            ]

            with open(backup_file_path, 'w') as backup_file:
                result = subprocess.run(command, stdout=backup_file, stderr=subprocess.PIPE)
                if result.returncode != 0:
                    QMessageBox.critical(self, "Backup Failed", f"Error: {result.stderr.decode()}")
                    return None

            return backup_file_path
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while generating backup: {e}")
            return None

    
    def is_backup_enabled(self) -> bool:
        """
        Check if backup on close is enabled.

        Returns:
            bool: True if backup on close is enabled, False otherwise.
        """
        return self.backup_setting.backup_on_close

    def toggle_auto_backup_settings(self, state):
        """Enable or disable automatic backup settings based on checkbox."""
        if state == Qt.Checked:
            self.time_edit.setEnabled(True)
            self.dir_display.setEnabled(True)
        else:
            self.time_edit.setEnabled(False)
            self.dir_display.setEnabled(False)

    def browse_backup_directory(self):
        """Open a dialog to select the backup directory."""
        directory = QFileDialog.getExistingDirectory(
            self, "Select Backup Directory", self.dir_display.text()
        )
        if directory:
            self.dir_display.setText(directory)
            self.backup_setting.backup_directory = directory
           # #self.logger.info(f"Backup directory set to: {directory}")
            self.display_status(f"Backup directory set to: {directory}", success=True)

    def save_settings(self):
        """Save backup settings to the database."""
        try:
            self.backup_setting.auto_backup_enabled = self.checkbox_auto_backup_enabled.isChecked()
            backup_time_qtime = self.time_edit.time()
            backup_time_str = backup_time_qtime.toString("HH:mm")
            self.backup_setting.daily_backup_time = backup_time_str
            self.backup_setting.backup_on_close = self.checkbox_backup_on_close.isChecked()
            self.backup_setting.instant_backup_enabled = self.checkbox_instant_backup_enabled.isChecked()
            self.backup_setting.backup_directory = self.dir_display.text()

            self.session.commit()
            self.update_last_backup_label()
            self.display_status("Backup settings saved successfully.", success=True)
         ##self.logger.info("Backup settings saved successfully.")
        except SQLAlchemyError as e:
            self.session.rollback()
           # #self.logger.exception("Error saving backup settings.")
            self.display_status("Failed to save backup settings.", success=False)
        except Exception as e:
            self.session.rollback()
           # #self.logger.exception("Unexpected error while saving backup settings.")
            self.display_status("Failed to save backup settings.", success=False)

    def setup_auto_backup(self):
        """Set up a timer to perform automatic backups at the specified time."""
        self.auto_backup_timer = QTimer(self)
        self.auto_backup_timer.timeout.connect(self.check_backup_time)
        self.auto_backup_timer.start(60000)  # Check every minute

    def check_backup_time(self):
        """Check if the current time matches the backup time and perform backup."""
        if self.backup_setting.auto_backup_enabled:
            current_time = datetime.now().time()
            try:
                backup_time = datetime.strptime(self.backup_setting.daily_backup_time, "%H:%M").time()
            except (ValueError, TypeError):
                # Invalid time format
                #self.logger.error(f"Invalid daily_backup_time format: {self.backup_setting.daily_backup_time}")
                return

            # Allow a 1-minute window to account for timer checks
            now = datetime.now()
            backup_datetime_today = datetime.combine(now.date(), backup_time)
            delta = now - backup_datetime_today
            if timedelta(minutes=0) <= delta <= timedelta(minutes=1):
                # Check if last_backup_date is before today to prevent multiple backups in the same day
                if self.backup_setting.last_backup_date is None or self.backup_setting.last_backup_date.date() < now.date():
                    self.perform_backup()
                    self.backup_setting.last_backup_date = now
                    try:
                        self.session.commit()
                        self.update_last_backup_label()
                    except SQLAlchemyError as e:
                        self.session.rollback()
                        #self.logger.exception(f"Error updating last_backup_date: {e}")

    def perform_backup(self):
        """Initiate the backup process without pop-ups."""
        try:
            db_url = self.session.bind.url
            db_params = parse_database_url(db_url)

            # Determine mysqldump path
            mysqldump_path = self.get_executable_path('mysqldump')
            if not mysqldump_path:
                raise FileNotFoundError("mysqldump executable not found.")

            # Initialize QProcess for backup
            self.backup_process = QProcess(self)
            self.backup_process.setProgram(mysqldump_path)
            self.backup_process.setArguments([
                '-u', db_params['username'],
                f"-p{db_params['password']}",
                '-h', db_params['host'],
                '-P', str(db_params['port']),
                db_params['database']
            ])
            # Set working directory to backup directory
            self.backup_process.setWorkingDirectory(self.backup_setting.backup_directory)

            # Open the output file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.backup_file_path = os.path.join(
                self.backup_setting.backup_directory,
                f"backup_{timestamp}.sql"
            )
            self.backup_file = open(self.backup_file_path, 'w', encoding='utf-8')

            # Connect signals
            self.backup_process.readyReadStandardOutput.connect(self.handle_backup_output)
            self.backup_process.readyReadStandardError.connect(self.handle_backup_error)
            self.backup_process.finished.connect(self.backup_finished)

            # Start the backup process
            self.backup_process.start()

            if not self.backup_process.waitForStarted(10000):  # Wait up to 10 seconds
                raise Exception("Backup process failed to start.")

            # Update UI to show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            self.display_status("Performing backup...", success=True)
            #self.logger.info("Backup process started.")
        except Exception as e:
            #self.logger.exception(f"Error initiating backup: {e}")
            self.display_status(f"Backup failed: {e}", success=False)

    def handle_backup_output(self):
        """Handle standard output from the backup process."""
        if self.backup_file:
            output = self.backup_process.readAllStandardOutput().data().decode()
            self.backup_file.write(output)
            #self.logger.debug(output)

    def handle_backup_error(self):
        """Handle standard error from the backup process."""
        error_output = self.backup_process.readAllStandardError().data().decode()
        #self.logger.error(error_output)
        # Optionally, display errors in the UI
        self.display_status(f"Backup error: {error_output}", success=False)

    def backup_finished(self, exitCode, exitStatus):
        """Handle backup process completion."""
        if self.backup_file:
            self.backup_file.close()

        if exitStatus == QProcess.NormalExit and exitCode == 0:
            message = f"Backup created successfully at {self.backup_file_path}"
            self.display_status(message, success=True)
            #self.logger.info(message)
            QMessageBox.information(self, "Backup Completed", message)
            self.backup_setting.last_backup_date = datetime.now()
            try:
                self.session.commit()
                self.update_last_backup_label()
            except SQLAlchemyError as e:
                self.session.rollback()
                #self.logger.exception("Error updating last_backup_date after backup.")
        else:
            error_message = f"Backup failed with exit code {exitCode}."
            self.display_status(error_message, success=False)
            #self.logger.error(error_message)
            QMessageBox.critical(self, "Backup Failed", error_message)

        # Hide progress bar
        self.progress_bar.setVisible(False)

    def perform_restore_(self):
        """Initiate the restore process with proper signal handling."""
        try:
            # Close all active sessions to prevent connection issues during restore
            self.close_all_sessions()

            # Open file dialog to select backup file (.sql)
            sql_file, _ = QFileDialog.getOpenFileName(
                self, "Select Backup File", self.backup_setting.backup_directory, "SQL Files (*.sql)"
            )
            if not sql_file:
                return  # User canceled

            # Confirm restore action
            confirm = QMessageBox.question(
                self,
                "Confirm Restore",
                f"Are you sure you want to restore the backup from {sql_file}? This will overwrite the current database.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if confirm != QMessageBox.Yes:
                return

            # Set the restore_file_path attribute
            self.restore_file_path = sql_file  # <--- Added this line

            # Determine mysql path
            mysql_path = self.get_executable_path('mysql')
            if not mysql_path:
                raise FileNotFoundError("mysql executable not found.")

            # Initialize QProcess for restore
            self.restore_process = QProcess(self)
            self.restore_process.setProgram(mysql_path)
            self.restore_process.setArguments([
                '-u', parse_database_url(self.session.bind.url)['username'],
                f"-p{parse_database_url(self.session.bind.url)['password']}",
                '-h', parse_database_url(self.session.bind.url)['host'],
                '-P', str(parse_database_url(self.session.bind.url)['port']),
                parse_database_url(self.session.bind.url)['database']
            ])
            # Set working directory to backup directory
            self.restore_process.setWorkingDirectory(os.path.dirname(sql_file))

            # Open the input file
            self.restore_file = open(sql_file, 'r', encoding='utf-8')

            # Connect signals
            self.restore_process.readyReadStandardOutput.connect(self.handle_restore_output)
            self.restore_process.readyReadStandardError.connect(self.handle_restore_error)
            self.restore_process.finished.connect(self.restore_finished)

            # Start the restore process
            self.restore_process.start()

            if not self.restore_process.waitForStarted(10000):  # Wait up to 10 seconds
                raise Exception("Restore process failed to start.")

            # Write the SQL file to the process's stdin
            self.restore_process.write(self.restore_file.read().encode())
            self.restore_process.closeWriteChannel()

            # Update UI to show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            self.display_status("Restoring backup...", success=True)
            #self.logger.info("Restore process started.")
        except Exception as e:
            #self.logger.exception(f"Error initiating restore: {e}")
            self.display_status(f"Restore failed: {e}", success=False)




    def perform_restore(self):
        """Initiate the restore process with proper signal handling."""
        try:
            # Close all active sessions to prevent connection issues during restore
            self.close_all_sessions()

            # Open file dialog to select backup file (.sql)
            sql_file, _ = QFileDialog.getOpenFileName(
                self, "Select Backup File", self.backup_setting.backup_directory, "SQL Files (*.sql)"
            )
            if not sql_file:
                return  # User canceled

            # Confirm restore action
            confirm = QMessageBox.question(
                self,
                "Confirm Restore",
                f"Are you sure you want to restore the backup from {sql_file}? This will overwrite the current database.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if confirm != QMessageBox.Yes:
                return

            # Set the restore_file_path attribute
            self.restore_file_path = sql_file

            # Determine mysql path
            mysql_path = self.get_executable_path('mysql')
            if not mysql_path:
                raise FileNotFoundError("mysql executable not found.")

            # Initialize QProcess for restore
            self.restore_process = QProcess(self)

            # Set environment PATH to ensure mysql can be found
            env = QProcessEnvironment.systemEnvironment()
            env.insert("PATH", env.value("PATH") + ";C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin")
            self.restore_process.setProcessEnvironment(env)

            # Prepare arguments
            db_params = parse_database_url(self.session.bind.url)
            args = [
                '-u', db_params['username'],
                '-p' + db_params['password'],  # Ensure no space between -p and password
                '-h', db_params['host'],
                '-P', str(db_params['port']),
                db_params['database']
            ]
            self.logger.debug(f"Running mysql at {mysql_path} with args: {args}")
            self.restore_process.setProgram(mysql_path)
            self.restore_process.setArguments(args)
            self.restore_process.setWorkingDirectory(os.path.dirname(sql_file))

            # Open the input file
            self.restore_file = open(sql_file, 'r', encoding='utf-8')

            # Connect signals
            self.restore_process.readyReadStandardOutput.connect(self.handle_restore_output)
            self.restore_process.readyReadStandardError.connect(self.handle_restore_error)
            self.restore_process.finished.connect(self.restore_finished)

            # Start the restore process
            self.restore_process.start()
            self.logger.debug(f"Process state after start: {self.restore_process.state()}")

            if not self.restore_process.waitForStarted(10000):  # Wait up to 10 seconds
                error_msg = f"Restore process failed to start. Error: {self.restore_process.errorString()}"
                self.logger.error(error_msg)
                raise Exception(error_msg)

            # Write the SQL file to the process's stdin
            self.restore_process.write(self.restore_file.read().encode())
            self.restore_process.closeWriteChannel()

            # Update UI to show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            self.display_status("Restoring backup...", success=True)
            self.logger.info("Restore process started.")
        except Exception as e:
            self.logger.exception(f"Error initiating restore: {e}")
            self.display_status(f"Restore failed: {e}", success=False)
    
    
    def handle_restore_output(self):
        """Handle standard output from the restore process."""
        output = self.restore_process.readAllStandardOutput().data().decode()
        #self.logger.debug(output)
        # Optionally, display output in the UI

    def handle_restore_error(self):
        """Handle standard error from the restore process."""
        error_output = self.restore_process.readAllStandardError().data().decode()
        #self.logger.error(error_output)
        # Optionally, display errors in the UI
        self.display_status(f"Restore error: {error_output}", success=False)

    def restore_finished(self, exitCode, exitStatus):
        """Handle restore process completion."""
        if self.restore_file:
            self.restore_file.close()

        if exitStatus == QProcess.NormalExit and exitCode == 0:
            message = f"Database restored successfully from {self.restore_file_path}"  # Use restore_file_path
            self.display_status(message, success=True)
            #self.logger.info(message)
            QMessageBox.information(self, "Restore Completed", message)
            QMessageBox.information(self, "Restart Required", "Please restart the application to apply the restored database.")
            self.restart_application()
        else:
            error_message = f"Restore failed with exit code {exitCode}."
            self.display_status(error_message, success=False)
            #self.logger.error(error_message)
            QMessageBox.critical(self, "Restore Failed", error_message)

        # Hide progress bar
        self.progress_bar.setVisible(False)

    def perform_reset_database(self):
        """Initiate the database reset process with proper signal handling."""
        try:
            db_params = parse_database_url(self.session.bind.url)

            # Determine mysql path
            mysql_path = self.get_executable_path('mysql')
            if not mysql_path:
                raise FileNotFoundError("mysql executable not found.")

            # Initialize QProcess for reset
            self.reset_process = QProcess(self)
            self.reset_process.setProgram(mysql_path)
            self.reset_process.setArguments([
                '-u', db_params['username'],
                f"-p{db_params['password']}",
                '-h', db_params['host'],
                '-P', str(db_params['port']),
                'mysql'  # Connect to 'mysql' database for admin operations
            ])
            self.reset_process.setWorkingDirectory(os.getcwd())

            # Connect signals
            self.reset_process.readyReadStandardOutput.connect(self.handle_reset_output)
            self.reset_process.readyReadStandardError.connect(self.handle_reset_error)
            self.reset_process.finished.connect(self.reset_finished)

            # Start the reset process
            self.reset_process.start()

            if not self.reset_process.waitForStarted(10000):  # Wait up to 10 seconds
                raise Exception("Reset process failed to start.")

            # Prepare SQL commands for reset
            reset_commands = f"""
            DROP DATABASE IF EXISTS `{db_params['database']}`;
            CREATE DATABASE `{db_params['database']}`;
            USE `{db_params['database']}`;
            SOURCE {self.restore_file_path};  # Optionally, restore from a backup
            """

            # Write the SQL commands to the process's stdin
            self.reset_process.write(reset_commands.encode())
            self.reset_process.closeWriteChannel()

            # Update UI to show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            self.display_status("Resetting database...", success=True)
            #self.logger.info("Reset process started.")
        except Exception as e:
            #self.logger.exception(f"Error initiating database reset: {e}")
            self.display_status(f"Database reset failed: {e}", success=False)

    def handle_reset_output(self):
        """Handle standard output from the reset process."""
        output = self.reset_process.readAllStandardOutput().data().decode()
        #self.logger.debug(output)
        # Optionally, display output in the UI

    def handle_reset_error(self):
        """Handle standard error from the reset process."""
        error_output = self.reset_process.readAllStandardError().data().decode()
        #self.logger.error(error_output)
        # Optionally, display errors in the UI
        self.display_status(f"Reset error: {error_output}", success=False)

    def reset_finished(self, exitCode, exitStatus):
        """Handle reset process completion."""
        if exitStatus == QProcess.NormalExit and exitCode == 0:
            message = "Database has been reset successfully. All data has been erased."
            self.display_status(message, success=True)
            #self.logger.info(message)
            QMessageBox.information(self, "Database Reset", message)

            # Prompt user to restart the application
            reply = QMessageBox.question(
                self,
                'Restart Application',
                "The application needs to restart to apply the database reset. Do you want to restart now?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            if reply == QMessageBox.Yes:
                self.restart_application()
            else:
                self.display_status("Please restart the application to apply changes.", success=True)
        else:
            error_message = f"Database reset failed with exit code {exitCode}."
            self.display_status(error_message, success=False)
            #self.logger.error(error_message)
            QMessageBox.critical(self, "Database Reset Failed", error_message)

        # Hide progress bar
        self.progress_bar.setVisible(False)

    def reset_database(self):
        """Handle the reset database button click."""
        # Confirm reset action
        confirm = QMessageBox.question(
            self,
            "Confirm Database Reset",
            "Are you sure you want to reset the database? This will erase **ALL** data permanently.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            # Optionally, prompt user to backup before resetting
            backup_confirm = QMessageBox.question(
                self,
                "Backup Before Reset",
                "It's highly recommended to create a backup before resetting the database. Do you want to create a backup now?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            if backup_confirm == QMessageBox.Yes:
                self.perform_backup()
                # Wait for backup to complete before proceeding
                self.backup_process.finished.connect(self.proceed_with_reset)
            else:
                self.proceed_with_reset()

    def proceed_with_reset(self):
        """Proceed with resetting the database after backup (if selected)."""
        # Proceed with resetting the database
        self.perform_reset_database()

    def display_status(self, message, success=True):
        """Display status messages in the status label."""
        self.status_label.setText(message)
        if success:
            self.status_label.setStyleSheet("color: green;")
        else:
            self.status_label.setStyleSheet("color: red;")

    def update_last_backup_label(self):
        """Update the last backup information."""
        if self.backup_setting.last_backup_date:
            last_backup_str = self.backup_setting.last_backup_date.strftime("%Y-%m-%d %H:%M:%S")
            self.last_backup_label.setText(f"Last Backup: {last_backup_str}")
        else:
            self.last_backup_label.setText("Last Backup: Never")

    def load_backup_setting(self):
        """Reload backup settings from the database after reset."""
        self.backup_setting = self.get_backup_setting()
        # Update UI elements based on new backup settings
        self.checkbox_auto_backup_enabled.setChecked(self.backup_setting.auto_backup_enabled)
        try:
            backup_time = datetime.strptime(self.backup_setting.daily_backup_time, "%H:%M").time()
            self.time_edit.setTime(QTime(backup_time.hour, backup_time.minute))
        except (ValueError, TypeError):
            self.time_edit.setTime(QTime(2, 0))
        self.time_edit.setEnabled(self.backup_setting.auto_backup_enabled)
        self.dir_display.setText(self.backup_setting.backup_directory)
        self.checkbox_backup_on_close.setChecked(self.backup_setting.backup_on_close)
        self.checkbox_instant_backup_enabled.setChecked(self.backup_setting.instant_backup_enabled)
        self.update_last_backup_label()

    def restart_application(self):
        """Restart the application."""
        reply = QMessageBox.question(
            self,
            'Restart Application',
            "Do you want to restart the application now?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        if reply == QMessageBox.Yes:
            python = sys.executable
            os.execl(python, python, * sys.argv)
        else:
            # If user chooses not to restart, reload the backup settings
            self.load_backup_setting()

    def closeEvent(self, event):
        """Perform backup on application close if enabled."""
        if self.is_backup_enabled():
            self.perform_backup()
            # Optionally, you can wait for the backup to complete before closing
        event.accept()
    def get_executable_path(self, executable_name):
        """
        Get the full path to the executable. Prioritizes known MySQL paths over PATH.

        Args:
            executable_name (str): Name of the executable ('mysqldump' or 'mysql').

        Returns:
            str or None: Full path to the executable or None if not found.
        """
        # First, check known MySQL installation paths
        common_paths = [
            os.path.join("C:\\", "Program Files", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
            os.path.join("C:\\", "Program Files (x86)", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
            os.path.join("C:\\", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
        ]

        for p in common_paths:
            if os.path.exists(p):
                self.logger.debug(f"Found {executable_name} at: {p}")
                return p
            else:
                self.logger.debug(f"Checked path {p} - not found")

        # Fallback to PATH (but this should be secondary)
        path = shutil.which(executable_name.lower())
        if path:
            self.logger.debug(f"Found {executable_name} via PATH: {path}")
            # Avoid using C:\WINDOWS\system32\mysql.EXE
            if "system32" in path.lower() and "mysql" in executable_name.lower():
                self.logger.warning(f"Ignoring invalid {executable_name} path in system32: {path}")
            else:
                return path

        # If not found
        self.logger.error(f"{executable_name} not found in known directories or PATH. Please ensure it is installed and added to PATH.")
        QMessageBox.critical(self, f"{executable_name.capitalize()} Not Found",
                            f"The executable '{executable_name}' was not found. Please ensure MySQL is installed and the '{executable_name}' executable is in 'C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin' or added to your system PATH.")
        return None
    
    
    def get_executable_path_(self, executable_name):
        """
        Get the full path to the executable. It first checks common paths, then PATH.

        Args:
            executable_name (str): Name of the executable ('mysqldump' or 'mysql').

        Returns:
            str or None: Full path to the executable or None if not found.
        """
        # Check environment variables first
        path = shutil.which(executable_name)
        if path:
            return path

        # Common installation paths for Windows
        common_paths = [
            os.path.join("C:\\", "Program Files", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
            os.path.join("C:\\", "Program Files (x86)", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
            os.path.join("C:\\", "MySQL", "MySQL Server 8.0", "bin", f"{executable_name}.exe"),
        ]

        for p in common_paths:
            if os.path.exists(p):
                return p

        # If not found
        #self.logger.error(f"{executable_name} not found. Please ensure it is installed and added to PATH.")
        QMessageBox.critical(self, f"{executable_name.capitalize()} Not Found",
                             f"The executable '{executable_name}' was not found. Please ensure it is installed and added to your system PATH.")
        return None

    def close_all_sessions(self):
        """Close all active SQLAlchemy sessions to prevent connection issues during restore."""
        try:
            # Assuming that the session is scoped
            if hasattr(self.session, 'remove'):
                self.session.remove()
                #self.logger.info("All active sessions have been closed.")
            else:
                self.session.close_all()
                #self.logger.info("All active sessions have been closed.")
        except Exception as e:
            None
            #self.logger.exception(f"Error closing sessions: {e}")


