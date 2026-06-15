from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QDialog, QFormLayout, QLabel,
    QLineEdit, QComboBox, QMessageBox, QDialogButtonBox, QDateEdit, QHeaderView, QAbstractItemView, QCompleter, QGroupBox, QTextEdit, QSpinBox, QScrollArea, QSizePolicy, QFrame, QCheckBox, QInputDialog
)
from PyQt5.QtCore import Qt, QDate, QStringListModel, QSizeF
from PyQt5.QtGui import QFont, QColor, QLinearGradient, QBrush, QPalette, QIcon, QPixmap, QPainter, QPainterPath, QTextDocument
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo
from models import SessionLocal, Student, Course, StudentCourseRegistration, CompanyDetails
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta, date
from functools import partial
import json
import re

class StudentManagementView(QWidget):
    def __init__(self, session=None, main_window=None, parent=None):
        super().__init__(parent)
        self.session = session or SessionLocal()
        self.main_window = main_window
        self.setWindowTitle("Student Management")
        self.setMinimumWidth(1100)
        # Professional compact style (matching banks_view)
        self.setStyleSheet("""
            QWidget {
                background-color: #f8fafc;
                font-family: 'Arial', sans-serif;
                color: #333;
            }
            QLabel {
                font-size: 15px;
                color: #2C3E50;
            }
            QLineEdit, QDateEdit {
                padding: 6px;
                border: 1px solid #d1d5db;
                border-radius: 5px;
                background-color: #ffffff;
                font-size: 13px;
            }
            QPushButton {
                padding: 6px 14px;
                border-radius: 5px;
                background-color: #4CAF50;
                color: white;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #e5e7eb;
                font-size: 12px;
                border: 1px solid #e5e7eb;
            }
            QHeaderView::section {
                background-color: #2c3e50;
                color: white;
                font-size: 13px;
                padding: 5px;
                border: 1px solid #d1d5db;
            }
            QTableWidget::item {
                padding: 4px;
            }
            QTableWidget::item:selected {
                background-color: #f0fdf4;
                color: #1E3A8A;
            }
            QGroupBox {
                border: 1px solid #d1d5db;
                border-radius: 8px;
                padding: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                font-size: 15px;
                font-weight: bold;
                color: #1F2937;
            }
        """)
        self.init_ui()
        self.load_students()

    def _main_styles(self):
        return """
        QWidget {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #e0eafc, stop:1 #cfdef3);
            font-family: 'Segoe UI', Arial, sans-serif;
            color: #222;
        }
        QTableWidget {
            background: #fff;
            alternate-background-color: #f7fafd;
            border-radius: 18px;
            font-size: 15px;
            border: 2px solid #36d1c4;
            
        }
        QHeaderView::section {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #36d1c4, stop:1 #5b86e5);
            color: white;
            font-weight: bold;
            font-size: 16px;
            border-radius: 8px;
            padding: 10px;
        }
        QPushButton {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #5b86e5, stop:1 #36d1c4);
            color: white;
            border-radius: 12px;
            padding: 10px 22px;
            font-size: 16px;
            font-weight: bold;
            
            
        }
        QPushButton:hover {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #36d1c4, stop:1 #5b86e5);
        }
        QLineEdit, QComboBox, QDateEdit {
            border: 2px solid #5b86e5;
            border-radius: 10px;
            padding: 10px;
            font-size: 16px;
            background: #f7fafd;
        }
        QGroupBox {
            border: 2.5px solid #36d1c4;
            border-radius: 16px;
            margin-top: 16px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f7fafd, stop:1 #e0eafc);
            
            padding: 18px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 10px;
            font-size: 19px;
            font-weight: bold;
            color: #36d1c4;
        }
        QLabel {
            font-size: 15px;
        }
        """

    def init_ui(self):
        layout = QVBoxLayout(self)
        # Header
        title_label = QLabel("Student Management")
        title_label.setFont(QFont("Segoe UI", 28, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #36d1c4; margin-bottom: 10px;")
        layout.addWidget(title_label)

        # Category Filter Buttons
        cat_filter_layout = QHBoxLayout()
        self.all_cat_btn = QPushButton("All")
        self.morning_btn = QPushButton("Morning Active")
        self.evening_btn = QPushButton("Evening Active")
        self.night_btn = QPushButton("Night Active")
        self.passout_btn = QPushButton("Passout")
        for btn in [self.all_cat_btn, self.morning_btn, self.evening_btn, self.night_btn, self.passout_btn]:
            btn.setCheckable(True)
            btn.setMinimumWidth(140)
            btn.setMinimumHeight(24)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setStyleSheet("padding:4px 8px;font-size:12px;border-radius:5px;background-color:#2c3e50;color:white;")
            cat_filter_layout.addWidget(btn, stretch=1)
        self.cat_filter_status = 'all'
        self.all_cat_btn.clicked.connect(lambda: self.set_cat_filter('all'))
        self.morning_btn.clicked.connect(lambda: self.set_cat_filter('morning'))
        self.evening_btn.clicked.connect(lambda: self.set_cat_filter('evening'))
        self.night_btn.clicked.connect(lambda: self.set_cat_filter('night'))
        self.passout_btn.clicked.connect(lambda: self.set_cat_filter('passout'))
        layout.addLayout(cat_filter_layout)
        layout.addSpacing(8)

        # Create the student table before any use
        self.student_table = QTableWidget()
        self.student_table.setColumnCount(9)
        self.student_table.setHorizontalHeaderLabels([
            "ID", "Name", "Contact", "Course", "Duration (months)", "Fee", "Advance Fee", "Remaining Fee", "Actions"
        ])

        # Search Bar
        search_layout = QHBoxLayout()
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search by student name, contact, or course...")
        self.search_bar.setMinimumHeight(36)
        self.search_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search_bar.textChanged.connect(self.filter_students)
        search_layout.addWidget(QLabel("Search:"))
        search_layout.addWidget(self.search_bar, stretch=1)
        layout.addLayout(search_layout)

        # Filter Buttons
        filter_layout = QHBoxLayout()
        self.all_btn = QPushButton("All")
        self.active_btn = QPushButton("Active")
        self.passout_btn = QPushButton("Pass Out")
        filter_layout.setSpacing(12)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        for btn in [self.all_btn, self.active_btn, self.passout_btn]:
            btn.setCheckable(True)
            btn.setMinimumWidth(120)
            btn.setMinimumHeight(24)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setStyleSheet("padding:4px 8px;font-size:12px;border-radius:5px;background-color:#2c3e50;color:white;")
            filter_layout.addWidget(btn, stretch=1)
        self.all_btn.setChecked(True)
        self.filter_status = 'all'
        self.all_btn.clicked.connect(lambda: self.set_filter('all'))
        self.active_btn.clicked.connect(lambda: self.set_filter('active'))
        self.passout_btn.clicked.connect(lambda: self.set_filter('passout'))
        layout.addLayout(filter_layout)

        # Attendance and Student List View Buttons
        top_btn_layout = QHBoxLayout()
        self.open_attendance_view_btn = QPushButton(QIcon.fromTheme("view-calendar"), "Attendance Management")
        self.open_attendance_view_btn.clicked.connect(self.open_attendance_management_view)
        top_btn_layout.setSpacing(12)
        top_btn_layout.setContentsMargins(0, 0, 0, 0)
        self.open_attendance_view_btn.setMinimumWidth(200)
        self.open_attendance_view_btn.setMinimumHeight(24)
        self.open_attendance_view_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.open_student_list_view_btn = QPushButton(QIcon.fromTheme("view-list-details"), "Student List View")
        self.open_student_list_view_btn.clicked.connect(self.open_student_list_view)
        self.open_student_list_view_btn.setMinimumWidth(200)
        self.open_student_list_view_btn.setMinimumHeight(24)
        self.open_student_list_view_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        top_btn_layout.addWidget(self.open_attendance_view_btn, stretch=1)
        top_btn_layout.addWidget(self.open_student_list_view_btn, stretch=1)
        layout.addLayout(top_btn_layout)

        # Table in a scroll area for responsiveness
        table_scroll = QScrollArea()
        table_scroll.setWidgetResizable(True)
        table_scroll.setFrameShape(QFrame.NoFrame)
        table_scroll.setContentsMargins(0, 0, 0, 0)
        table_container = QWidget()
        table_container_layout = QVBoxLayout(table_container)
        table_container_layout.setContentsMargins(0, 0, 0, 0)
        table_container_layout.addWidget(self.student_table)
        table_scroll.setWidget(table_container)
        layout.addWidget(table_scroll, stretch=1)
        self.student_table.setMinimumHeight(300)
        self.student_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.student_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.student_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        # Compact table and font settings
        compact_row_height = 40
        compact_font = QFont("Segoe UI", 10)
        self.student_table.setFont(compact_font)
        self.student_table.verticalHeader().setDefaultSectionSize(compact_row_height)
        # Set row height for all rows after loading students
        # (also add this in load_students)

        # Action Buttons
        button_layout = QHBoxLayout()
        add_button = QPushButton(QIcon.fromTheme("list-add"), "Add Student")
        add_button.clicked.connect(self.open_add_student_dialog)
        edit_button = QPushButton(QIcon.fromTheme("document-edit"), "Edit Student")
        edit_button.clicked.connect(self.open_edit_student_dialog)
        register_button = QPushButton(QIcon.fromTheme("list-add-user"), "Register for Course")
        register_button.clicked.connect(self.open_register_course_dialog)
        refresh_button = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh")
        refresh_button.clicked.connect(self.load_students)
        button_layout.setSpacing(12)
        button_layout.setContentsMargins(0, 0, 0, 0)
        for btn in [add_button, edit_button, register_button, refresh_button]:
            btn.setMinimumHeight(24)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button_layout.addWidget(btn, stretch=1)
        layout.addLayout(button_layout)

    def set_filter(self, status):
        self.filter_status = status
        self.all_btn.setChecked(status == 'all')
        self.active_btn.setChecked(status == 'active')
        self.passout_btn.setChecked(status == 'passout')
        self.load_students()

    def set_cat_filter(self, cat):
        self.cat_filter_status = cat
        self.all_cat_btn.setChecked(cat == 'all')
        self.morning_btn.setChecked(cat == 'morning')
        self.evening_btn.setChecked(cat == 'evening')
        self.night_btn.setChecked(cat == 'night')
        self.passout_btn.setChecked(cat == 'passout')
        self.load_students()

    def load_students(self):
        self.student_table.setRowCount(0)
        registrations = self.session.query(StudentCourseRegistration).all()
        today = date.today()
        # Normalize any truncated category values in the DB
        for reg in registrations:
            if reg.category and reg.category.startswith('mornin'):
                reg.category = 'morning'
            elif reg.category and reg.category.startswith('evenin'):
                reg.category = 'evening'
            elif reg.category and reg.category.startswith('night'):
                reg.category = 'night'
        self.session.commit()
        row_idx = 0
        for reg in registrations:
            # Debug: print all relevant dates
            print(f"DEBUG: Student {reg.student.name}, Course {reg.course.name if reg.course else ''}")
            print(f"  reg.start_date: {reg.start_date}")
            print(f"  reg.student.date_of_birth: {reg.student.date_of_birth}")
            print(f"  reg.student.registration_date: {reg.student.registration_date}")
            # Calculate days remaining as: (duration in days) - (days since registration)
            if reg.start_date and reg.course:
                start_date = reg.start_date.date() if hasattr(reg.start_date, 'date') else reg.start_date
                today = date.today()
                days_since_registration = (today - start_date).days
                total_duration_days = reg.course.duration_months * 30
                new_days_remaining = total_duration_days - days_since_registration
                print(f"  start_date used: {start_date}")
                print(f"  today: {today}")
                print(f"  days_since_registration: {days_since_registration}")
                print(f"  total_duration_days: {total_duration_days}")
                print(f"  new_days_remaining: {new_days_remaining}")
                if new_days_remaining < 0:
                    new_days_remaining = 0
                if reg.days_remaining != new_days_remaining:
                    reg.days_remaining = new_days_remaining
                    self.session.commit()
            # Filter logic
            if self.filter_status == 'active' and reg.days_remaining == 0:
                continue
            if self.filter_status == 'passout' and reg.days_remaining > 0:
                continue
            # Category filter logic
            if hasattr(self, 'cat_filter_status'):
                print(f"DEBUG: reg.category={reg.category}, filter={self.cat_filter_status}")
                if self.cat_filter_status == 'all':
                    if reg.days_remaining == 0:
                        continue
                elif self.cat_filter_status in ['morning', 'evening', 'night']:
                    if reg.category != self.cat_filter_status or reg.days_remaining == 0:
                        continue
                elif self.cat_filter_status == 'passout':
                    if reg.days_remaining > 0:
                        continue
            self.student_table.insertRow(row_idx)
            self.student_table.setItem(row_idx, 0, QTableWidgetItem(str(reg.student.id)))
            self.student_table.setItem(row_idx, 1, QTableWidgetItem(reg.student.name))
            self.student_table.setItem(row_idx, 2, QTableWidgetItem(reg.student.contact or ""))
            self.student_table.setItem(row_idx, 3, QTableWidgetItem(reg.course.name if reg.course else ""))
            self.student_table.setItem(row_idx, 4, QTableWidgetItem(str(reg.course.duration_months) if reg.course else ""))
            self.student_table.setItem(row_idx, 5, QTableWidgetItem(str(reg.course.fee) if reg.course else ""))
            self.student_table.setItem(row_idx, 6, QTableWidgetItem(str(reg.advance_fee)))
            self.student_table.setItem(row_idx, 7, QTableWidgetItem(str(reg.remaining_fee)))
            # Actions (colored text buttons, 2x size)
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.setSpacing(4)
            # Edit button
            edit_btn = QPushButton("E")
            edit_btn.setToolTip("Edit Student")
            edit_btn.setFixedSize(48, 48)
            edit_btn.setStyleSheet("border:none;background:transparent;font-size:28px;font-weight:bold;color:#1976d2;")
            # View button
            view_btn = QPushButton("V")
            view_btn.setToolTip("View Details")
            view_btn.setFixedSize(48, 48)
            view_btn.setStyleSheet("border:none;background:transparent;font-size:28px;font-weight:bold;color:#43a047;")
            # Payment button
            payment_btn = QPushButton("P")
            payment_btn.setToolTip("Receive Fee")
            payment_btn.setFixedSize(48, 48)
            payment_btn.setStyleSheet("border:none;background:transparent;font-size:28px;font-weight:bold;color:#ff9800;")
            # Connect to actual logic
            edit_btn.clicked.connect(partial(self.open_edit_student_dialog_for_reg, reg))
            view_btn.clicked.connect(partial(self.open_student_details_dialog, reg))
            payment_btn.clicked.connect(partial(self.receive_fee_dialog, reg))
            action_layout.addWidget(edit_btn)
            action_layout.addWidget(view_btn)
            action_layout.addWidget(payment_btn)
            self.student_table.setCellWidget(row_idx, 8, action_widget)
            # Add certificate status and issue button for passout students
            if self.filter_status == 'passout' or self.cat_filter_status == 'passout':
                cert_status = 'Issued' if reg.student.certificate_received else 'Not Issued'
                cert_btn = QPushButton('Issue Certificate' if not reg.student.certificate_received else 'View Certificate')
                cert_btn.setEnabled(not reg.student.certificate_received)
                cert_btn.clicked.disconnect()
                cert_btn.clicked.connect(lambda _, s=reg.student, r=reg: self.try_issue_certificate(s, r))
                self.student_table.setCellWidget(row_idx, 9, cert_btn)
                self.student_table.setItem(row_idx, 8, QTableWidgetItem(cert_status))
            row_idx += 1
        for row in range(self.student_table.rowCount()):
            self.student_table.setRowHeight(row, 40)

    def filter_students(self):
        search_text = self.search_bar.text().lower()
        for row in range(self.student_table.rowCount()):
            match = False
            for col in [1, 2, 3]:  # Name, Contact, Course
                item = self.student_table.item(row, col)
                if item and search_text in item.text().lower():
                    match = True
                    break
            self.student_table.setRowHidden(row, not match)

    def open_add_student_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Student")
        dialog.setMinimumWidth(800)
        dialog.setMinimumHeight(600)
        dialog.setSizeGripEnabled(True)
        main_layout = QHBoxLayout(dialog)
        # --- Left Column: Personal & Guardian Info ---
        left_layout = QVBoxLayout()
        # Personal Info
        personal_group = QGroupBox("Personal Information")
        personal_form = QFormLayout(personal_group)
        name_edit = QLineEdit()
        father_name_edit = QLineEdit()
        cnic_edit = QLineEdit()
        dob_edit = QDateEdit()
        dob_edit.setCalendarPopup(True)
        dob_edit.setDate(QDate.currentDate())
        gender_edit = QComboBox(); gender_edit.addItems(["Male", "Female", "Other"])
        religion_edit = QLineEdit()
        mobile_edit = QLineEdit()
        whatsapp_edit = QLineEdit()
        email_edit = QLineEdit()
        address_edit = QLineEdit()
        personal_form.addRow("Name", name_edit)
        personal_form.addRow("Father Name", father_name_edit)
        personal_form.addRow("C.N.I.C/B-Form", cnic_edit)
        personal_form.addRow("D.O.B", dob_edit)
        personal_form.addRow("Gender", gender_edit)
        personal_form.addRow("Religion", religion_edit)
        personal_form.addRow("Mobile #", mobile_edit)
        personal_form.addRow("Whatsapp #", whatsapp_edit)
        personal_form.addRow("Email", email_edit)
        personal_form.addRow("Address", address_edit)
        left_layout.addWidget(personal_group)
        # Guardian Info
        guardian_group = QGroupBox("Father / Guardian Information")
        guardian_form = QFormLayout(guardian_group)
        guardian_name_edit = QLineEdit()
        guardian_form.addRow("Father / Guardian Name", guardian_name_edit)
        left_layout.addWidget(guardian_group)
        # --- Right Column: Photo, Session, Academic Table ---
        right_layout = QVBoxLayout()
        # Photo
        photo_group = QGroupBox()
        photo_layout = QVBoxLayout(photo_group)
        photo_label = QLabel("Photo")
        photo_label.setAlignment(Qt.AlignCenter)
        photo_label.setFixedSize(160, 180)
        photo_label.setStyleSheet("border: 1.5px solid #888; background: #fafbfc;")
        upload_btn = QPushButton("Upload Photo")
        photo_path = {'path': None}
        def upload_photo():
            from PyQt5.QtWidgets import QFileDialog
            file, _ = QFileDialog.getOpenFileName(dialog, "Select Photo", "", "Images (*.png *.jpg *.jpeg *.bmp)")
            if file:
                pixmap = QPixmap(file).scaled(160, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                photo_label.setPixmap(pixmap)
                photo_path['path'] = file
        upload_btn.clicked.connect(upload_photo)
        photo_layout.addWidget(photo_label)
        photo_layout.addWidget(upload_btn)
        right_layout.addWidget(photo_group)
        # Session
        session_group = QGroupBox("Session")
        session_layout = QHBoxLayout(session_group)
        morning_cb = QCheckBox("Morning")
        afternoon_cb = QCheckBox("Afternoon")
        evening_cb = QCheckBox("Evening")
        session_layout.addWidget(morning_cb)
        session_layout.addWidget(afternoon_cb)
        session_layout.addWidget(evening_cb)
        right_layout.addWidget(session_group)
        # Academic Details Table
        academic_group = QGroupBox("Student's Academic Detail (If any Previous Experience/Course)")
        academic_layout = QVBoxLayout(academic_group)
        academic_table = QTableWidget(3, 6)
        academic_table.setHorizontalHeaderLabels(["Course/Education", "Board", "Duration", "Obtained Marks", "Total Marks", "Year"])
        academic_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        academic_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        academic_layout.addWidget(academic_table)
        # Add/Remove Row Buttons
        row_btn_layout = QHBoxLayout()
        add_row_btn = QPushButton("Add Row")
        remove_row_btn = QPushButton("Remove Row")
        def add_row():
            academic_table.insertRow(academic_table.rowCount())
        def remove_row():
            if academic_table.rowCount() > 0:
                academic_table.removeRow(academic_table.rowCount()-1)
        add_row_btn.clicked.connect(add_row)
        remove_row_btn.clicked.connect(remove_row)
        row_btn_layout.addWidget(add_row_btn)
        row_btn_layout.addWidget(remove_row_btn)
        academic_layout.addLayout(row_btn_layout)
        right_layout.addWidget(academic_group)
        # --- Certificate Info ---
        certificate_group = QGroupBox("Certificate Information")
        certificate_form = QFormLayout(certificate_group)
        cert_received_cb = QCheckBox("Certificate Received")
        cert_type_combo = QComboBox(); cert_type_combo.addItems(["None", "Us", "Higher Academy"])
        cert_issuer_edit = QLineEdit()
        cert_type_combo.setEnabled(False)
        cert_issuer_edit.setEnabled(False)
        def on_cert_received_changed(state):
            enabled = cert_received_cb.isChecked()
            cert_type_combo.setEnabled(enabled)
            cert_issuer_edit.setEnabled(enabled)
        cert_received_cb.stateChanged.connect(on_cert_received_changed)
        certificate_form.addRow(cert_received_cb)
        certificate_form.addRow("Certificate Type", cert_type_combo)
        certificate_form.addRow("Certificate Issuer", cert_issuer_edit)
        right_layout.addWidget(certificate_group)
        # --- Assemble Layouts ---
        main_layout.addLayout(left_layout, 2)
        main_layout.addLayout(right_layout, 3)
        # --- Dialog Buttons ---
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        main_layout.addWidget(buttons, alignment=Qt.AlignBottom)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dialog.setLayout(main_layout)
        if dialog.exec_() == QDialog.Accepted:
            # Serialize academic details table
            academic_data = []
            for row in range(academic_table.rowCount()):
                row_data = {}
                for col, key in enumerate(["course_education", "board", "duration", "obtained_marks", "total_marks", "year"]):
                    item = academic_table.item(row, col)
                    row_data[key] = item.text() if item else ""
                # Only add if at least one field is filled
                if any(row_data.values()):
                    academic_data.append(row_data)
            academic_json = json.dumps(academic_data)
            # Save student info with all fields
            student = Student(
                name=name_edit.text(),
                father_name=father_name_edit.text(),
                cnic=cnic_edit.text(),
                gender=gender_edit.currentText(),
                religion=religion_edit.text(),
                contact=mobile_edit.text(),
                whatsapp=whatsapp_edit.text(),
                email=email_edit.text(),
                address=address_edit.text(),
                guardian_name=guardian_name_edit.text(),
                date_of_birth=dob_edit.date().toPyDate(),
                registration_date=date.today(),
                photo_path=photo_path['path'],
                academic_details=academic_json,
                session_morning=morning_cb.isChecked(),
                session_afternoon=afternoon_cb.isChecked(),
                session_evening=evening_cb.isChecked(),
                # Certificate fields
                certificate_received=cert_received_cb.isChecked(),
                certificate_type=(cert_type_combo.currentText() if cert_received_cb.isChecked() else None),
                certificate_issuer=(cert_issuer_edit.text() if cert_received_cb.isChecked() else None)
            )
            self.session.add(student)
            self.session.commit()
            self.load_students()

    def open_edit_student_dialog(self):
        row = self.student_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select a student to edit.")
            return
        student_id = int(self.student_table.item(row, 0).text())
        student = self.session.query(Student).get(student_id)
        if not student:
            QMessageBox.warning(self, "Not Found", "Student not found.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Student")
        dialog.setMinimumWidth(800)
        dialog.setMinimumHeight(600)
        dialog.setSizeGripEnabled(True)
        main_layout = QHBoxLayout(dialog)
        # --- Left Column: Personal & Guardian Info ---
        left_layout = QVBoxLayout()
        personal_group = QGroupBox("Personal Information")
        personal_form = QFormLayout(personal_group)
        name_edit = QLineEdit(student.name)
        father_name_edit = QLineEdit(student.father_name or "")
        cnic_edit = QLineEdit(student.cnic or "")
        dob_edit = QDateEdit()
        dob_edit.setCalendarPopup(True)
        dob = student.date_of_birth or date.today()
        dob_edit.setDate(QDate(dob.year, dob.month, dob.day))
        gender_edit = QComboBox(); gender_edit.addItems(["Male", "Female", "Other"])
        if student.gender:
            idx = gender_edit.findText(student.gender)
            if idx >= 0:
                gender_edit.setCurrentIndex(idx)
        religion_edit = QLineEdit(student.religion or "")
        mobile_edit = QLineEdit(student.contact or "")
        whatsapp_edit = QLineEdit(student.whatsapp or "")
        email_edit = QLineEdit(student.email or "")
        address_edit = QLineEdit(student.address or "")
        personal_form.addRow("Name", name_edit)
        personal_form.addRow("Father Name", father_name_edit)
        personal_form.addRow("C.N.I.C/B-Form", cnic_edit)
        personal_form.addRow("D.O.B", dob_edit)
        personal_form.addRow("Gender", gender_edit)
        personal_form.addRow("Religion", religion_edit)
        personal_form.addRow("Mobile #", mobile_edit)
        personal_form.addRow("Whatsapp #", whatsapp_edit)
        personal_form.addRow("Email", email_edit)
        personal_form.addRow("Address", address_edit)
        left_layout.addWidget(personal_group)
        guardian_group = QGroupBox("Father / Guardian Information")
        guardian_form = QFormLayout(guardian_group)
        guardian_name_edit = QLineEdit(student.guardian_name or "")
        guardian_form.addRow("Father / Guardian Name", guardian_name_edit)
        left_layout.addWidget(guardian_group)
        # --- Right Column: Photo, Session, Academic Table ---
        right_layout = QVBoxLayout()
        photo_group = QGroupBox()
        photo_layout = QVBoxLayout(photo_group)
        photo_label = QLabel("Photo")
        photo_label.setAlignment(Qt.AlignCenter)
        photo_label.setFixedSize(160, 180)
        photo_label.setStyleSheet("border: 1.5px solid #888; background: #fafbfc;")
        if student.photo_path:
            try:
                pixmap = QPixmap(student.photo_path).scaled(160, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                photo_label.setPixmap(pixmap)
            except Exception:
                photo_label.setText("No Photo")
        upload_btn = QPushButton("Upload Photo")
        photo_path = {'path': student.photo_path}
        def upload_photo():
            from PyQt5.QtWidgets import QFileDialog
            file, _ = QFileDialog.getOpenFileName(dialog, "Select Photo", "", "Images (*.png *.jpg *.jpeg *.bmp)")
            if file:
                pixmap = QPixmap(file).scaled(160, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                photo_label.setPixmap(pixmap)
                photo_path['path'] = file
        upload_btn.clicked.connect(upload_photo)
        photo_layout.addWidget(photo_label)
        photo_layout.addWidget(upload_btn)
        right_layout.addWidget(photo_group)
        session_group = QGroupBox("Session")
        session_layout = QHBoxLayout(session_group)
        morning_cb = QCheckBox("Morning")
        afternoon_cb = QCheckBox("Afternoon")
        evening_cb = QCheckBox("Evening")
        morning_cb.setChecked(student.session_morning)
        afternoon_cb.setChecked(student.session_afternoon)
        evening_cb.setChecked(student.session_evening)
        session_layout.addWidget(morning_cb)
        session_layout.addWidget(afternoon_cb)
        session_layout.addWidget(evening_cb)
        right_layout.addWidget(session_group)
        academic_group = QGroupBox("Student's Academic Detail (If any Previous Experience/Course)")
        academic_layout = QVBoxLayout(academic_group)
        import json
        academic_data = []
        if student.academic_details:
            try:
                academic_data = json.loads(student.academic_details)
            except Exception:
                academic_data = []
        academic_table = QTableWidget(max(3, len(academic_data)), 6)
        academic_table.setHorizontalHeaderLabels(["Course/Education", "Board", "Duration", "Obtained Marks", "Total Marks", "Year"])
        academic_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        academic_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        for row, row_data in enumerate(academic_data):
            for col, key in enumerate(["course_education", "board", "duration", "obtained_marks", "total_marks", "year"]):
                academic_table.setItem(row, col, QTableWidgetItem(row_data.get(key, "")))
        academic_layout.addWidget(academic_table)
        row_btn_layout = QHBoxLayout()
        add_row_btn = QPushButton("Add Row")
        remove_row_btn = QPushButton("Remove Row")
        def add_row():
            academic_table.insertRow(academic_table.rowCount())
        def remove_row():
            if academic_table.rowCount() > 0:
                academic_table.removeRow(academic_table.rowCount()-1)
        add_row_btn.clicked.connect(add_row)
        remove_row_btn.clicked.connect(remove_row)
        row_btn_layout.addWidget(add_row_btn)
        row_btn_layout.addWidget(remove_row_btn)
        academic_layout.addLayout(row_btn_layout)
        right_layout.addWidget(academic_group)
        # --- Certificate Info ---
        certificate_group = QGroupBox("Certificate Information")
        certificate_form = QFormLayout(certificate_group)
        cert_received_cb = QCheckBox("Certificate Received")
        cert_type_combo = QComboBox(); cert_type_combo.addItems(["None", "Us", "Higher Academy"])
        cert_issuer_edit = QLineEdit()
        # Load certificate info from student
        if student.certificate_received:
            cert_received_cb.setChecked(True)
            cert_type_combo.setEnabled(True)
            cert_issuer_edit.setEnabled(True)
            idx = cert_type_combo.findText(student.certificate_type or "None")
            if idx >= 0:
                cert_type_combo.setCurrentIndex(idx)
            cert_issuer_edit.setText(student.certificate_issuer or "")
        else:
            cert_received_cb.setChecked(False)
            cert_type_combo.setCurrentIndex(0)
            cert_type_combo.setEnabled(False)
            cert_issuer_edit.setEnabled(False)
            cert_issuer_edit.setText("")
        # Prevent certificate for non-passout students
        def on_cert_received_changed_restrict(state):
            # Find registration for this student
            reg = self.session.query(StudentCourseRegistration).filter_by(student_id=student.id).order_by(StudentCourseRegistration.id.desc()).first()
            # Only show warning if checking and not passout
            if state == Qt.Checked and reg and reg.days_remaining > 0:
                QMessageBox.warning(dialog, "Cannot Issue Certificate", f"This student is not pass out yet. Days remaining: {reg.days_remaining}")
                cert_received_cb.blockSignals(True)
                cert_received_cb.setChecked(False)
                cert_received_cb.blockSignals(False)
                cert_type_combo.setEnabled(False)
                cert_issuer_edit.setEnabled(False)
                return
            enabled = cert_received_cb.isChecked()
            cert_type_combo.setEnabled(enabled)
            cert_issuer_edit.setEnabled(enabled)
        cert_received_cb.stateChanged.connect(on_cert_received_changed_restrict)
        certificate_form.addRow(cert_received_cb)
        certificate_form.addRow("Certificate Type", cert_type_combo)
        certificate_form.addRow("Certificate Issuer", cert_issuer_edit)
        right_layout.addWidget(certificate_group)
        main_layout.addLayout(left_layout, 2)
        main_layout.addLayout(right_layout, 3)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        main_layout.addWidget(buttons, alignment=Qt.AlignBottom)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dialog.setLayout(main_layout)
        if dialog.exec_() == QDialog.Accepted:
            # Serialize academic details table
            academic_data = []
            for row in range(academic_table.rowCount()):
                row_data = {}
                for col, key in enumerate(["course_education", "board", "duration", "obtained_marks", "total_marks", "year"]):
                    item = academic_table.item(row, col)
                    row_data[key] = item.text() if item else ""
                if any(row_data.values()):
                    academic_data.append(row_data)
            academic_json = json.dumps(academic_data)
            student.name = name_edit.text()
            student.father_name = father_name_edit.text()
            student.cnic = cnic_edit.text()
            student.gender = gender_edit.currentText()
            student.religion = religion_edit.text()
            student.contact = mobile_edit.text()
            student.whatsapp = whatsapp_edit.text()
            student.email = email_edit.text()
            student.address = address_edit.text()
            student.guardian_name = guardian_name_edit.text()
            student.date_of_birth = dob_edit.date().toPyDate()
            student.photo_path = photo_path['path']
            student.academic_details = academic_json
            student.session_morning = morning_cb.isChecked()
            student.session_afternoon = afternoon_cb.isChecked()
            student.session_evening = evening_cb.isChecked()
            # Certificate fields
            student.certificate_received = cert_received_cb.isChecked()
            student.certificate_type = cert_type_combo.currentText() if cert_received_cb.isChecked() else None
            student.certificate_issuer = cert_issuer_edit.text() if cert_received_cb.isChecked() else None
            self.session.commit()
            self.load_students()

    def open_register_course_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Register Student for Course")
        dialog.setMinimumWidth(400)
        dialog.setSizeGripEnabled(True)
        form = QFormLayout(dialog)
        # Searchable student combo
        students = self.session.query(Student).all()
        student_combo = QComboBox()
        student_combo.setEditable(True)
        student_names = [f"{s.name} (ID: {s.id})" for s in students]
        student_combo.addItems(student_names)
        completer = QCompleter(student_names)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        student_combo.setCompleter(completer)
        student_map = {f"{s.name} (ID: {s.id})": s for s in students}
        # Course combo
        courses = self.session.query(Course).all()
        course_combo = QComboBox()
        course_names = [f"{c.name} (ID: {c.id})" for c in courses]
        course_combo.addItems(course_names)
        course_map = {f"{c.name} (ID: {c.id})": c for c in courses}
        # Category combo
        category_combo = QComboBox()
        category_combo.addItems(["morning", "evening", "night"])
        form.addRow("Student", student_combo)
        form.addRow("Course", course_combo)
        form.addRow("Category", category_combo)
        advance_fee_edit = QLineEdit()
        advance_fee_edit.setText("0")
        leave_days_edit = QLineEdit()
        leave_days_edit.setText("0")
        start_date_edit = QDateEdit()
        start_date_edit.setCalendarPopup(True)
        start_date_edit.setDate(QDate.currentDate())
        form.addRow("Start Date", start_date_edit)
        form.addRow("Advance Fee", advance_fee_edit)
        form.addRow("Leave Days", leave_days_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        if dialog.exec_() == QDialog.Accepted:
            student = student_map[student_combo.currentText()]
            course = course_map[course_combo.currentText()]
            # Prevent duplicate registration
            existing = self.session.query(StudentCourseRegistration).filter_by(student_id=student.id, course_id=course.id).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Registration", f"{student.name} is already registered for {course.name}.")
                return
            advance_fee = float(advance_fee_edit.text())
            leave_days = int(leave_days_edit.text())
            start_date = start_date_edit.date().toPyDate()
            category = category_combo.currentText()
            remaining_fee = course.fee - advance_fee
            days_remaining = course.duration_months * 30  # Approximate
            reg = StudentCourseRegistration(
                student_id=student.id,
                course_id=course.id,
                start_date=start_date,
                advance_fee=advance_fee,
                remaining_fee=remaining_fee,
                leave_days=leave_days,
                days_remaining=days_remaining,
                category=category
            )
            self.session.add(reg)
            self.session.commit()
            self.load_students()

    def open_student_details_dialog(self, reg):
        from models import StudentAttendance
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Student Details - {reg.student.name}")
        dialog.setMinimumWidth(600)
        dialog.setSizeGripEnabled(True)
        # Use a scroll area for the dialog content
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        # Student Info
        info_group = QGroupBox("Student Info")
        info_layout = QFormLayout(info_group)
        info_layout.addRow("Name:", QLabel(reg.student.name))
        info_layout.addRow("Contact:", QLabel(reg.student.contact or ""))
        info_layout.addRow("Address:", QLabel(reg.student.address or ""))
        info_layout.addRow("Date of Birth:", QLabel(str(reg.student.date_of_birth)))
        info_layout.addRow("Registration Date:", QLabel(str(reg.student.registration_date)))
        # Display additional fields if present
        student = reg.student
        def add_info(label, value):
            info_layout.addRow(label, QLabel(str(value) if value else 'N/A'))
        add_info("Father Name:", getattr(student, 'father_name', None))
        add_info("C.N.I.C/B-Form:", getattr(student, 'cnic', None))
        add_info("Gender:", getattr(student, 'gender', None))
        add_info("Religion:", getattr(student, 'religion', None))
        add_info("Whatsapp #:", getattr(student, 'whatsapp', None))
        add_info("Email:", getattr(student, 'email', None))
        add_info("Guardian Name:", getattr(student, 'guardian_name', None))
        # Session info (morning/evening)
        session_str = []
        if getattr(student, 'session_morning', None):
            session_str.append('Morning')
        if getattr(student, 'session_afternoon', None):
            session_str.append('Afternoon')
        if getattr(student, 'session_evening', None):
            session_str.append('Evening')
        info_layout.addRow("Session:", QLabel(", ".join(session_str) if session_str else 'N/A'))
        # Photo (display at top right)
        if getattr(reg.student, 'photo_path', None):
            photo_label = QLabel()
            photo_label.setFixedSize(120, 140)
            photo_label.setAlignment(Qt.AlignCenter)
            try:
                pixmap = QPixmap(reg.student.photo_path).scaled(120, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                photo_label.setPixmap(pixmap)
            except Exception:
                photo_label.setText("No Photo")
            info_layout.addRow("Photo:", photo_label)
        layout.addWidget(info_group)
        # Course Info
        course_group = QGroupBox("Course Info")
        course_layout = QFormLayout(course_group)
        course_layout.addRow("Course:", QLabel(reg.course.name if reg.course else ""))
        course_layout.addRow("Duration (months):", QLabel(str(reg.course.duration_months) if reg.course else ""))
        course_layout.addRow("Fee:", QLabel(str(reg.course.fee) if reg.course else ""))
        course_layout.addRow("Advance Fee:", QLabel(str(reg.advance_fee)))
        course_layout.addRow("Remaining Fee:", QLabel(str(reg.remaining_fee)))
        course_layout.addRow("Leave Days:", QLabel(str(reg.leave_days)))
        course_layout.addRow("Days Remaining:", QLabel(str(reg.days_remaining)))
        layout.addWidget(course_group)
        # Attendance Summary
        att_group = QGroupBox("Attendance Summary")
        att_layout = QFormLayout(att_group)
        total_days = reg.course.duration_months * 30 if reg.course else 0
        att_records = self.session.query(StudentAttendance).filter_by(registration_id=reg.id).all()
        present_days = sum(1 for a in att_records if a.status == 'present')
        absent_days = sum(1 for a in att_records if a.status == 'absent')
        att_percent = (present_days / total_days * 100) if total_days else 0
        att_layout.addRow("Total Days:", QLabel(str(total_days)))
        att_layout.addRow("Present:", QLabel(str(present_days)))
        att_layout.addRow("Absent:", QLabel(str(absent_days)))
        att_layout.addRow("Attendance %:", QLabel(f"{att_percent:.1f}%"))
        layout.addWidget(att_group)
        # Status
        status_group = QGroupBox("Status")
        status_layout = QFormLayout(status_group)
        status = "Active" if reg.days_remaining > 0 else "Pass Out"
        status_layout.addRow("Current Status:", QLabel(status))
        layout.addWidget(status_group)
        # Certificate Info
        cert_group = QGroupBox("Certificate Information")
        cert_layout = QFormLayout(cert_group)
        cert_status = "Issued" if student.certificate_received else "Not Issued"
        cert_layout.addRow("Certificate Status:", QLabel(cert_status))
        if student.certificate_received:
            cert_layout.addRow("Certificate Type:", QLabel(student.certificate_type or ""))
            cert_layout.addRow("Certificate Issuer:", QLabel(student.certificate_issuer or ""))
        layout.addWidget(cert_group)
        # Fee Receiving
        fee_group = QGroupBox("Receive Remaining Fee")
        fee_layout = QHBoxLayout(fee_group)
        receive_amount_edit = QLineEdit()
        receive_amount_edit.setPlaceholderText("Enter amount to receive...")
        receive_btn = QPushButton(QIcon.fromTheme("wallet"), "Receive Payment")
        receive_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;")
        def receive_fee():
            try:
                amt = float(receive_amount_edit.text())
                if amt <= 0 or amt > reg.remaining_fee:
                    QMessageBox.warning(dialog, "Invalid Amount", "Enter a valid amount.")
                    return
                
                # Ask user if they want to print receipt
                reply = QMessageBox.question(
                    dialog, 
                    "Print Receipt", 
                    "Do you want to print a receipt for this payment?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes
                )
                
                reg.advance_fee += amt
                reg.remaining_fee -= amt
                self.session.commit()
                
                # Store the payment amount for previous receipt printing
                self.store_last_payment(reg, amt)
                
                # Print receipt if user confirmed
                if reply == QMessageBox.Yes:
                    self.print_student_receipt(reg, amt)
                    QMessageBox.information(dialog, "Success", f"Received ₹{amt}. Remaining fee: ₹{reg.remaining_fee}. Receipt has been printed.")
                else:
                    QMessageBox.information(dialog, "Success", f"Received ₹{amt}. Remaining fee: ₹{reg.remaining_fee}.")
                
                self.load_students()
                dialog.accept()
            except ValueError:
                QMessageBox.warning(dialog, "Invalid", "Please enter a valid amount.")
            except Exception as e:
                QMessageBox.critical(dialog, "Error", str(e))
        receive_btn.clicked.connect(receive_fee)
        fee_layout.addWidget(receive_amount_edit)
        fee_layout.addWidget(receive_btn)
        layout.addWidget(fee_group)
        
        # Fee History (simple log)
        history_group = QGroupBox("Fee History")
        history_layout = QVBoxLayout(history_group)
        history_text = QTextEdit()
        history_text.setReadOnly(True)
        history_text.setMaximumHeight(100)
        history_text.setText(f"Total Course Fee: ₹{reg.course.fee if reg.course else 0:.2f}\n"
                           f"Advance Paid: ₹{reg.advance_fee:.2f}\n"
                           f"Remaining: ₹{reg.remaining_fee:.2f}")
        history_layout.addWidget(history_text)
        layout.addWidget(history_group)
        
        # Previous Receipt Button
        prev_receipt_btn = QPushButton(QIcon.fromTheme("document-print"), "Print Previous Receipt")
        prev_receipt_btn.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold; padding: 8px;")
        def print_previous_receipt():
            last_amount = self.get_last_payment(reg)
            if last_amount > 0:
                self.print_student_receipt(reg, last_amount)
            else:
                QMessageBox.warning(dialog, "No Previous Receipt", "No previous payment found for this student.")
        prev_receipt_btn.clicked.connect(print_previous_receipt)
        layout.addWidget(prev_receipt_btn)
        
        # Close button
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        scroll.setWidget(content_widget)
        dlg_layout = QVBoxLayout(dialog)
        dlg_layout.addWidget(scroll)
        dialog.setLayout(dlg_layout)
        dialog.exec_()

    def mark_attendance_dialog(self, reg):
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Mark Attendance - {reg.student.name}")
        dialog.setMinimumWidth(350)
        dialog.setSizeGripEnabled(True)
        layout = QVBoxLayout(dialog)
        label = QLabel(f"Mark attendance for {reg.student.name} on {date.today()}:")
        layout.addWidget(label)
        
        present_btn = QPushButton("Present")
        absent_btn = QPushButton("Absent")
        
        # Normal styling for attendance buttons (initially)
        present_btn.setStyleSheet("""
            QPushButton {
                background-color: #34495E;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
                padding: 12px;
                font-size: 14px;
                min-width: 100px;
            }
            QPushButton:hover {
                background-color: #2ECC71;
                color: white;
            }
            QPushButton:pressed {
                background-color: #27AE60;
            }
        """)
        
        absent_btn.setStyleSheet("""
            QPushButton {
                background-color: #34495E;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
                padding: 12px;
                font-size: 14px;
                min-width: 100px;
            }
            QPushButton:hover {
                background-color: #EC7063;
                color: white;
            }
            QPushButton:pressed {
                background-color: #E74C3C;
            }
        """)
        
        def mark(status):
            from models import StudentAttendance
            # Check if already marked
            existing = self.session.query(StudentAttendance).filter_by(registration_id=reg.id, date=date.today()).first()
            if existing:
                QMessageBox.information(dialog, "Already Marked", f"Attendance already marked as {existing.status}.")
                dialog.accept()
                return
            
            # Mark attendance
            att = StudentAttendance(registration_id=reg.id, date=date.today(), status=status)
            self.session.add(att)
            self.session.commit()
            
            # Show success message with visual feedback
            if status == 'present':
                QMessageBox.information(dialog, "Success", f"✅ {reg.student.name} marked as PRESENT for today.")
            else:
                QMessageBox.information(dialog, "Success", f"❌ {reg.student.name} marked as ABSENT for today.")
            
            dialog.accept()
        
        present_btn.clicked.connect(lambda: mark('present'))
        absent_btn.clicked.connect(lambda: mark('absent'))
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(present_btn)
        btn_layout.addWidget(absent_btn)
        layout.addLayout(btn_layout)
        dialog.exec_()

    def show_attendance_history(self, reg):
        from models import StudentAttendance
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Attendance History - {reg.student.name}")
        dialog.setMinimumWidth(400)
        dialog.setSizeGripEnabled(True)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        records = self.session.query(StudentAttendance).filter_by(registration_id=reg.id).order_by(StudentAttendance.date.desc()).all()
        text = QTextEdit()
        text.setReadOnly(True)
        if records:
            text.setText("\n".join([f"{r.date}: {r.status}" for r in records]))
        else:
            text.setText("No attendance records.")
        layout.addWidget(text)
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        scroll.setWidget(content_widget)
        dlg_layout = QVBoxLayout(dialog)
        dlg_layout.addWidget(scroll)
        dialog.setLayout(dlg_layout)
        dialog.exec_()

    def open_attendance_management_view(self):
        from functools import partial
        # Instead of QDialog, open a new tab if main_window is available
        if self.main_window:
            self.main_window.add_tab(self._create_attendance_management_widget(), 'Student Attendance Management')
            return
        # fallback: show as dialog if no main_window
        dialog = QDialog(self)
        dialog.setWindowTitle("Attendance Management (Active Students)")
        dialog.setMinimumWidth(700)
        dialog.setSizeGripEnabled(True)
        layout = QVBoxLayout(dialog)
        layout.addWidget(self._create_attendance_management_widget())
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec_()

    def _create_attendance_management_widget(self):
        from functools import partial
        from models import StudentAttendance
        widget = QWidget()
        vlayout = QVBoxLayout(widget)
        # Add style for attractive UI
        widget.setStyleSheet('''
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e0eafc, stop:1 #cfdef3);
                font-family: "Segoe UI", Arial, sans-serif;
                color: #222;
            }
            QTableWidget {
                background: #fff;
                alternate-background-color: #f7fafd;
                border-radius: 18px;
                font-size: 15px;
                border: 2px solid #36d1c4;
                
            }
            QHeaderView::section {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #36d1c4, stop:1 #5b86e5);
                color: white;
                font-weight: bold;
                font-size: 16px;
                border-radius: 8px;
                padding: 10px;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #5b86e5, stop:1 #36d1c4);
                color: white;
                border-radius: 12px;
                padding: 10px 22px;
                font-size: 16px;
                font-weight: bold;
                
                
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #36d1c4, stop:1 #5b86e5);
            }
        ''')
        # Session filter buttons
        filter_layout = QHBoxLayout()
        all_btn = QPushButton("All")
        morning_btn = QPushButton("Morning")
        afternoon_btn = QPushButton("Afternoon")
        evening_btn = QPushButton("Evening")
        filter_status = {'session': 'all'}
        def reload_table():
            table.setRowCount(0)
            registrations = self.session.query(StudentCourseRegistration).filter(StudentCourseRegistration.days_remaining > 0).all()
            for reg in registrations:
                student = reg.student
                # Session filter logic
                if filter_status['session'] == 'morning' and not getattr(student, 'session_morning', False):
                    continue
                if filter_status['session'] == 'afternoon' and not getattr(student, 'session_afternoon', False):
                    continue
                if filter_status['session'] == 'evening' and not getattr(student, 'session_evening', False):
                    continue
                row_idx = table.rowCount()
                table.insertRow(row_idx)
                table.setItem(row_idx, 0, QTableWidgetItem(str(student.id)))
                table.setItem(row_idx, 1, QTableWidgetItem(student.name))
                table.setItem(row_idx, 2, QTableWidgetItem(reg.course.name if reg.course else ""))
                table.setItem(row_idx, 3, QTableWidgetItem(str(reg.days_remaining)))
                # Mark Attendance buttons
                btn_widget = QWidget()
                btn_layout = QHBoxLayout(btn_widget)
                btn_layout.setContentsMargins(0, 0, 0, 0)
                btn_layout.setSpacing(6)
                present_btn = QPushButton("Present")
                absent_btn = QPushButton("Absent")
                present_btn.setToolTip("Mark Present")
                absent_btn.setToolTip("Mark Absent")
                present_btn.setFixedSize(90, 36)
                absent_btn.setFixedSize(90, 36)
                
                # Normal styling for attendance buttons (initially)
                present_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #34495E;
                        color: white;
                        border: none;
                        border-radius: 4px;
                        font-weight: bold;
                        padding: 8px;
                    }
                    QPushButton:hover {
                        background-color: #2ECC71;
                        color: white;
                    }
                    QPushButton:pressed {
                        background-color: #27AE60;
                    }
                """)
                
                absent_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #34495E;
                        color: white;
                        border: none;
                        border-radius: 4px;
                        font-weight: bold;
                        padding: 8px;
                    }
                    QPushButton:hover {
                        background-color: #EC7063;
                        color: white;
                    }
                    QPushButton:pressed {
                        background-color: #E74C3C;
                    }
                """)
                
                # Check if attendance is already marked for today
                from models import StudentAttendance
                today = date.today()
                existing_attendance = self.session.query(StudentAttendance).filter_by(
                    registration_id=reg.id, date=today
                ).first()
                
                if existing_attendance:
                    if existing_attendance.status == 'present':
                        present_btn.setEnabled(False)
                        present_btn.setText("✓ Present")
                        present_btn.setStyleSheet("""
                            QPushButton {
                                background-color: #27AE60;
                                color: white;
                                border: 2px solid #2ECC71;
                                border-radius: 4px;
                                font-weight: bold;
                                padding: 8px;
                            }
                        """)
                    elif existing_attendance.status == 'absent':
                        absent_btn.setEnabled(False)
                        absent_btn.setText("✗ Absent")
                        absent_btn.setStyleSheet("""
                            QPushButton {
                                background-color: #E74C3C;
                                color: white;
                                border: 2px solid #EC7063;
                                border-radius: 4px;
                                font-weight: bold;
                                padding: 8px;
                            }
                        """)
                
                present_btn.clicked.connect(partial(self._mark_attendance_for_today_btn, reg, 'present', widget))
                absent_btn.clicked.connect(partial(self._mark_attendance_for_today_btn, reg, 'absent', widget))
                btn_layout.addWidget(present_btn)
                btn_layout.addWidget(absent_btn)
                table.setCellWidget(row_idx, 4, btn_widget)
        all_btn.clicked.connect(lambda: (filter_status.update({'session': 'all'}), reload_table()))
        morning_btn.clicked.connect(lambda: (filter_status.update({'session': 'morning'}), reload_table()))
        afternoon_btn.clicked.connect(lambda: (filter_status.update({'session': 'afternoon'}), reload_table()))
        evening_btn.clicked.connect(lambda: (filter_status.update({'session': 'evening'}), reload_table()))
        filter_layout.addWidget(all_btn)
        filter_layout.addWidget(morning_btn)
        filter_layout.addWidget(afternoon_btn)
        filter_layout.addWidget(evening_btn)
        vlayout.addLayout(filter_layout)
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["ID", "Name", "Course", "Days Remaining", "Mark Attendance"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        vlayout.addWidget(table)
        reload_table()
        return widget

    def _mark_attendance_for_today(self, reg, status, parent_widget):
        from models import StudentAttendance
        from PyQt5.QtWidgets import QInputDialog
        today = date.today()
        existing = self.session.query(StudentAttendance).filter_by(registration_id=reg.id, date=today).first()
        if existing:
            QMessageBox.information(parent_widget, "Already Marked", f"Attendance already marked as {existing.status}.")
            return
        att = StudentAttendance(registration_id=reg.id, date=today, status=status)
        self.session.add(att)
        self.session.commit()
        QMessageBox.information(parent_widget, "Success", f"Attendance marked as {status}.")
        self.load_students()

    def _mark_attendance_for_today_btn(self, reg, status, parent_widget):
        from models import StudentAttendance
        today = date.today()
        existing = self.session.query(StudentAttendance).filter_by(registration_id=reg.id, date=today).first()
        if existing:
            QMessageBox.information(parent_widget, "Already Marked", f"Attendance already marked as {existing.status}.")
            return
        
        # Mark attendance
        att = StudentAttendance(registration_id=reg.id, date=today, status=status)
        self.session.add(att)
        self.session.commit()
        
        # Show success message with visual feedback
        if status == 'present':
            QMessageBox.information(parent_widget, "Success", f"✅ {reg.student.name} marked as PRESENT for today.")
        else:
            QMessageBox.information(parent_widget, "Success", f"❌ {reg.student.name} marked as ABSENT for today.")
        
        # Reload the table to show updated button states
        self.load_students()

    def open_student_list_view(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Student List View (Active/Pass Out)")
        dialog.setMinimumWidth(800)
        dialog.setSizeGripEnabled(True)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        filter_layout = QHBoxLayout()
        active_btn = QPushButton("Active")
        passout_btn = QPushButton("Pass Out")
        all_btn = QPushButton("All")
        filter_status = {'status': 'all'}
        def reload_table():
            table.setRowCount(0)
            registrations = self.session.query(StudentCourseRegistration).all()
            for reg in registrations:
                if filter_status['status'] == 'active' and reg.days_remaining == 0:
                    continue
                if filter_status['status'] == 'passout' and reg.days_remaining > 0:
                    continue
                row_idx = table.rowCount()
                table.insertRow(row_idx)
                table.setItem(row_idx, 0, QTableWidgetItem(str(reg.student.id)))
                table.setItem(row_idx, 1, QTableWidgetItem(reg.student.name))
                table.setItem(row_idx, 2, QTableWidgetItem(reg.course.name if reg.course else ""))
                table.setItem(row_idx, 3, QTableWidgetItem(str(reg.days_remaining)))
        active_btn.clicked.connect(lambda: (filter_status.update({'status': 'active'}), reload_table()))
        passout_btn.clicked.connect(lambda: (filter_status.update({'status': 'passout'}), reload_table()))
        all_btn.clicked.connect(lambda: (filter_status.update({'status': 'all'}), reload_table()))
        filter_layout.addWidget(all_btn)
        filter_layout.addWidget(active_btn)
        filter_layout.addWidget(passout_btn)
        layout.addLayout(filter_layout)
        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["ID", "Name", "Course", "Days Remaining"])
        layout.addWidget(table)
        reload_table()
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        scroll.setWidget(content_widget)
        dlg_layout = QVBoxLayout(dialog)
        dlg_layout.addWidget(scroll)
        dialog.setLayout(dlg_layout)
        dialog.exec_() 

    def open_edit_student_dialog_for_id(self, student_id):
        # Find the registration or student by ID and open the edit dialog
        # (Implement this to match your data model)
        pass
    def open_edit_student_dialog_for_reg(self, reg):
        # Use the same logic as open_edit_student_dialog but for the given registration
        # (You may need to adapt this to your data model)
        self.selected_registration = reg
        self.open_edit_student_dialog()
    def receive_fee_dialog(self, reg):
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Receive Fee - {reg.student.name}")
        dialog.setMinimumWidth(400)
        dialog.setSizeGripEnabled(True)
        layout = QVBoxLayout(dialog)
        
        # Fee input
        fee_group = QGroupBox("Receive Fee")
        fee_layout = QHBoxLayout(fee_group)
        receive_amount_edit = QLineEdit()
        receive_amount_edit.setPlaceholderText("Enter amount received...")
        receive_btn = QPushButton("Receive Payment")
        receive_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;")
        
        def receive_fee():
            try:
                amount = float(receive_amount_edit.text())
                if amount <= 0:
                    QMessageBox.warning(dialog, "Invalid", "Amount must be positive.")
                    return
                if amount > reg.remaining_fee:
                    QMessageBox.warning(dialog, "Invalid", f"Amount cannot exceed remaining fee (₹{reg.remaining_fee:.2f}).")
                    return
                
                # Ask user if they want to print receipt
                reply = QMessageBox.question(
                    dialog, 
                    "Print Receipt", 
                    "Do you want to print a receipt for this payment?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes
                )
                
                reg.advance_fee += amount
                reg.remaining_fee -= amount
                self.session.commit()
                
                # Store the payment amount for previous receipt printing
                self.store_last_payment(reg, amount)
                
                # Print receipt if user confirmed
                if reply == QMessageBox.Yes:
                    self.print_student_receipt(reg, amount)
                    QMessageBox.information(dialog, "Success", f"Received ₹{amount} for {reg.student.name}. Receipt has been printed.")
                else:
                    QMessageBox.information(dialog, "Success", f"Received ₹{amount} for {reg.student.name}.")
                
                self.load_students()
                dialog.accept()
            except ValueError:
                QMessageBox.warning(dialog, "Invalid", "Please enter a valid amount.")
            except Exception as e:
                QMessageBox.critical(dialog, "Error", str(e))
        
        receive_btn.clicked.connect(receive_fee)
        fee_layout.addWidget(receive_amount_edit)
        fee_layout.addWidget(receive_btn)
        layout.addWidget(fee_group)
        
        # Fee History
        history_group = QGroupBox("Fee History")
        history_layout = QVBoxLayout(history_group)
        history_text = QTextEdit()
        history_text.setReadOnly(True)
        history_text.setMaximumHeight(100)
        history_text.setText(f"Total Course Fee: ₹{reg.course.fee if reg.course else 0:.2f}\n"
                           f"Advance Paid: ₹{reg.advance_fee:.2f}\n"
                           f"Remaining: ₹{reg.remaining_fee:.2f}")
        history_layout.addWidget(history_text)
        layout.addWidget(history_group)
        
        # Previous Receipt Button
        prev_receipt_btn = QPushButton(QIcon.fromTheme("document-print"), "Print Previous Receipt")
        prev_receipt_btn.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold; padding: 8px;")
        def print_previous_receipt():
            last_amount = self.get_last_payment(reg)
            if last_amount > 0:
                self.print_student_receipt(reg, last_amount)
            else:
                QMessageBox.warning(dialog, "No Previous Receipt", "No previous payment found for this student.")
        prev_receipt_btn.clicked.connect(print_previous_receipt)
        layout.addWidget(prev_receipt_btn)
        
        # Close button
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.setLayout(layout)
        dialog.exec_() 

    def open_certificate_dialog(self, student):
        dialog = QDialog(self)
        dialog.setWindowTitle("Issue Certificate")
        layout = QFormLayout(dialog)
        cert_type_combo = QComboBox(); cert_type_combo.addItems(["Us", "Higher Academy"])
        cert_issuer_edit = QLineEdit()
        if student.certificate_type:
            idx = cert_type_combo.findText(student.certificate_type)
            if idx >= 0:
                cert_type_combo.setCurrentIndex(idx)
        if student.certificate_issuer:
            cert_issuer_edit.setText(student.certificate_issuer)
        layout.addRow("Certificate Type", cert_type_combo)
        layout.addRow("Certificate Issuer", cert_issuer_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(buttons)
        dialog.setLayout(layout)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        if dialog.exec_() == QDialog.Accepted:
            student.certificate_received = True
            student.certificate_type = cert_type_combo.currentText()
            student.certificate_issuer = cert_issuer_edit.text()
            self.session.commit()
            self.load_students() 

    def try_issue_certificate(self, student, reg):
        if reg.days_remaining > 0:
            QMessageBox.warning(self, "Cannot Issue Certificate", f"This student is not pass out yet. Days remaining: {reg.days_remaining}")
            return
        self.open_certificate_dialog(student)

    def generate_student_receipt_html(self, reg, amount_received, company_details):
        """
        Generate receipt HTML for student fee payment.
        
        :param reg: StudentCourseRegistration record
        :param amount_received: Amount received in this payment
        :param company_details: CompanyDetails record
        :return: HTML string for the receipt
        """
        try:
            company_name =  'Asif Computer & Academy'
            company_address = company_details.address or '1234 Main Street, City, Country'
            company_phone = company_details.phone or '123-456-7890'
            website = company_details.website or 'Thank you for your payment'
            logo_path = company_details.logo_path or ''
            
            student = reg.student
            course = reg.course
            payment_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Calculate remaining fee after this payment
            remaining_after_payment =reg.course.fee - reg.advance_fee 
            
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Student Fee Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 10px;
                        margin: 10px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 2px dashed #000;
                        padding-bottom: 1px;
                    }}
                    .header h2 {{
                        font-size: 8px;
                        margin-bottom: 3px;
                        color: #000;
                    }}
                    .header p1 {{
                        font-size: 8px;
                        font-weight: bold;
                        margin: 0;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 7px;
                        
                        color: #555;
                    }}
                    .info {{
                        font-size: 7px;
                        margin: 8px 0;
                    }}
                    .info-row {{
                        display: flex;
                        justify-content: space-between;
                        margin: 2px 0;
                    }}
                    .info-row span {{
                        flex: 1;
                    }}
                    .info strong {{
                        color: #000;
                    }}
                    table {{
                        border-collapse: collapse;
                        margin-top: 3px;
                        table-layout: fixed;
                    }}
                    th {{
                        font-size: 8px;
                        padding: 2px;
                        text-align: center;
                        border-bottom: 1px dashed #000;
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                    }}
                    td {{
                        font-size: 7px;
                        padding: 2px;
                        text-align: center;
                        border-bottom: 1px dashed #000;
                        border-left: 1px dashed #000;
                        border-right: 1px dashed #000;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0;
                        padding: 0;
                    }}
                    .logo {{
                        max-height: 50px;
                        margin-bottom: 0px;
                        vertical-align: middle;
                    }}
                    .totals {{
                        font-size: 7px;
                        margin: 8px 0;
                    }}
                    .totals p {{
                        margin: 2px 0;
                        display: flex;
                        justify-content: space-between;
                    }}
                    .totals strong {{
                        color: #000;
                    }}
                    .footer {{
                        text-align: center;
                        font-size: 6px;
                        margin-top: 2px;
                        border-top: 2px dashed #000;
                        padding-top: 2px;
                    }}
                    .footer p {{
                        margin: 1px 0;
                    }}
                    .policy-item {{
                        text-align: left;
                        margin-left: 0;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    
                        <p1>{company_name}</p1>
                        <p>{company_address}</p>
                        <p>Phone: {company_phone}</p>
                    </div>

                    <div class="info">
                        <div class="info-row">
                            <span><strong>Receipt No:</strong> {reg.id}</span>
                            <span><strong>Date:</strong> {payment_date}</span>
                        </div>
                        <div class="info-row">
                            <span><strong>Student ID:</strong> {student.id}</span>
                            <span><strong>Student:</strong> {student.name}</span>
                        </div>
                        <div class="info-row">
                            <span><strong>Contact:</strong> {student.contact or 'N/A'}</span>
                            <span><strong>Course:</strong> {course.name if course else 'N/A'}</span>
                        </div>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                <th>Description (Course Fee)</th>
                                <th>Amount (Course Fee)</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>Total Course Fee</td>
                                <td>₹{reg.course.fee if reg.course else 0:.2f}</td>
                            </tr>
                            <tr>
                                <td>Previously Paid</td>
                                <td>₹{reg.advance_fee:.2f}</td>
                            </tr>
                            <tr>
                                <td>Amount Received</td>
                                <td>₹{amount_received:.2f}</td>
                            </tr>
                            <tr>
                                <td><strong>Remaining Fee</strong></td>
                                <td><strong>₹{remaining_after_payment:.2f}</strong></td>
                            </tr>
                        </tbody>
                    </table>

                    <div class="footer">
                        <p>{website}</p>
                        <p>Developed by: UR SOFT</p>
                    </div>
                </div>
            </body>
            </html>
            """
            return html
        except Exception as e:
            print(f"Error generating receipt HTML: {e}")
            return ""

    def print_student_receipt(self, reg, amount_received, receipt_size='75mm'):
        """
        Print student fee receipt.
        
        :param reg: StudentCourseRegistration record
        :param amount_received: Amount received in this payment
        :param receipt_size: Size of the receipt ('A4' or '75mm')
        """
        try:
            company_details = self.session.query(CompanyDetails).first()
            if not company_details:
                QMessageBox.warning(self, "Error", "Company details not found. Please set up company details first.")
                return

            html = self.generate_student_receipt_html(reg, amount_received, company_details)
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()

            # Get the system's default printer
            default_printer_name = printer_info.defaultPrinterName()

            # If no default printer is found, prompt the user to select one
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return

                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Set receipt size
            if receipt_size == 'A4':
                doc.setPageSize(QSizeF(595, 842))
                printer.setPageSize(QPrinter.A4)
            else:
                width_mm = 75
                height_mm = 295
                width_pt = width_mm / 25.4 * 68
                height_pt = height_mm / 25.4 * 72
                printer.setPageSize(QPrinter.Custom)
                printer.setPaperSize(QSizeF(width_pt, height_pt), QPrinter.Point)
                doc.setPageSize(QSizeF(width_pt, height_pt))

            # Configure margins and print
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt has been sent to the printer '{printer.printerName()}'.")
        
        except Exception as e:
            QMessageBox.warning(self, "Printing Error", f"An error occurred while printing the receipt: {e}")

    def store_last_payment(self, reg, amount):
        """Store the last payment amount for a registration."""
        if not hasattr(self, 'last_payments'):
            self.last_payments = {}
        self.last_payments[reg.id] = amount

    def get_last_payment(self, reg):
        """Get the last payment amount for a registration."""
        if hasattr(self, 'last_payments') and reg.id in self.last_payments:
            return self.last_payments[reg.id]
        return 0 


