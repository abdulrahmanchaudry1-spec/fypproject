# src/views/login_form.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
    QHBoxLayout, QSpacerItem, QSizePolicy, QApplication, QStyle, QFrame,
    QGraphicsDropShadowEffect, QCheckBox
)
from PyQt5.QtGui import QFont, QIcon, QPixmap, QCursor, QColor
from PyQt5.QtCore import Qt, QSize, QPropertyAnimation, QEasingCurve, QPoint, pyqtProperty
import os
import logging
import time

from models import SessionLocal, User, UserRoleEnum
from views.loading_screen import LoadingScreen

# Import styles
from views.styles import (
    PRIMARY, PRIMARY_DARK, PRIMARY_LIGHT, WHITE, DARK, GRAY_DARK, GRAY_LIGHT, GRAY_LIGHTER,
    SHADOW_MEDIUM, FONT_FAMILY, FONT_SIZE_MEDIUM, FONT_SIZE_LARGE, FONT_SIZE_XLARGE,
    BORDER_RADIUS_MEDIUM, SPACING_MEDIUM, SPACING_LARGE
)

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('login_form.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class AnimatedButton(QPushButton):
    """A button with hover and click animations"""
    
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self._opacity = 1.0
        
        # Set up the shadow effect
        self.shadow = QGraphicsDropShadowEffect()
        self.shadow.setBlurRadius(15)
        self.shadow.setColor(QColor(0, 0, 0, 80))
        self.shadow.setOffset(0, 4)
        self.setGraphicsEffect(self.shadow)
        
        # Standard styling
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY};
                color: {WHITE};
                border: none;
                border-radius: {BORDER_RADIUS_MEDIUM}px;
                padding: 12px 0px;
                font-family: '{FONT_FAMILY}';
                font-size: {FONT_SIZE_LARGE}pt;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {PRIMARY_DARK};
            }}
            QPushButton:pressed {{
                background-color: {PRIMARY_DARK};
                padding-top: 13px;
                padding-bottom: 11px;
            }}
        """)
        
        # Animations
        self.enter_animation = QPropertyAnimation(self, b"pos")
        self.enter_animation.setDuration(150)
        self.enter_animation.setEasingCurve(QEasingCurve.OutCubic)
        
        self.leave_animation = QPropertyAnimation(self, b"pos")
        self.leave_animation.setDuration(150)
        self.leave_animation.setEasingCurve(QEasingCurve.OutCubic)
        
    def enterEvent(self, event):
        # Increase shadow when hovered
        self.shadow.setBlurRadius(25)
        self.shadow.setOffset(0, 6)
        
        # Animation to slightly move button up
        original_pos = self.pos()
        self.enter_animation.setStartValue(original_pos)
        self.enter_animation.setEndValue(QPoint(original_pos.x(), original_pos.y() - 3))
        self.enter_animation.start()
        
        super().enterEvent(event)
        
    def leaveEvent(self, event):
        # Reset shadow
        self.shadow.setBlurRadius(15)
        self.shadow.setOffset(0, 4)
        
        # Animation to return to original position
        current_pos = self.pos()
        self.leave_animation.setStartValue(current_pos)
        self.leave_animation.setEndValue(QPoint(current_pos.x(), current_pos.y() + 3))
        self.leave_animation.start()
        
        super().leaveEvent(event)


class ModernLineEdit(QLineEdit):
    """Custom LineEdit with better visuals and animations"""
    
    def __init__(self, placeholder_text="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder_text)
        
        # Set minimum height for better touch targets
        self.setMinimumHeight(40)
        
        # Styling
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {WHITE};
                border: 1px solid {GRAY_LIGHT};
                border-radius: {BORDER_RADIUS_MEDIUM}px;
                padding: 10px 15px;
                font-family: '{FONT_FAMILY}';
                font-size: {FONT_SIZE_MEDIUM}pt;
                color: {DARK};
            }}
            QLineEdit:focus {{
                border: 2px solid {PRIMARY};
            }}
        """)
        
        # Add shadow effect
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(10)
        shadow.setColor(QColor(0, 0, 0, 30))
        shadow.setOffset(0, 3)
        self.setGraphicsEffect(shadow)


class LoginForm(QWidget):
    """
    Modern, attractive login form for RMS(OT).
    """

    def __init__(self, session=None):
        super().__init__()
        self.session = session or SessionLocal()
        self.setWindowTitle("Login - RMS(OT)")
        self.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), 'pics', 'ur.ico')))
        self.setMinimumSize(900, 600)
        
        # Track password visibility state
        self.password_visible = False
        
        # Set up the UI
        self.init_ui()
        
        # Set window style
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # For window dragging
        self.draggable = True
        self.offset = QPoint()

    def init_ui(self):
        """Initialize the Login UI with modern styling and visual effects."""
        # Main layout
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setLayout(main_layout)
        
        # === Left Side (Branding Panel) ===
        branding_panel = QFrame()
        branding_panel.setFixedWidth(400)
        branding_panel.setStyleSheet(f"""
            background-color: {PRIMARY_DARK};
            border-top-left-radius: 10px;
            border-bottom-left-radius: 10px;
        """)
        
        branding_layout = QVBoxLayout(branding_panel)
        branding_layout.setContentsMargins(30, 50, 30, 50)
        branding_layout.setAlignment(Qt.AlignCenter)
        
        # Logo
        logo_label = QLabel()
        logo_path = os.path.join(os.path.dirname(__file__), 'pics', 'ur.png')
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path).scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_label.setPixmap(pixmap)
            logo_label.setAlignment(Qt.AlignCenter)
        else:
            logger.warning(f"Logo file not found at {logo_path}")
        
        branding_layout.addWidget(logo_label)
        branding_layout.addSpacing(20)
        
        # Welcome text
        welcome_label = QLabel("WELCOME TO")
        welcome_label.setStyleSheet(f"""
            color: {WHITE};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_LARGE}pt;
            font-weight: 500;
        """)
        welcome_label.setAlignment(Qt.AlignCenter)
        branding_layout.addWidget(welcome_label)
        
        system_name = QLabel("RMS(OT)")
        system_name.setStyleSheet(f"""
            color: {WHITE};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_XLARGE}pt;
            font-weight: bold;
        """)
        system_name.setAlignment(Qt.AlignCenter)
        branding_layout.addWidget(system_name)
        
        pos_label = QLabel("Point of Sale System")
        pos_label.setStyleSheet(f"""
            color: {PRIMARY_LIGHT};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_MEDIUM}pt;
            font-weight: 500;
        """)
        pos_label.setAlignment(Qt.AlignCenter)
        branding_layout.addWidget(pos_label)
        
        branding_layout.addStretch()
        
        # Version info
        version_label = QLabel("Version 3.0")
        version_label.setStyleSheet(f"""
            color: {GRAY_LIGHT};
            font-family: '{FONT_FAMILY}';
            font-size: 9pt;
        """)
        version_label.setAlignment(Qt.AlignCenter)
        branding_layout.addWidget(version_label)
        
        # === Right Side (Login Form) ===
        login_container = QFrame()
        login_container.setStyleSheet(f"""
            background-color: {WHITE};
            border-top-right-radius: 10px;
            border-bottom-right-radius: 10px;
        """)
        
        login_layout = QVBoxLayout(login_container)
        login_layout.setContentsMargins(50, 50, 50, 50)
        
        # Title bar (close button)
        title_bar = QHBoxLayout()
        title_bar.setAlignment(Qt.AlignRight)
        
        close_button = QPushButton()
        close_button.setIcon(QApplication.style().standardIcon(QStyle.SP_TitleBarCloseButton))
        close_button.setFixedSize(30, 30)
        close_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
            }
            QPushButton:hover {
                background-color: #ff6b6b;
                border-radius: 15px;
            }
        """)
        close_button.clicked.connect(self.close)
        title_bar.addWidget(close_button)
        login_layout.addLayout(title_bar)
        
        # Login form title
        login_layout.addStretch(1)
        
        login_title = QLabel("Sign In")
        login_title.setStyleSheet(f"""
            color: {PRIMARY_DARK};
            font-family: '{FONT_FAMILY}';
            font-size: 28pt;
            font-weight: bold;
        """)
        login_title.setAlignment(Qt.AlignLeft)
        login_layout.addWidget(login_title)
        
        login_subtitle = QLabel("Please enter your credentials to continue")
        login_subtitle.setStyleSheet(f"""
            color: {GRAY_DARK};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_MEDIUM}pt;
        """)
        login_layout.addWidget(login_subtitle)
        login_layout.addSpacing(40)
        
        # Username field
        username_label = QLabel("Username")
        username_label.setStyleSheet(f"""
            color: {DARK};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_MEDIUM}pt;
            font-weight: 500;
        """)
        login_layout.addWidget(username_label)
        login_layout.addSpacing(5)
        
        self.username_input = ModernLineEdit(placeholder_text="Enter your username")
        login_layout.addWidget(self.username_input)
        login_layout.addSpacing(20)
        
        # Password field
        password_label = QLabel("Password")
        password_label.setStyleSheet(f"""
            color: {DARK};
            font-family: '{FONT_FAMILY}';
            font-size: {FONT_SIZE_MEDIUM}pt;
            font-weight: 500;
        """)
        login_layout.addWidget(password_label)
        login_layout.addSpacing(5)
        
        password_container = QHBoxLayout()
        self.password_input = ModernLineEdit(placeholder_text="Enter your password")
        self.password_input.setEchoMode(QLineEdit.Password)
        password_container.addWidget(self.password_input)
        
        # Show/hide password button
        self.toggle_password_btn = QPushButton()
        self.toggle_password_btn.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogHelpButton))
        self.toggle_password_btn.setFixedSize(40, 40)
        self.toggle_password_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: {BORDER_RADIUS_MEDIUM}px;
            }}
            QPushButton:hover {{
                background-color: {GRAY_LIGHTER};
            }}
        """)
        self.toggle_password_btn.clicked.connect(self.toggle_password_visibility)
        password_container.addWidget(self.toggle_password_btn)
        
        login_layout.addLayout(password_container)
        login_layout.addSpacing(10)
        
        # Remember me & Forgot password
        options_layout = QHBoxLayout()
        
        self.remember_me = QCheckBox("Remember me")
        self.remember_me.setStyleSheet(f"""
            QCheckBox {{
                font-family: '{FONT_FAMILY}';
                color: {GRAY_DARK};
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 1px solid {GRAY_LIGHT};
                border-radius: 3px;
            }}
            QCheckBox::indicator:checked {{
                background-color: {PRIMARY};
                border: 1px solid {PRIMARY};
            }}
        """)
        options_layout.addWidget(self.remember_me)
        
        options_layout.addStretch()
        
        forgot_password_btn = QPushButton("Forgot password?")
        forgot_password_btn.setCursor(QCursor(Qt.PointingHandCursor))
        forgot_password_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {PRIMARY};
                border: none;
                font-family: '{FONT_FAMILY}';
                font-size: {FONT_SIZE_MEDIUM}pt;
                text-decoration: none;
            }}
            QPushButton:hover {{
                text-decoration: underline;
            }}
        """)
        forgot_password_btn.clicked.connect(self.forgot_password)
        options_layout.addWidget(forgot_password_btn)
        
        login_layout.addLayout(options_layout)
        login_layout.addSpacing(30)
        
        # Login button
        self.login_button = AnimatedButton("SIGN IN")
        self.login_button.setFixedHeight(50)
        self.login_button.clicked.connect(self.handle_login)
        login_layout.addWidget(self.login_button)
        
        login_layout.addStretch(1)
        
        # Footer
        footer_label = QLabel("© 2026 RMS(OT). All rights reserved.")
        footer_label.setStyleSheet(f"""
            color: {GRAY_DARK};
            font-family: '{FONT_FAMILY}';
            font-size: 9pt;
        """)
        footer_label.setAlignment(Qt.AlignCenter)
        login_layout.addWidget(footer_label)
        
        # Add panels to main layout
        main_layout.addWidget(branding_panel)
        main_layout.addWidget(login_container, 1)  # 1 = stretch factor
        
        # Add window shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 60))
        shadow.setOffset(0, 0)
        self.setGraphicsEffect(shadow)
        
        # Set tab order for keyboard navigation
        self.setTabOrder(self.username_input, self.password_input)
        self.setTabOrder(self.password_input, self.login_button)
        
        # Set default focus
        self.username_input.setFocus()

    def toggle_password_visibility(self):
        """Toggle password visibility."""
        if self.password_visible:
            self.password_input.setEchoMode(QLineEdit.Password)
            self.toggle_password_btn.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogHelpButton))
        else:
            self.password_input.setEchoMode(QLineEdit.Normal)
            self.toggle_password_btn.setIcon(QApplication.style().standardIcon(QStyle.SP_DialogNoButton))
        self.password_visible = not self.password_visible

    def handle_login(self):
        """Authenticate the user and open the main window if successful."""
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        
        if not username or not password:
            QMessageBox.warning(self, "Login Error", "Please enter both username and password.")
            return
        
        try:
            # Show loading screen with a message
            loading = LoadingScreen("Logging in...")
            loading.show()
            QApplication.processEvents()
            
            # Simulate a short delay for network authentication (can be removed in production)
            time.sleep(0.5)
            
            # Attempt to authenticate user
            user = self.session.query(User).filter_by(username=username).first()
            
            if user and user.check_password(password):
                loading.update_message("Authentication successful")
                
                # Import MainWindow here to avoid circular imports
                from views.main_window import MainWindow
                
                # Create and show the main window
                self.main_window = MainWindow(user)
                self.main_window.show()
                
                # Close the login window and loading screen
                loading.close()
                self.close()
            else:
                loading.close()
                QMessageBox.warning(
                    self, "Login Failed", 
                    "Invalid username or password. Please try again."
                )
                
        except Exception as e:
            logger.exception(f"Login error: {e}")
            QMessageBox.critical(
                self, "Authentication Error", 
                f"An error occurred during login: {str(e)}"
            )

    def forgot_password(self):
        """Handle forgotten password recovery."""
        QMessageBox.information(
            self, "Password Recovery", 
            "Please contact your system administrator to reset your password."
        )

    def mousePressEvent(self, event):
        """Handle mouse press events for window dragging."""
        if event.button() == Qt.LeftButton and self.draggable:
            self.offset = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Handle mouse move events for window dragging."""
        if self.offset is not None and event.buttons() == Qt.LeftButton and self.draggable:
            self.move(self.pos() + event.pos() - self.offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Handle mouse release events for window dragging."""
        self.offset = None
        super().mouseReleaseEvent(event)
    
    def keyPressEvent(self, event):
        """Handle key press events."""
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            self.handle_login()
        elif event.key() == Qt.Key_Escape:
            self.close()
        super().keyPressEvent(event)

# Minimal testing example
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = LoginForm()
    window.show()
    sys.exit(app.exec_())


