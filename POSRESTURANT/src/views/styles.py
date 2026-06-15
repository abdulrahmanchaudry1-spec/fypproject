# src/styles.py
from PyQt5.QtGui import QFont, QColor, QIcon, QPalette
from PyQt5.QtWidgets import QApplication, QStyleFactory
from PyQt5.QtCore import Qt

# ===== COLOR PALETTE =====
# Main colors
PRIMARY = "#2C3E50"           # Primary blue
PRIMARY_LIGHT = "#42A5F5"     # Lighter blue for highlights
PRIMARY_DARK = "#0D47A1"      # Darker blue for hover states

SECONDARY = "#00C853"         # Secondary green for actions
SECONDARY_LIGHT = "#69F0AE"   # Lighter green for success states
SECONDARY_DARK = "#00701A"    # Darker green for hover states

# Accent colors
ACCENT_1 = "#FF6D00"          # Orange for warnings or important actions
ACCENT_2 = "#9C27B0"          # Purple for special highlights
ACCENT_3 = "#F50057"          # Red for errors or critical actions

# Neutrals
DARK = "#263238"              # Dark gray for text
GRAY_DARK = "#455A64"         # Dark gray for secondary text
GRAY_MEDIUM = "#78909C"       # Medium gray for disabled text
GRAY_LIGHT = "#B0BEC5"        # Light gray for borders
GRAY_LIGHTER = "#ECEFF1"      # Very light gray for backgrounds

WHITE = "#FFFFFF"             # White for backgrounds and text
BLACK = "#000000"             # Black for text on light backgrounds

# Status colors
SUCCESS = "#00C853"           # Green for success states
WARNING = "#FFD600"           # Yellow for warning states
ERROR = "#F44336"             # Red for error states
INFO = "#2196F3"              # Blue for information states

# ===== FONTS =====
FONT_FAMILY = "Segoe UI"      # Modern, clean font
FONT_SIZE_SMALL = 9           # Small text (8pt)
FONT_SIZE_MEDIUM = 10         # Regular text (10pt)
FONT_SIZE_LARGE = 12          # Large text (12pt)
FONT_SIZE_XLARGE = 16         # Extra large text (16pt)
FONT_SIZE_XXLARGE = 24        # Header text (24pt)

# ===== SPACING =====
SPACING_TINY = 2              # 2px spacing
SPACING_SMALL = 4             # 4px spacing
SPACING_MEDIUM = 8            # 8px spacing
SPACING_LARGE = 16            # 16px spacing
SPACING_XLARGE = 24           # 24px spacing
SPACING_XXLARGE = 32          # 32px spacing

# ===== BORDERS =====
BORDER_RADIUS_SMALL = 3       # Small border radius
BORDER_RADIUS_MEDIUM = 6      # Medium border radius
BORDER_RADIUS_LARGE = 10      # Large border radius
BORDER_WIDTH = 1              # Standard border width

# ===== SHADOWS =====
SHADOW_SMALL = "0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.24)"
SHADOW_MEDIUM = "0 3px 6px rgba(0,0,0,0.16), 0 3px 6px rgba(0,0,0,0.23)"
SHADOW_LARGE = "0 10px 20px rgba(0,0,0,0.19), 0 6px 6px rgba(0,0,0,0.23)"

# ===== COMPONENT STYLES =====
# Main window style
MAIN_WINDOW_STYLE = f"""
    QMainWindow {{
        background-color: {GRAY_LIGHTER};
    }}
    QStatusBar {{
        background-color: {PRIMARY_DARK};
        color: {WHITE};
        padding: {SPACING_MEDIUM}px;
    }}
"""

# Button styles
BUTTON_PRIMARY_STYLE = f"""
    QPushButton {{
        background-color: {PRIMARY};
        color: {WHITE};
        border: none;
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: {PRIMARY_DARK};
    }}
    QPushButton:pressed {{
        background-color: {PRIMARY_DARK};
        padding-top: {SPACING_MEDIUM + 1}px;
        padding-bottom: {SPACING_MEDIUM - 1}px;
    }}
    QPushButton:disabled {{
        background-color: {GRAY_LIGHT};
        color: {GRAY_MEDIUM};
    }}
"""

BUTTON_SECONDARY_STYLE = f"""
    QPushButton {{
        background-color: {SECONDARY};
        color: {WHITE};
        border: none;
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: {SECONDARY_DARK};
    }}
    QPushButton:pressed {{
        background-color: {SECONDARY_DARK};
        padding-top: {SPACING_MEDIUM + 1}px;
        padding-bottom: {SPACING_MEDIUM - 1}px;
    }}
    QPushButton:disabled {{
        background-color: {GRAY_LIGHT};
        color: {GRAY_MEDIUM};
    }}
"""

BUTTON_DANGER_STYLE = f"""
    QPushButton {{
        background-color: {ERROR};
        color: {WHITE};
        border: none;
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: #D32F2F;
    }}
    QPushButton:pressed {{
        background-color: #B71C1C;
        padding-top: {SPACING_MEDIUM + 1}px;
        padding-bottom: {SPACING_MEDIUM - 1}px;
    }}
"""

BUTTON_FLAT_STYLE = f"""
    QPushButton {{
        background-color: transparent;
        color: {PRIMARY};
        border: none;
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: rgba(25, 118, 210, 0.1);
        color: {PRIMARY_DARK};
    }}
    QPushButton:pressed {{
        background-color: rgba(25, 118, 210, 0.2);
    }}
"""

# Input field styles
INPUT_STYLE = f"""
    QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit {{
        background-color: {WHITE};
        border: {BORDER_WIDTH}px solid {GRAY_LIGHT};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_MEDIUM}px;
        color: {DARK};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus {{
        border: {BORDER_WIDTH}px solid {PRIMARY};
    }}
    QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {{
        background-color: {GRAY_LIGHTER};
        color: {GRAY_MEDIUM};
    }}
"""

# Combobox style
COMBOBOX_STYLE = f"""
    QComboBox {{
        background-color: {WHITE};
        border: {BORDER_WIDTH}px solid {GRAY_LIGHT};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_MEDIUM}px;
        padding-right: {SPACING_XLARGE}px;
        color: {DARK};
        min-height: 20px;
    }}
    QComboBox:focus {{
        border: {BORDER_WIDTH}px solid {PRIMARY};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 20px;
        border-left-width: 0px;
        border-top-right-radius: {BORDER_RADIUS_MEDIUM}px;
        border-bottom-right-radius: {BORDER_RADIUS_MEDIUM}px;
    }}
    QComboBox::down-arrow {{
        image: url(src/assets/icons/chevron-down.png);
    }}
    QComboBox QAbstractItemView {{
        background-color: {WHITE};
        border: {BORDER_WIDTH}px solid {PRIMARY_LIGHT};
        selection-background-color: {PRIMARY_LIGHT};
        selection-color: {WHITE};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
    }}
"""

# Table styles
TABLE_STYLE = f"""
    QTableView {{
        background-color: {WHITE};
        alternate-background-color: {GRAY_LIGHTER};
        border: {BORDER_WIDTH}px solid {GRAY_LIGHT};
        border-radius: {BORDER_RADIUS_SMALL}px;
        gridline-color: {GRAY_LIGHT};
    }}
    QTableView::item {{
        padding: {SPACING_MEDIUM}px;
    }}
    QTableView::item:selected {{
        background-color: {PRIMARY_LIGHT};
        color: {WHITE};
    }}
    QHeaderView::section {{
        background-color: {PRIMARY_DARK};
        color: {WHITE};
        padding: {SPACING_MEDIUM}px;
        border: none;
        font-weight: bold;
    }}
    QHeaderView::section:horizontal {{
        border-right: 1px solid {PRIMARY_LIGHT};
    }}
    QTableView QTableCornerButton::section {{
        background-color: {PRIMARY_DARK};
    }}
"""

# Tab widget style
TAB_STYLE = f"""
    QTabWidget::pane {{
        border: 1px solid {GRAY_LIGHT};
        border-radius: {BORDER_RADIUS_SMALL}px;
        background-color: {WHITE};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {GRAY_LIGHTER};
        color: {GRAY_DARK};
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
        border: 1px solid {GRAY_LIGHT};
        border-bottom: none;
        border-top-left-radius: {BORDER_RADIUS_SMALL}px;
        border-top-right-radius: {BORDER_RADIUS_SMALL}px;
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background-color: {WHITE};
        color: {PRIMARY};
        border-bottom: none;
        border-top: 2px solid {PRIMARY};
    }}
    QTabBar::tab:!selected {{
        margin-top: 2px;
    }}
"""

# Group box style
GROUP_BOX_STYLE = f"""
    QGroupBox {{
        background-color: {WHITE};
        border: 1px solid {GRAY_LIGHT};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        margin-top: 1.5ex;
        font-weight: bold;
        color: {PRIMARY_DARK};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        padding: 0 {SPACING_MEDIUM}px;
        left: {SPACING_MEDIUM}px;
    }}
"""

# Label styles
LABEL_HEADER_STYLE = f"""
    QLabel {{
        color: {PRIMARY_DARK};
        font-size: {FONT_SIZE_XLARGE}pt;
        font-weight: bold;
    }}
"""

LABEL_SUBHEADER_STYLE = f"""
    QLabel {{
        color: {PRIMARY};
        font-size: {FONT_SIZE_LARGE}pt;
        font-weight: bold;
    }}
"""

# Status label styles
STATUS_STYLES = {
    "error": f"""
        QLabel {{
            background-color: rgba(244, 67, 54, 0.1);
            color: #D32F2F;
            border: 1px solid rgba(244, 67, 54, 0.3);
            padding: {SPACING_MEDIUM}px;
            border-radius: {BORDER_RADIUS_MEDIUM}px;
            font-weight: bold;
        }}
    """,
    "success": f"""
        QLabel {{
            background-color: rgba(0, 200, 83, 0.1);
            color: #00701A;
            border: 1px solid rgba(0, 200, 83, 0.3);
            padding: {SPACING_MEDIUM}px;
            border-radius: {BORDER_RADIUS_MEDIUM}px;
            font-weight: bold;
        }}
    """,
    "warning": f"""
        QLabel {{
            background-color: rgba(255, 214, 0, 0.1);
            color: #FF8F00;
            border: 1px solid rgba(255, 214, 0, 0.3);
            padding: {SPACING_MEDIUM}px;
            border-radius: {BORDER_RADIUS_MEDIUM}px;
            font-weight: bold;
        }}
    """,
    "info": f"""
        QLabel {{
            background-color: rgba(33, 150, 243, 0.1);
            color: #0D47A1;
            border: 1px solid rgba(33, 150, 243, 0.3);
            padding: {SPACING_MEDIUM}px;
            border-radius: {BORDER_RADIUS_MEDIUM}px;
            font-weight: bold;
        }}
    """
}

# Card container style
CARD_STYLE = f"""
    QFrame {{
        background-color: {WHITE};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        border: none;
    }}
"""

# Menu styles
MENU_STYLE = f"""
    QMenuBar {{
        background-color: {PRIMARY_DARK};
        color: {WHITE};
    }}
    QMenuBar::item {{
        background-color: transparent;
        padding: {SPACING_MEDIUM}px {SPACING_LARGE}px;
    }}
    QMenuBar::item:selected {{
        background-color: {PRIMARY};
    }}
    QMenu {{
        background-color: {WHITE};
        border: 1px solid {GRAY_LIGHT};
    }}
    QMenu::item {{
        padding: {SPACING_MEDIUM}px {SPACING_XLARGE}px;
    }}
    QMenu::item:selected {{
        background-color: {PRIMARY_LIGHT};
        color: {WHITE};
    }}
"""

# Scroll bar style
SCROLLBAR_STYLE = f"""
    QScrollBar:vertical {{
        border: none;
        background-color: {GRAY_LIGHTER};
        width: 10px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background-color: {GRAY_MEDIUM};
        border-radius: 5px;
        min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {PRIMARY_LIGHT};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        border: none;
        background-color: {GRAY_LIGHTER};
        height: 10px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {GRAY_MEDIUM};
        border-radius: 5px;
        min-width: 20px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {PRIMARY_LIGHT};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
"""

# Dashboard card style
DASHBOARD_CARD_STYLE = f"""
    QFrame.dashboardCard {{
        background-color: {WHITE};
        border-radius: {BORDER_RADIUS_MEDIUM}px;
        padding: {SPACING_LARGE}px;
    }}
    QLabel.cardTitle {{
        color: {GRAY_DARK};
        font-size: {FONT_SIZE_MEDIUM}pt;
    }}
    QLabel.cardValue {{
        color: {PRIMARY_DARK};
        font-size: {FONT_SIZE_XXLARGE}pt;
        font-weight: bold;
    }}
"""

# Function to set the application style
def apply_styles(app):
    """Apply the custom styles to the application"""
    # Set application style to Fusion (modern cross-platform style)
    app.setStyle(QStyleFactory.create("Fusion"))
    
    # Apply custom palette
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(GRAY_LIGHTER))
    palette.setColor(QPalette.WindowText, QColor(DARK))
    palette.setColor(QPalette.Base, QColor(WHITE))
    palette.setColor(QPalette.AlternateBase, QColor(GRAY_LIGHTER))
    palette.setColor(QPalette.ToolTipBase, QColor(WHITE))
    palette.setColor(QPalette.ToolTipText, QColor(DARK))
    palette.setColor(QPalette.Text, QColor(DARK))
    palette.setColor(QPalette.Button, QColor(WHITE))
    palette.setColor(QPalette.ButtonText, QColor(DARK))
    palette.setColor(QPalette.Link, QColor(PRIMARY))
    palette.setColor(QPalette.Highlight, QColor(PRIMARY))
    palette.setColor(QPalette.HighlightedText, QColor(WHITE))
    
    # Set disabled colors
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(GRAY_MEDIUM))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(GRAY_MEDIUM))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(GRAY_MEDIUM))
    
    app.setPalette(palette)
    
    # Set global stylesheet
    app.setStyleSheet(
        MAIN_WINDOW_STYLE +
        BUTTON_PRIMARY_STYLE +
        BUTTON_SECONDARY_STYLE +
        BUTTON_DANGER_STYLE +
        BUTTON_FLAT_STYLE +
        INPUT_STYLE +
        COMBOBOX_STYLE +
        TABLE_STYLE +
        TAB_STYLE +
        GROUP_BOX_STYLE +
        MENU_STYLE +
        SCROLLBAR_STYLE
    )

# Set default font for the application
def set_default_font(app):
    """Set the default font for the application"""
    font = QFont(FONT_FAMILY, FONT_SIZE_MEDIUM)
    app.setFont(font)


