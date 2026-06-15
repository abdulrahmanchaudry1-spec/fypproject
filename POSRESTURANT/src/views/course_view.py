from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QDialog, QFormLayout, QLabel,
    QLineEdit, QMessageBox, QDialogButtonBox, QHeaderView, QSpinBox, QDoubleSpinBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from models import SessionLocal, Course

class CourseManagementView(QWidget):
    def __init__(self, session=None, parent=None):
        super().__init__(parent)
        self.session = session or SessionLocal()
        self.setWindowTitle("Course Management")
        self.setMinimumWidth(700)
        self.init_ui()
        self.load_courses()
        # Professional compact style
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
            QLineEdit, QSpinBox, QDoubleSpinBox {
                padding: 6px;
                border: 1px solid #d1d5db;
                border-radius: 5px;
                background-color: #ffffff;
                font-size: 13px;
            }
            QPushButton {
                padding: 6px 14px;
                border-radius: 5px;
                background-color: #2c3e50;
                color: white;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1976d2;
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
        """)
        # Compact table and font settings
        compact_row_height = 40
        compact_font = QFont("Arial", 10)
        self.course_table.setFont(compact_font)
        self.course_table.verticalHeader().setDefaultSectionSize(compact_row_height)
        # Set row height for all rows after loading courses
        # (also add this in load_courses)

    def init_ui(self):
        layout = QVBoxLayout(self)
        title_label = QLabel("Course Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        self.course_table = QTableWidget()
        self.course_table.setColumnCount(4)
        self.course_table.setHorizontalHeaderLabels(["ID", "Name", "Duration (months)", "Fee"])
        self.course_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.course_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.course_table.setSelectionMode(QTableWidget.SingleSelection)
        layout.addWidget(self.course_table)

        button_layout = QHBoxLayout()
        add_button = QPushButton("Add Course")
        add_button.clicked.connect(self.open_add_course_dialog)
        button_layout.addWidget(add_button)
        edit_button = QPushButton("Edit Course")
        edit_button.clicked.connect(self.open_edit_course_dialog)
        button_layout.addWidget(edit_button)
       
      
        layout.addLayout(button_layout)

       

    def load_courses(self):
        self.course_table.setRowCount(0)
        courses = self.session.query(Course).all()
        for row_idx, course in enumerate(courses):
            self.course_table.insertRow(row_idx)
            self.course_table.setItem(row_idx, 0, QTableWidgetItem(str(course.id)))
            self.course_table.setItem(row_idx, 1, QTableWidgetItem(course.name))
            self.course_table.setItem(row_idx, 2, QTableWidgetItem(str(course.duration_months)))
            self.course_table.setItem(row_idx, 3, QTableWidgetItem(str(course.fee)))
        for row in range(self.course_table.rowCount()):
            self.course_table.setRowHeight(row, 40)

    def open_add_course_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Course")
        form = QFormLayout(dialog)
        name_edit = QLineEdit()
        duration_edit = QSpinBox()
        duration_edit.setRange(1, 60)
        fee_edit = QDoubleSpinBox()
        fee_edit.setRange(0, 1000000)
        fee_edit.setDecimals(2)
        form.addRow("Name", name_edit)
        form.addRow("Duration (months)", duration_edit)
        form.addRow("Fee", fee_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dialog.setStyleSheet(self.styleSheet())
        if dialog.exec_() == QDialog.Accepted:
            course = Course(
                name=name_edit.text(),
                duration_months=duration_edit.value(),
                fee=fee_edit.value()
            )
            self.session.add(course)
            self.session.commit()
            self.load_courses()

    def open_edit_course_dialog(self):
        row = self.course_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select a course to edit.")
            return
        course_id = int(self.course_table.item(row, 0).text())
        course = self.session.query(Course).get(course_id)
        if not course:
            QMessageBox.warning(self, "Not Found", "Course not found.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Course")
        form = QFormLayout(dialog)
        name_edit = QLineEdit(course.name)
        duration_edit = QSpinBox()
        duration_edit.setRange(1, 60)
        duration_edit.setValue(course.duration_months)
        fee_edit = QDoubleSpinBox()
        fee_edit.setRange(0, 1000000)
        fee_edit.setDecimals(2)
        fee_edit.setValue(course.fee)
        form.addRow("Name", name_edit)
        form.addRow("Duration (months)", duration_edit)
        form.addRow("Fee", fee_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dialog.setStyleSheet(self.styleSheet())
        if dialog.exec_() == QDialog.Accepted:
            course.name = name_edit.text()
            course.duration_months = duration_edit.value()
            course.fee = fee_edit.value()
            self.session.commit()
            self.load_courses()

    def delete_course(self):
        row = self.course_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select a course to delete.")
            return
        course_id = int(self.course_table.item(row, 0).text())
        course = self.session.query(Course).get(course_id)
        if not course:
            QMessageBox.warning(self, "Not Found", "Course not found.")
            return
        confirm = QMessageBox.question(self, "Confirm Delete", f"Delete course {course.name}?", QMessageBox.Yes | QMessageBox.No)
        if confirm == QMessageBox.Yes:
            self.session.delete(course)
            self.session.commit()
            self.load_courses() 


