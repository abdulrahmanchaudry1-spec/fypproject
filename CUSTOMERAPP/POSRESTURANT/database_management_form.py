from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QDateEdit,
    QGridLayout,
    QGroupBox,
    QFrame,
    QSpacerItem,
    QSizePolicy,
)
from PyQt5.QtCore import Qt, QDate
from src.models import SessionLocal, Base, engine
import shutil
import os
import subprocess

class DatabaseManagementForm(QWidget):
    def __init__(self):
        super().__init__()
        self.session = SessionLocal()
        self.setWindowTitle("Database Management")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        # Set stylesheet for the form (Customize as needed)
        self.setStyleSheet(
            """
            QWidget {
                font-family: Arial, sans-serif;
                font-size: 14px;
                background-color: #f2f2f2; 
            }
            QLabel {
                color: #333; 
            }
            QPushButton {
                background-color: #007bff;  
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                cursor: pointer;
            }
            QPushButton:hover {
                background-color: #0056b3; 
            }
        """
        )

        # Backup Button
        self.backup_button = QPushButton("Backup Database")
        self.backup_button.clicked.connect(self.backup_database)
        layout.addWidget(self.backup_button)

        # Restore Button
        self.restore_button = QPushButton("Restore Database")
        self.restore_button.clicked.connect(self.restore_database)
        layout.addWidget(self.restore_button)

        # Reset Button
        self.reset_button = QPushButton("Reset Database")
        self.reset_button.clicked.connect(self.reset_database)
        layout.addWidget(self.reset_button)

        # Settings Section (Consider for future enhancements)
        settings_group = QGroupBox("Database Settings")
        settings_layout = QVBoxLayout()
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)

        # Database Path
        database_path_layout = QHBoxLayout()
        database_path_label = QLabel("Database Path:")
        self.database_path_input = QLineEdit()
        self.database_path_input.setText(self.session.bind.engine.url.database)
        #database_path_input.setDisabled(True)  # Make it read-only
        database_path_layout.addWidget(database_path_label)
        database_path_layout.addWidget(self.database_path_input)
        settings_layout.addLayout(database_path_layout)

        # Backup Directory
        backup_directory_layout = QHBoxLayout()
        backup_directory_label = QLabel("Backup Directory:")
        self.backup_directory_input = QLineEdit()
        self.backup_directory_input.setText(os.path.join(os.getcwd(), "backups"))
       # backup_directory_input.setDisabled(True)  # Make it read-only
        backup_directory_layout.addWidget(backup_directory_label)
        backup_directory_layout.addWidget(self.backup_directory_input)
        settings_layout.addLayout(backup_directory_layout)

        # --- Spacer ---
        settings_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Expanding, QSizePolicy.Minimum))
        
        self.setLayout(layout)

    def backup_database(self):
        """Backs up the database file to a user-specified location."""
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Database Backup",
            "",
            "SQLite Database Files (*.db)",
            options=options,
        )
        if file_path:
            try:
                # Get the path to your current database file
                db_path = self.session.bind.engine.url.database

                # Copy the database file to the selected location
                shutil.copyfile(db_path, file_path)
                QMessageBox.information(
                    self, "Success", "Database backed up successfully!"
                )
            except Exception as e:
                QMessageBox.critical(
                    self, "Error", f"Error backing up database: {e}"
                )

    def restore_database(self):
        """Restores the database from a user-selected backup file."""
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Database Backup",
            "",
            "SQLite Database Files (*.db)",
            options=options,
        )
        if file_path:
            try:
                # Get the path to your current database file
                db_path = self.session.bind.engine.url.database

                # Make a backup of the current database (just in case)
                backup_path = db_path + ".bak"
                shutil.copyfile(db_path, backup_path)

                # Replace the current database file with the selected backup
                shutil.copyfile(file_path, db_path)

                QMessageBox.information(
                    self,
                    "Success",
                    f"Database restored successfully! A backup of the previous database has been saved as '{backup_path}'.",
                )
            except Exception as e:
                QMessageBox.critical(
                    self, "Error", f"Error restoring database: {e}"
                )

    def reset_database(self):
        """Resets the database to an empty state."""
        confirm = QMessageBox.question(
            self,
            "Confirm Database Reset",
            "Are you sure you want to reset the database? This will delete ALL data!",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            try:
                # Get the path to your current database file
                db_path = self.session.bind.engine.url.database

                # Close the current session
                self.session.close()

                # Delete the database file
                os.remove(db_path)

                # Recreate the database tables (this will create an empty database)
                from src.models import Base, engine

                Base.metadata.create_all(bind=engine)

                QMessageBox.information(
                    self, "Success", "Database reset successfully!"
                )
            except Exception as e:
                QMessageBox.critical(
                    self, "Error", f"Error resetting database: {e}"
                )


