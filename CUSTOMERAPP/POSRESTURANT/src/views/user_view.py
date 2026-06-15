# src/views/user_view.py

import logging
import re
from functools import partial

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QHBoxLayout, QDialog, QFormLayout, QDialogButtonBox, QLineEdit, QComboBox,
    QMessageBox, QHeaderView, QSpacerItem, QSizePolicy, QAbstractItemView, QApplication,
    QCheckBox, QGridLayout, QStyle, QGroupBox, QBoxLayout
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from models import User, UserRoleEnum, SessionLocal, ViewPermission
from utils.signals import signals
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import bcrypt

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('user_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class UserView(QWidget):
    """
    A user-friendly User Management View that supports role-based access:
      - Admin users have all access automatically.
      - Non-admin users can have specific “views” assigned or removed.
    """
    def __init__(self, session, user, main_window):
        super().__init__()
        self.main_window = main_window
        self.session = session
        self.user = user  # The currently logged-in user

        signals.data_changed.connect(self.load_users)
        signals.user_updated.connect(self.load_users)

        # Enforce that only admin can open this
        if not self.user or self.user.role != UserRoleEnum.admin:
            QMessageBox.critical(self, "Access Denied", "You do not have permission to access User Management.")
            logger.warning("Access denied: user lacks admin privileges.")
            self.close()
            return

        self.init_ui()
        self.load_users()

    def init_ui(self):
        """Initializes the UI with advanced styling and layout."""
        self.setWindowTitle("User Management")
        self.setMinimumSize(800, 600)

        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background-color: #f0f2f5;
            }
            QLabel#titleLabel {
                color: #2A3B4C;
            }
            QPushButton {
                background-color: #4A637B;
                color: white;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #2A3B4C;
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #ffffff; 
                alternate-background-color: #f9f9f9;
            }
            QTableWidget QHeaderView::section {
                background-color: #2A3B4C;  
                padding: 10px;
                border: 1px solid #ddd; 
                font-weight: bold;
                font-size: 14px;
                color: white;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color:black;
            }
            /* For the small action buttons in the table */
            QPushButton#editButton, QPushButton#deleteButton, QPushButton#accessButton {
                padding: 5px 8px;
                font-size: 12px;
                border-radius: 4px;
            }
            QPushButton#editButton {
                background-color: #2196F3;
            }
            QPushButton#editButton:hover {
                background-color: #1976D2;
            }
            QPushButton#deleteButton {
                background-color: #F44336;
            }
            QPushButton#deleteButton:hover {
                background-color: #D32F2F;
            }
            QPushButton#accessButton {
                background-color: #9C27B0;
            }
            QPushButton#accessButton:hover {
                background-color: #7B1FA2;
            }
            QLineEdit#searchBar {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;
            }
        """)

        # Title
        title_label = QLabel("User Management")
        title_label.setObjectName("titleLabel")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)

        # Top layout: Search bar + Add button
        top_layout = QHBoxLayout()

        self.search_bar = QLineEdit()
        self.search_bar.setObjectName("searchBar")
        self.search_bar.setPlaceholderText("Search by Username or Role...")
        self.search_bar.textChanged.connect(self.filter_users)
        top_layout.addWidget(self.search_bar)

        spacer = QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum)
        top_layout.addItem(spacer)

        add_user_btn = QPushButton("Add User")
        add_user_btn.setIcon(self.style().standardIcon(QStyle.SP_DialogYesButton))
        add_user_btn.clicked.connect(self.open_add_user_dialog)
        top_layout.addWidget(add_user_btn)

        main_layout.addLayout(top_layout)

        # User Table
        self.user_table = QTableWidget()
        self.user_table.setColumnCount(5)
        self.user_table.setHorizontalHeaderLabels(["Username", "Role", "Email", "Actions", "Permissions"])
        self.user_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.user_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.user_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.user_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.user_table.setAlternatingRowColors(True)
        self.user_table.setSortingEnabled(True)
        self.user_table.verticalHeader().setVisible(False)

        main_layout.addWidget(self.user_table)

    def load_users(self):
        """Load users from the DB into the table (excluding the super-admin if needed)."""
        self.user_table.setRowCount(0)
        try:
            # Optionally exclude the default admin user
            users = self.session.query(User).filter(User.username != 'usmanmalikg7867@gmail.com').all()
            for usr in users:
                self.add_user_to_table(usr)
            logger.info(f"Loaded {len(users)} users (excluding the super-admin).")
        except SQLAlchemyError as e:
            logger.exception("Error loading users from DB.")
            QMessageBox.critical(self, "Error", f"Failed to load users: {e}")

    def add_user_to_table(self, usr: User):
        """Inserts a single user row into the user_table."""
        row = self.user_table.rowCount()
        self.user_table.insertRow(row)

        # Username
        username_item = QTableWidgetItem(usr.username)
        self.user_table.setItem(row, 0, username_item)

        # Role
        role_text = usr.role.value.capitalize()
        role_item = QTableWidgetItem(role_text)
        self.user_table.setItem(row, 1, role_item)

        # Email
        email_item = QTableWidgetItem(usr.email or "")
        self.user_table.setItem(row, 2, email_item)

        # Actions (Edit, Delete) in one widget
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)

        btn_edit = QPushButton("Edit")
        btn_edit.setObjectName("editButton")
        btn_edit.setIcon(self.style().standardIcon(QStyle.SP_DialogYesButton))
        btn_edit.clicked.connect(partial(self.open_edit_user_dialog, usr))
        action_layout.addWidget(btn_edit)

        btn_delete = QPushButton("Delete")
        btn_delete.setObjectName("deleteButton")
        btn_delete.setIcon(self.style().standardIcon(QStyle.SP_DialogNoButton))
        btn_delete.clicked.connect(partial(self.delete_user, usr))
        action_layout.addWidget(btn_delete)

        action_layout.addStretch()
        self.user_table.setCellWidget(row, 3, action_widget)

        # Permissions Column
        # If user.role == admin => "All Access"
        # Otherwise => "Assign Access" button
        if usr.role == UserRoleEnum.admin:
            perm_item = QTableWidgetItem("All Access")
            perm_item.setFlags(perm_item.flags() ^ Qt.ItemIsEditable)
            self.user_table.setItem(row, 4, perm_item)
        else:
            perm_widget = QWidget()
            perm_layout = QHBoxLayout(perm_widget)
            perm_layout.setContentsMargins(0, 0, 0, 0)

            btn_access = QPushButton("Assign Access")
            btn_access.setObjectName("accessButton")
            btn_access.clicked.connect(partial(self.open_permission_assignment, usr))

            perm_layout.addWidget(btn_access)
            perm_layout.addStretch()
            self.user_table.setCellWidget(row, 4, perm_widget)

    def open_add_user_dialog(self):
        """Opens the dialog for creating a new user."""
        dialog = UserDialog(self.session)
        if dialog.exec_() == QDialog.Accepted:
            new_user = dialog.get_user_data()
            try:
                existing = self.session.query(User).filter(
                    (User.username == new_user.username) | (User.email == new_user.email)
                ).first()
                if existing:
                    QMessageBox.warning(self, "Error", "Username or email must be unique.")
                    return
                self.session.add(new_user)
                self.session.commit()
                QMessageBox.information(self, "Success", "User added successfully.")
                logger.info(f"New user added: {new_user.username}")
                self.load_users()
            except IntegrityError:
                self.session.rollback()
                QMessageBox.warning(self, "Error", "Username or email must be unique.")
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.exception("SQL error adding user.")
                QMessageBox.critical(self, "Error", str(e))

    def open_edit_user_dialog(self, usr: User):
        """Opens the dialog to edit an existing user."""
        if usr.username == 'usmanmalikg7867@gmail.com':
            QMessageBox.warning(self, "Not Allowed", "Cannot edit the super-admin.")
            return
        dialog = UserDialog(self.session, usr)
        if dialog.exec_() == QDialog.Accepted:
            updated = dialog.get_user_data()
            try:
                # Check uniqueness
                other = self.session.query(User).filter(User.username == updated.username).first()
                if other and other.id != usr.id:
                    QMessageBox.warning(self, "Error", "Username must be unique.")
                    return
                other_email = self.session.query(User).filter(User.email == updated.email).first()
                if other_email and other_email.id != usr.id:
                    QMessageBox.warning(self, "Error", "Email must be unique.")
                    return
                self.session.commit()
                QMessageBox.information(self, "Success", "User updated.")
                self.load_users()
            except IntegrityError:
                self.session.rollback()
                QMessageBox.warning(self, "Error", "Username or email must be unique.")
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.exception("SQL error editing user.")
                QMessageBox.critical(self, "Error", str(e))

    def delete_user(self, usr: User):
        """Deletes the specified user, after confirmation."""
        if usr.username == 'usmanmalikg7867@gmail.com':
            QMessageBox.warning(self, "Not Allowed", "Cannot delete the super-admin.")
            return
        confirm = QMessageBox.question(
            self, "Delete User",
            f"Are you sure you want to delete '{usr.username}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(usr)
                self.session.commit()
                QMessageBox.information(self, "Success", "User deleted.")
                self.load_users()
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.exception("SQL error deleting user.")
                QMessageBox.critical(self, "Error", str(e))

    def open_permission_assignment(self, usr: User):
        """
        Opens the PermissionAssignmentDialog for the specified user.
        This is relevant only if user.role != admin.
        """
        # Only allow granting views that exist in Main Navigation categories
        allowed = []
        try:
            allowed = sorted(list(self.main_window.get_navigation_view_titles() - {"Logout"}))
        except Exception:
            allowed = []

        dialog = PermissionAssignmentDialog(self.session, usr, allowed_views=allowed, parent=self)
        dialog.exec_()
        # After the dialog, reload users to reflect any changes
        self.load_users()

    def filter_users(self, text: str):
        """Filters the user list by username or role."""
        text = text.lower()
        for row in range(self.user_table.rowCount()):
            user_name = self.user_table.item(row, 0)
            role_name = self.user_table.item(row, 1)
            row_match = False
            if user_name and text in user_name.text().lower():
                row_match = True
            if role_name and text in role_name.text().lower():
                row_match = True
            self.user_table.setRowHidden(row, not row_match)

    def closeEvent(self, event):
        self.session.close()
        event.accept()


class UserDialog(QDialog):
    """Dialog for adding or editing a user (standard fields)."""
    def __init__(self, session, user=None):
        super().__init__()
        self.session = session
        self.user = user
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Edit User" if self.user else "Add User")
        self.setFixedSize(400, 500)

        layout = QVBoxLayout()
        form_layout = QFormLayout()

        # Style
        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
            }
            QLabel {
                font-size: 14px;
            }
            QLineEdit, QComboBox {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;
            }
            QPushButton {
                background-color: #4A637B;
                color: white;
                padding: 10px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2A3B4C;
            }
        """)

        # Username
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Enter username")
        form_layout.addRow("Username:", self.username_input)

        # Email
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Enter email")
        form_layout.addRow("Email:", self.email_input)

        # First Name
        self.first_name_input = QLineEdit()
        self.first_name_input.setPlaceholderText("Enter first name")
        form_layout.addRow("First Name:", self.first_name_input)

        # Last Name
        self.last_name_input = QLineEdit()
        self.last_name_input.setPlaceholderText("Enter last name")
        form_layout.addRow("Last Name:", self.last_name_input)

        # Password
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Enter password")
        self.password_input.setEchoMode(QLineEdit.Password)
        form_layout.addRow("Password:", self.password_input)

        # Confirm Password
        self.confirm_input = QLineEdit()
        self.confirm_input.setPlaceholderText("Confirm password")
        self.confirm_input.setEchoMode(QLineEdit.Password)
        form_layout.addRow("Confirm Password:", self.confirm_input)

        # Role Combo
        self.role_combo = QComboBox()
        # Populate from enum
        for r in UserRoleEnum:
            self.role_combo.addItem(r.value.capitalize(), r)
        form_layout.addRow("Role:", self.role_combo)

        layout.addLayout(form_layout)

        # Dialog buttons
        btn_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self.validate_and_accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self.setLayout(layout)

        if self.user:
            self.load_user_data()

    def load_user_data(self):
        """Load existing user data into form."""
        self.username_input.setText(self.user.username)
        self.email_input.setText(self.user.email or "")
        self.first_name_input.setText(self.user.first_name or "")
        self.last_name_input.setText(self.user.last_name or "")
        # For security, do not display password
        # Set role
        index = 0
        for i in range(self.role_combo.count()):
            enum_val = self.role_combo.itemData(i)
            if enum_val == self.user.role:
                index = i
                break
        self.role_combo.setCurrentIndex(index)

    def validate_and_accept(self):
        # Basic checks
        username = self.username_input.text().strip()
        email = self.email_input.text().strip()
        first_name = self.first_name_input.text().strip()
        last_name = self.last_name_input.text().strip()
        pwd = self.password_input.text()
        pwd2 = self.confirm_input.text()
        role_enum = self.role_combo.currentData()

        if not username or not email or not first_name or not last_name:
            QMessageBox.warning(self, "Input Error", "Fields cannot be empty.")
            return

        if not self.user and not pwd:
            QMessageBox.warning(self, "Input Error", "Password is required for new users.")
            return

        if pwd != pwd2:
            QMessageBox.warning(self, "Input Error", "Passwords do not match.")
            return

        self.accept()

    def get_user_data(self) -> User:
        """Builds a new or updated User object."""
        username = self.username_input.text().strip()
        email = self.email_input.text().strip()
        first_name = self.first_name_input.text().strip()
        last_name = self.last_name_input.text().strip()
        pwd = self.password_input.text()
        role_enum = self.role_combo.currentData()  # e.g. UserRoleEnum.admin

        if self.user:
            self.user.username = username
            self.user.email = email
            self.user.first_name = first_name
            self.user.last_name = last_name
            self.user.role = role_enum
            if pwd:
                self.user.set_password(pwd)
            return self.user
        else:
            from models import User
            new_user = User(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                role=role_enum
            )
            if pwd:
                new_user.set_password(pwd)
            return new_user


class PermissionAssignmentDialog(QDialog):
    """
    A dialog to assign or remove explicit view permissions for non-admin users.
    The user’s final “has_access_to_view” is the union of:
      - role-based permissions in `role_view_permission`, plus
      - user-specific entries in `view_permissions`.
    """
    def __init__(self, session, user, allowed_views=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.user = user
        self.setWindowTitle(f"Permissions for {user.username}")
        self.setFixedSize(500, 450)

        # Only show navigable views (same whitelist as sidebar navigation)
        if allowed_views:
            self.all_possible_views = list(allowed_views)
        else:
            # Safe fallback: minimal set
            self.all_possible_views = [
                "Dashboard",
                "Fast Food Orders",
                "CashBook",
                "Accounts",
                "Sales History",
                "CashBook History",
                "Menu Management",
                "Ingredients & Stock",
                "Payments",
                "Dilay Profits",
                "Banks",
                "Expense",
                "User Management",
                "Business Details",
                "Employee Management",
                "Backup Settings",
                "Expirary",
                "Purchase Orders",
                "Reports",
                "Quick Add/Edit Products",
            ]
        self.init_ui()
        self.load_permissions()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        instructions = QLabel("Check the views to which this user explicitly has access.\n"
                              "Note: Admin role automatically has all, but for non-admin you can override.\n"
                              "Role-based default also applies. Unchecked = no explicit permission.")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # GroupBox for checkboxes
        self.check_group = QGroupBox("Assign Specific Views")
        self.check_layout = QGridLayout()
        self.checkboxes = {}  # Map: view_name -> QCheckBox

        row = 0
        col = 0
        for idx, view_name in enumerate(self.all_possible_views):
            chk = QCheckBox(view_name)
            self.check_layout.addWidget(chk, row, col)
            self.checkboxes[view_name] = chk
            col += 1
            if col >= 2:
                col = 0
                row += 1

        self.check_group.setLayout(self.check_layout)
        layout.addWidget(self.check_group)

        # Buttons
        btn_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self.save_permissions)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
            }
            QLabel {
                font-size: 13px;
                color: #333;
            }
            QCheckBox {
                font-size: 13px;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 6px;
                margin-top: 10px;
                background-color: #fcfcfc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 4px;
                color: #0078d7;
                font-weight: bold;
            }
            QPushButton {
                padding: 8px 14px;
                border: none;
                border-radius: 6px;
                background-color: #0078d7;
                color: white;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #005fa3;
            }
        """)

    def load_permissions(self):
        """Load the user’s existing explicit permissions from `view_permissions` table."""
        # Clear all checkboxes first
        for v in self.checkboxes.values():
            v.setChecked(False)

        # Then, check the ones that user has explicitly
        existing = self.session.query(ViewPermission).filter_by(user_id=self.user.id).all()
        for vp in existing:
            if vp.view_name in self.checkboxes:
                self.checkboxes[vp.view_name].setChecked(True)

    def save_permissions(self):
        """Save the user’s explicit permissions in view_permissions table."""
        # Clear old permissions
        self.session.query(ViewPermission).filter_by(user_id=self.user.id).delete()

        # Insert new ones for all checkboxes that are checked
        for view_name, chk in self.checkboxes.items():
            if chk.isChecked():
                new_vp = ViewPermission(
                    user_id=self.user.id,
                    view_name=view_name
                )
                self.session.add(new_vp)

        try:
            self.session.commit()
            QMessageBox.information(self, "Success", "Permissions updated.")
            self.accept()
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.exception("Error saving permissions.")
            QMessageBox.critical(self, "Error", str(e))
            self.reject()


