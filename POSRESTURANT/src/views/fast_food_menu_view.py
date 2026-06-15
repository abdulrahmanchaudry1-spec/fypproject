# Pizza Menu Management View
# This handles SALES ITEMS (menu items) - separate from purchase items (ingredients)

from datetime import datetime
import logging
import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog,
    QTabWidget, QTextEdit, QCheckBox, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent, QTimer
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy import or_

# Import models
from models import (
    FastFoodMenuItem, FastFoodCategory, Ingredient, FastFoodIngredient, 
    FastFoodSize, SessionLocal, Base, engine
)
from utils.sync_utils import trigger_menu_sync

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='pizza_menu_view.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )


def _friendly_duplicate_message(err: Exception, entity_label: str = "record") -> str:
    """Convert common DB unique/duplicate errors into a user-friendly warning message."""
    try:
        msg = str(getattr(err, "orig", err) or err)
    except Exception:
        msg = str(err)
    low = (msg or "").lower()

    if "duplicate entry" in low or "unique constraint" in low or "unique constraint failed" in low:
        # Best-effort hints
        hint = ""
        if "code" in low:
            hint = " (code already exists)"
        elif "name" in low:
            hint = " (name already exists)"
        return f"This {entity_label} already exists{hint}. Please use a different value."
    return f"Could not save {entity_label}. Please check your input and try again."

class FastFoodMenuView(QWidget):
    """Fast Food Menu Management View - Handles SALES ITEMS (menu items)"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        # Pagination state
        self.current_page = 1
        self.items_per_page = 50
        self.total_items = 0
        self.current_search_text = ""
        # Create a timer for debouncing search input (300ms delay for smooth search)
        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._perform_search)
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Enhanced Header with better prominence
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3498DB, stop:1 #2980B9);
                border-radius: 10px;
                padding: 15px;
            }
        """)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 10, 15, 10)
        
        header = QLabel("🍔 Fast Food Menu Management")
        header.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                color: white;
                background: transparent;
            }
        """)
        header_layout.addWidget(header)
        header_layout.addStretch()
        
        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)
        
        # Tab widget for different sections (wrapped in scroll area for low-res screens)
        self.tab_widget = QTabWidget()
        
        # Tab 1: Menu Items
        self.menu_items_tab = self.create_menu_items_tab()
        self.tab_widget.addTab(self.menu_items_tab, "Menu Items")
        
        # Tab 2: Categories
        self.categories_tab = self.create_categories_tab()
        self.tab_widget.addTab(self.categories_tab, "Categories")
        
        # Tab 3: Sizes & Pricing
        self.sizes_tab = self.create_sizes_tab()
        self.tab_widget.addTab(self.sizes_tab, "Sizes & Pricing")
        
        tabs_scroll = QScrollArea()
        tabs_scroll.setWidgetResizable(True)
        tabs_scroll.setFrameShape(QFrame.NoFrame)
        tabs_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        tabs_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        tabs_container = QWidget()
        tabs_container_layout = QVBoxLayout(tabs_container)
        tabs_container_layout.setContentsMargins(0, 0, 0, 0)
        tabs_container_layout.addWidget(self.tab_widget)
        tabs_scroll.setWidget(tabs_container)
        layout.addWidget(tabs_scroll, 1)
        self.setLayout(layout)
        
    def create_menu_items_tab(self):
        """Create the menu items management tab with improved UI and search"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Enhanced Toolbar with better styling
        toolbar_frame = QFrame()
        toolbar_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        
        add_btn = QPushButton("➕ Add New Fast Food Item")
        add_btn.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                font-weight: bold;
                padding: 10px 15px;
                border-radius: 6px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        add_btn.clicked.connect(self.add_new_fast_food_item)
        toolbar.addWidget(add_btn)
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498DB;
                color: white;
                font-weight: bold;
                padding: 10px 15px;
                border-radius: 6px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2980B9;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_menu_items)
        toolbar.addWidget(refresh_btn)
        
        toolbar.addStretch()
        
        # Enhanced Search with better styling
        search_label = QLabel("🔍")
        search_label.setStyleSheet("font-size: 18px; color: #7F8C8D;")
        toolbar.addWidget(search_label)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search fast food items... (min 2 characters)")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumWidth(300)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #BDC3C7;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 14px;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #3498DB;
                background-color: #F0F8FF;
            }
        """)
        # Real-time search with debouncing for smooth performance
        self.search_input.textChanged.connect(self._on_search_text_changed)
        self.search_input.returnPressed.connect(self._perform_search)
        toolbar.addWidget(self.search_input)
        
        toolbar_frame.setLayout(toolbar)
        layout.addWidget(toolbar_frame)
        
        # Enhanced Menu items table with better styling
        self.menu_table = QTableWidget()
        self.menu_table.setColumnCount(7)
        self.menu_table.setHorizontalHeaderLabels([
            "ID", "Image", "Name", "Category", "Base Price", "Sizes", "Actions"
        ])
        
        # Enhanced table styling
        self.menu_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                gridline-color: #ECF0F1;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #ECF0F1;
            }
            QTableWidget::item:selected {
                background-color: #3498DB;
                color: white;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
                border: none;
            }
        """)
        
        # Set table properties
        header = self.menu_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Image
        header.setSectionResizeMode(2, QHeaderView.Stretch)  # Name
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Category
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Base Price
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Sizes
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Actions
        
        # Enable alternating row colors for better visibility
        self.menu_table.setAlternatingRowColors(True)
        self.menu_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        layout.addWidget(self.menu_table)
        
        # Pagination controls
        pagination_frame = QFrame()
        pagination_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        pagination_layout = QHBoxLayout()
        pagination_layout.setContentsMargins(10, 5, 10, 5)
        
        # Page info label
        self.page_info_label = QLabel("Page 1 of 1")
        self.page_info_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 13px;")
        pagination_layout.addWidget(self.page_info_label)
        
        pagination_layout.addStretch()
        
        # Previous button
        self.prev_page_btn = QPushButton("◀ Previous")
        self.prev_page_btn.setEnabled(False)
        self.prev_page_btn.clicked.connect(self.go_to_previous_page)
        self.prev_page_btn.setStyleSheet("""
            QPushButton {
                background-color: #95A5A6;
                color: white;
                padding: 8px 15px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover:enabled {
                background-color: #7F8C8D;
            }
            QPushButton:disabled {
                background-color: #ECF0F1;
                color: #BDC3C7;
            }
        """)
        pagination_layout.addWidget(self.prev_page_btn)
        
        # Next button
        self.next_page_btn = QPushButton("Next ▶")
        self.next_page_btn.setEnabled(False)
        self.next_page_btn.clicked.connect(self.go_to_next_page)
        self.next_page_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498DB;
                color: white;
                padding: 8px 15px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover:enabled {
                background-color: #2980B9;
            }
            QPushButton:disabled {
                background-color: #ECF0F1;
                color: #BDC3C7;
            }
        """)
        pagination_layout.addWidget(self.next_page_btn)
        
        pagination_frame.setLayout(pagination_layout)
        layout.addWidget(pagination_frame)
        
        # Load initial data
        self.load_menu_items()
        
        widget.setLayout(layout)
        return widget
        
    def create_categories_tab(self):
        """Create the categories management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)

        # Header
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #8E44AD, stop:1 #6C3483);
                border-radius: 10px;
                padding: 12px;
            }
        """)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 8, 15, 8)
        header = QLabel("🏷️ Categories Management")
        header.setStyleSheet("""
            QLabel {
                font-size: 22px;
                font-weight: bold;
                color: white;
                background: transparent;
            }
        """)
        header_layout.addWidget(header)
        header_layout.addStretch()
        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)
        
        # Toolbar
        toolbar_frame = QFrame()
        toolbar_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        
        add_cat_btn = QPushButton("➕ Add Category")
        add_cat_btn.clicked.connect(self.add_new_category)
        add_cat_btn.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                font-weight: bold;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #229954; }
        """)
        toolbar.addWidget(add_cat_btn)

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(lambda: self.load_categories(getattr(self, "category_search_input", None).text().strip() if hasattr(self, "category_search_input") else ""))
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498DB;
                color: white;
                font-weight: bold;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #2980B9; }
        """)
        toolbar.addWidget(refresh_btn)
        
        toolbar.addStretch()

        # Search
        search_lbl = QLabel("🔍")
        search_lbl.setStyleSheet("font-size: 16px; color: #7F8C8D;")
        toolbar.addWidget(search_lbl)

        self.category_search_input = QLineEdit()
        self.category_search_input.setPlaceholderText("Search categories...")
        self.category_search_input.setClearButtonEnabled(True)
        self.category_search_input.setMinimumWidth(320)
        self.category_search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #BDC3C7;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #8E44AD;
                background-color: #FBF7FF;
            }
        """)
        toolbar.addWidget(self.category_search_input)

        # Debounced search
        self._category_search_timer = QTimer(self)
        self._category_search_timer.setSingleShot(True)
        self._category_search_timer.timeout.connect(lambda: self.load_categories(self.category_search_input.text().strip()))
        self.category_search_input.textChanged.connect(lambda _t: self._category_search_timer.start(250))
        
        toolbar_frame.setLayout(toolbar)
        layout.addWidget(toolbar_frame)
        
        # Categories table
        self.categories_table = QTableWidget()
        self.categories_table.setColumnCount(4)
        self.categories_table.setHorizontalHeaderLabels([
            "ID", "Name", "Description", "Actions"
        ])

        self.categories_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                gridline-color: #ECF0F1;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #ECF0F1;
            }
            QTableWidget::item:selected {
                background-color: #8E44AD;
                color: white;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
                border: none;
            }
        """)
        self.categories_table.setAlternatingRowColors(True)
        self.categories_table.setSelectionBehavior(QTableWidget.SelectRows)
        cat_header = self.categories_table.horizontalHeader()
        cat_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        cat_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Name
        cat_header.setSectionResizeMode(2, QHeaderView.Stretch)  # Description
        cat_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.categories_table)
        
        # Load categories
        self.load_categories()
        
        widget.setLayout(layout)
        return widget
        
    def create_sizes_tab(self):
        """Create the sizes and pricing management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)

        # Header
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #16A085, stop:1 #117A65);
                border-radius: 10px;
                padding: 12px;
            }
        """)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 8, 15, 8)
        header = QLabel("📏 Sizes & Pricing")
        header.setStyleSheet("""
            QLabel {
                font-size: 22px;
                font-weight: bold;
                color: white;
                background: transparent;
            }
        """)
        header_layout.addWidget(header)
        header_layout.addStretch()
        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)
        
        # Toolbar
        toolbar_frame = QFrame()
        toolbar_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        
        add_size_btn = QPushButton("➕ Add Size")
        add_size_btn.clicked.connect(self.add_new_size)
        add_size_btn.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                font-weight: bold;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #229954; }
        """)
        toolbar.addWidget(add_size_btn)

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(lambda: self.load_sizes(getattr(self, "sizes_search_input", None).text().strip() if hasattr(self, "sizes_search_input") else ""))
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498DB;
                color: white;
                font-weight: bold;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #2980B9; }
        """)
        toolbar.addWidget(refresh_btn)
        
        toolbar.addStretch()

        # Search
        search_lbl = QLabel("🔍")
        search_lbl.setStyleSheet("font-size: 16px; color: #7F8C8D;")
        toolbar.addWidget(search_lbl)

        self.sizes_search_input = QLineEdit()
        self.sizes_search_input.setPlaceholderText("Search sizes (item / size / price)...")
        self.sizes_search_input.setClearButtonEnabled(True)
        self.sizes_search_input.setMinimumWidth(360)
        self.sizes_search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #BDC3C7;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #16A085;
                background-color: #F0FFFB;
            }
        """)
        toolbar.addWidget(self.sizes_search_input)

        self._sizes_search_timer = QTimer(self)
        self._sizes_search_timer.setSingleShot(True)
        self._sizes_search_timer.timeout.connect(lambda: self.load_sizes(self.sizes_search_input.text().strip()))
        self.sizes_search_input.textChanged.connect(lambda _t: self._sizes_search_timer.start(250))
        
        toolbar_frame.setLayout(toolbar)
        layout.addWidget(toolbar_frame)
        
        # Sizes table
        self.sizes_table = QTableWidget()
        self.sizes_table.setColumnCount(6)
        self.sizes_table.setHorizontalHeaderLabels([
            "ID", "Fast Food Item", "Size", "Description", "Price", "Actions"
        ])

        self.sizes_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                gridline-color: #ECF0F1;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #ECF0F1;
            }
            QTableWidget::item:selected {
                background-color: #16A085;
                color: white;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
                border: none;
            }
        """)
        self.sizes_table.setAlternatingRowColors(True)
        self.sizes_table.setSelectionBehavior(QTableWidget.SelectRows)
        sz_header = self.sizes_table.horizontalHeader()
        sz_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        sz_header.setSectionResizeMode(1, QHeaderView.Stretch)  # item
        sz_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # size
        sz_header.setSectionResizeMode(3, QHeaderView.Stretch)  # desc
        sz_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # price
        sz_header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # actions
        
        layout.addWidget(self.sizes_table)
        
        # Load sizes
        self.load_sizes()
        
        widget.setLayout(layout)
        return widget
        
    def load_menu_items(self, search_text: str = "", page: int = 1):
        """Load menu items from database with pagination and search - efficient query"""
        try:
            # Build base query
            query = self.session.query(FastFoodMenuItem)
            
            # Apply text search across name, description, and code
            if search_text:
                search_like = f"%{search_text}%"
                query = query.filter(or_(
                    FastFoodMenuItem.name.ilike(search_like),
                    FastFoodMenuItem.description.ilike(search_like),
                    FastFoodMenuItem.code.ilike(search_like)
                ))
            
            # Get total count for pagination
            self.total_items = query.count()
            
            # Calculate offset for pagination
            offset = (page - 1) * self.items_per_page
            
            # Apply pagination and ordering
            # IMPORTANT: Sort by Product ID (ascending) instead of name (requested)
            menu_items = query.order_by(FastFoodMenuItem.id.asc()).offset(offset).limit(self.items_per_page).all()
            
            # Clear and populate table
            self.menu_table.setRowCount(len(menu_items))
            
            for row, item in enumerate(menu_items):
                # ID
                id_item = QTableWidgetItem(str(item.id))
                id_item.setTextAlignment(Qt.AlignCenter)
                self.menu_table.setItem(row, 0, id_item)
                
                # Image
                if item.image_path and os.path.exists(item.image_path):
                    image_label = QLabel()
                    pixmap = QPixmap(item.image_path)
                    if not pixmap.isNull():
                        scaled_pixmap = pixmap.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        image_label.setPixmap(scaled_pixmap)
                        image_label.setAlignment(Qt.AlignCenter)
                        image_label.setStyleSheet("border: 1px solid #BDC3C7; border-radius: 4px; padding: 2px;")
                    else:
                        image_label.setText("❌")
                        image_label.setAlignment(Qt.AlignCenter)
                else:
                    image_label = QLabel("📷")
                    image_label.setAlignment(Qt.AlignCenter)
                    image_label.setStyleSheet("color: #95A5A6; font-size: 20px;")
                
                self.menu_table.setCellWidget(row, 1, image_label)
                
                # Name
                name_item = QTableWidgetItem(item.name)
                name_item.setFont(QFont("Arial", 11, QFont.Bold))
                self.menu_table.setItem(row, 2, name_item)
                
                # Category
                category_name = item.category.name if item.category else "No Category"
                category_item = QTableWidgetItem(category_name)
                category_item.setTextAlignment(Qt.AlignCenter)
                self.menu_table.setItem(row, 3, category_item)
                
                # Base Price
                price_item = QTableWidgetItem(f"Rs. {item.base_price:.2f}")
                price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.menu_table.setItem(row, 4, price_item)
                
                # Available Sizes
                sizes_text = ", ".join([size.size_name for size in item.fast_food_sizes if size.is_available]) if item.fast_food_sizes else "No sizes"
                sizes_item = QTableWidgetItem(sizes_text)
                sizes_item.setTextAlignment(Qt.AlignLeft)
                self.menu_table.setItem(row, 5, sizes_item)
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                actions_layout.setContentsMargins(5, 0, 5, 0)
                actions_layout.setSpacing(5)
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Fast Food Item")
                edit_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #3498DB;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover {
                        background-color: #2980B9;
                    }
                """)
                edit_btn.clicked.connect(lambda checked, item=item: self.edit_fast_food_item(item))
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Fast Food Item")
                delete_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #E74C3C;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover {
                        background-color: #C0392B;
                    }
                """)
                delete_btn.clicked.connect(lambda checked, item=item: self.delete_fast_food_item(item))
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(delete_btn)
                actions_widget.setLayout(actions_layout)
                
                self.menu_table.setCellWidget(row, 6, actions_widget)
            
            # Update pagination controls
            self.update_pagination_controls()
                
        except Exception as e:
            logger.error(f"Error loading menu items: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load menu items: {e}")
            
    def load_categories(self, search_text: str = ""):
        """Load categories from database (with optional search)."""
        try:
            q = self.session.query(FastFoodCategory)
            if search_text:
                like = f"%{search_text}%"
                q = q.filter(or_(
                    FastFoodCategory.name.ilike(like),
                    FastFoodCategory.description.ilike(like),
                ))
            categories = q.order_by(FastFoodCategory.id.asc()).all()
            self.categories_table.setRowCount(len(categories))
            
            for row, category in enumerate(categories):
                self.categories_table.setItem(row, 0, QTableWidgetItem(str(category.id)))
                self.categories_table.setItem(row, 1, QTableWidgetItem(category.name))
                self.categories_table.setItem(row, 2, QTableWidgetItem(category.description or ""))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Category")
                edit_btn.clicked.connect(lambda checked, cat=category: self.edit_category(cat))
                edit_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #3498DB;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover { background-color: #2980B9; }
                """)
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Category")
                delete_btn.clicked.connect(lambda checked, cat=category: self.delete_category(cat))
                delete_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #E74C3C;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover { background-color: #C0392B; }
                """)
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(delete_btn)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_layout.setSpacing(6)
                actions_widget.setLayout(actions_layout)
                
                self.categories_table.setCellWidget(row, 3, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load categories: {e}")
            
    def load_sizes(self, search_text: str = ""):
        """Load sizes from database (with optional search)."""
        try:
            q = self.session.query(FastFoodSize)
            if search_text:
                like = f"%{search_text}%"
                # Search across size name, description, and menu item name
                q = q.join(FastFoodMenuItem, FastFoodSize.fast_food_menu_item_id == FastFoodMenuItem.id).filter(or_(
                    FastFoodSize.size_name.ilike(like),
                    FastFoodSize.size_description.ilike(like),
                    FastFoodMenuItem.name.ilike(like),
                ))
            sizes = q.order_by(FastFoodSize.id.asc()).all()
            self.sizes_table.setRowCount(len(sizes))
            
            for row, size in enumerate(sizes):
                self.sizes_table.setItem(row, 0, QTableWidgetItem(str(size.id)))
                self.sizes_table.setItem(row, 1, QTableWidgetItem(size.fast_food_menu_item.name if size.fast_food_menu_item else "Unknown"))
                self.sizes_table.setItem(row, 2, QTableWidgetItem(size.size_name))
                self.sizes_table.setItem(row, 3, QTableWidgetItem(size.size_description if size.size_description else "N/A"))
                price_item = QTableWidgetItem(f"Rs. {float(getattr(size, 'base_price', 0.0) or 0.0):.0f}")
                price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.sizes_table.setItem(row, 4, price_item)
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Size")
                edit_btn.clicked.connect(lambda checked, size=size: self.edit_size(size))
                edit_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #3498DB;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover { background-color: #2980B9; }
                """)
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Size")
                delete_btn.clicked.connect(lambda checked, size=size: self.delete_size(size))
                delete_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #E74C3C;
                        color: white;
                        border: none;
                        padding: 5px;
                        border-radius: 4px;
                        font-size: 14px;
                    }
                    QPushButton:hover { background-color: #C0392B; }
                """)
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(delete_btn)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_layout.setSpacing(6)
                actions_widget.setLayout(actions_layout)
                
                self.sizes_table.setCellWidget(row, 5, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load sizes: {e}")
            
    def add_new_fast_food_item(self):
        """Add a new fast food menu item"""
        dialog = FastFoodItemDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.refresh_menu_items()
            QMessageBox.information(self, "Success", "Fast Food Item added successfully!")
            
    def add_new_category(self):
        """Add a new fast food category"""
        dialog = CategoryDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_categories()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Category added successfully!")
            
    def add_new_size(self):
        """Add a new fast food size"""
        dialog = SizeDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_sizes()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Size added successfully!")
            
    def edit_size(self, size):
        """Edit a fast food size"""
        dialog = SizeDialog(self.session, self, size)
        if dialog.exec_() == QDialog.Accepted:
            self.load_sizes()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Size updated successfully!")
            
    def delete_size(self, size):
        """Delete a fast food size"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete size '{size.size_name}' for '{size.fast_food_menu_item.name if size.fast_food_menu_item else 'Unknown Item'}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(size)
                self.session.commit()
                self.load_sizes()
                self.data_changed.emit()
                trigger_menu_sync() # Auto-sync
                QMessageBox.information(self, "Success", "Size deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting size: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete size: {e}")
            
    def edit_fast_food_item(self, fast_food_item):
        """Edit a fast food menu item"""
        dialog = FastFoodItemDialog(self.session, self, fast_food_item)
        if dialog.exec_() == QDialog.Accepted:
            self.refresh_menu_items()
            QMessageBox.information(self, "Success", "Fast Food Item updated successfully!")
        
    def delete_fast_food_item(self, fast_food_item):
        """Delete a fast food menu item"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{fast_food_item.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(fast_food_item)
                self.session.commit()
                self.refresh_menu_items()
                trigger_menu_sync() # Auto-sync
                QMessageBox.information(self, "Success", "Fast Food Item deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting fast food item: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete fast food item: {e}")
                
    def edit_category(self, category):
        """Edit a fast food category"""
        dialog = CategoryDialog(self.session, self, category)
        if dialog.exec_() == QDialog.Accepted:
            self.load_categories()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Category updated successfully!")
        
    def delete_category(self, category):
        """Delete a fast food category"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{category.name}'? This will also remove all items in this category.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                # First, update all menu items in this category to have no category
                menu_items = self.session.query(FastFoodMenuItem).filter_by(category_id=category.id).all()
                for item in menu_items:
                    item.category_id = None
                
                # Then delete the category
                self.session.delete(category)
                self.session.commit()
                self.load_categories()
                self.data_changed.emit()
                trigger_menu_sync() # Auto-sync
                QMessageBox.information(self, "Success", "Category deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting category: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete category: {e}")
                self.session.rollback()
                
    def refresh_menu_items(self):
        """Refresh the menu items table"""
        # Reset search and pagination
        self.current_search_text = ""
        self.current_page = 1
        self.search_input.clear()
        self.load_menu_items("", page=1)
        self.data_changed.emit()
        
    def _on_search_text_changed(self):
        """Handle search text change with debouncing for smooth performance"""
        # Stop the timer if user is still typing
        self.search_timer.stop()
        # Restart the timer - will trigger search after 300ms of no typing
        # This prevents system freezing by waiting for user to stop typing
        self.search_timer.start(300)
    
    def _perform_search(self):
        """Perform the actual search after debounce delay - requires minimum 2 characters"""
        try:
            search_text = self.search_input.text().strip()
            
            # If search is empty, reset to show all items
            if not search_text:
                self.current_search_text = ""
                self.current_page = 1
                self.load_menu_items("", page=1)
                return
            
            # Only perform search if at least 2 characters are typed
            if len(search_text) >= 2:
                # Reset to page 1 when searching
                self.current_page = 1
                self.current_search_text = search_text
                self.load_menu_items(search_text, page=1)
            # If less than 2 characters, don't search yet (wait for more input)
            # Reset to show all items if less than 2 characters
            else:
                self.current_search_text = ""
                self.current_page = 1
                self.load_menu_items("", page=1)
                
        except Exception as e:
            logger.error(f"Error performing search: {e}")
    
    def update_pagination_controls(self):
        """Update pagination button states and page info"""
        try:
            total_pages = max(1, (self.total_items + self.items_per_page - 1) // self.items_per_page)
            
            # Update page info label
            self.page_info_label.setText(f"Page {self.current_page} of {total_pages} ({self.total_items} items)")
            
            # Enable/disable navigation buttons
            self.prev_page_btn.setEnabled(self.current_page > 1)
            self.next_page_btn.setEnabled(self.current_page < total_pages)
            
        except Exception as e:
            logger.error(f"Error updating pagination controls: {e}")
    
    def go_to_next_page(self):
        """Navigate to the next page"""
        try:
            total_pages = max(1, (self.total_items + self.items_per_page - 1) // self.items_per_page)
            if self.current_page < total_pages:
                self.current_page += 1
                self.load_menu_items(self.current_search_text, page=self.current_page)
        except Exception as e:
            logger.error(f"Error going to next page: {e}")
    
    def go_to_previous_page(self):
        """Navigate to the previous page"""
        try:
            if self.current_page > 1:
                self.current_page -= 1
                self.load_menu_items(self.current_search_text, page=self.current_page)
        except Exception as e:
            logger.error(f"Error going to previous page: {e}")


class FastFoodItemDialog(QDialog):
    """Dialog for adding/editing fast food menu items"""
    
    def __init__(self, session, parent=None, fast_food_item=None):
        super().__init__(parent)
        self.session = session
        self.fast_food_item = fast_food_item
        self.is_edit = fast_food_item is not None
        # Staged recipe (ingredients + quantity per size). Saved when user clicks Save.
        # Each entry is: {"ingredient_id": int, "quantity": float, "fast_food_size_id": Optional[int]}
        self.recipe_rows = []
        self._ingredients_by_id = {}
        self._sizes_by_id = {}
        
        self.setWindowTitle("Edit Fast Food Item" if self.is_edit else "Add New Fast Food Item")
        self.setModal(True)
        # Fit dialog to screen (important for low-resolution displays)
        try:
            from PyQt5.QtWidgets import QApplication
            screen = QApplication.primaryScreen()
            geo = screen.availableGeometry() if screen else None
            max_w = int((geo.width() if geo else 1200) * 0.95)
            max_h = int((geo.height() if geo else 800) * 0.90)
            self.setMinimumSize(620, 520)
            self.resize(min(1200, max_w), min(780, max_h))
        except Exception:
            self.setMinimumSize(620, 520)
            self.resize(1000, 700)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Make the dialog vertically scrollable so all sections are accessible on smaller screens
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        form_container = QWidget()
        form_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # Form layout
        form_layout = QGridLayout(form_container)
        form_layout.setSpacing(10)
        
        # Name
        name_label = QLabel("Name:")
        name_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(name_label, 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter fast food item name")
        self.name_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        form_layout.addWidget(self.name_input, 0, 1)
        
        # Code
        code_label = QLabel("Code:")
        code_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(code_label, 1, 0)
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("Enter unique code")
        self.code_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        form_layout.addWidget(self.code_input, 1, 1)
        
        # Category
        category_label = QLabel("Category:")
        category_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(category_label, 2, 0)
        self.category_combo = QComboBox()
        self.category_combo.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        self.load_categories()
        form_layout.addWidget(self.category_combo, 2, 1)

        # Kitchen Type (printer routing group)
        kitchen_type_label = QLabel("Kitchen Type:")
        kitchen_type_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(kitchen_type_label, 3, 0)
        self.kitchen_type_combo = QComboBox()
        self.kitchen_type_combo.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        self.kitchen_type_combo.addItem("Cafe", "cafe")
        self.kitchen_type_combo.addItem("Barbeque", "barbeque")
        form_layout.addWidget(self.kitchen_type_combo, 3, 1)
        
        # Description
        desc_label = QLabel("Description:")
        desc_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(desc_label, 4, 0)
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(80)
        self.description_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        form_layout.addWidget(self.description_input, 4, 1)
        
        # Spice Level
        spice_label = QLabel("Spice Level:")
        spice_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(spice_label, 5, 0)
        self.spice_level_combo = QComboBox()
        self.spice_level_combo.addItems(["Mild", "Medium", "Hot", "Extra Hot"])
        self.spice_level_combo.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        form_layout.addWidget(self.spice_level_combo, 5, 1)
        
        # Preparation Time
        prep_label = QLabel("Preparation Time (mins):")
        prep_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(prep_label, 6, 0)
        self.preparation_time = QSpinBox()
        self.preparation_time.setRange(1, 120)
        self.preparation_time.setValue(15)
        self.preparation_time.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        form_layout.addWidget(self.preparation_time, 6, 1)
        
        # Base Pricing
        pricing_layout = QGridLayout()
        
        price_label = QLabel("Base Price (Rs.):")
        price_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        pricing_layout.addWidget(price_label, 0, 0)
        self.base_price = QDoubleSpinBox()
        self.base_price.setMaximum(9999.99)
        self.base_price.setDecimals(2)
        self.base_price.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        pricing_layout.addWidget(self.base_price, 0, 1)
        
        form_layout.addLayout(pricing_layout, 7, 0, 1, 2)
        
        # Note about custom sizing
        note_label = QLabel("💡 Note: Custom sizes and pricing can be added in the 'Sizes & Pricing' tab")
        note_label.setStyleSheet("color: #7F8C8D; font-style: italic;")
        form_layout.addWidget(note_label, 8, 0, 1, 2)
        
        # Image Section
        image_group = QGroupBox("📸 Item Image")
        image_layout = QVBoxLayout()
        
        # Current image display
        self.image_label = QLabel("No image selected")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(200, 150)
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-style: italic;
            }
        """)
        image_layout.addWidget(self.image_label)
        
        # Image buttons
        image_buttons_layout = QHBoxLayout()
        
        self.upload_btn = QPushButton("📁 Upload Image")
        self.upload_btn.clicked.connect(self.upload_image)
        self.upload_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 8px;")
        
        self.remove_image_btn = QPushButton("🗑️ Remove Image")
        self.remove_image_btn.clicked.connect(self.remove_image)
        self.remove_image_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 8px;")
        self.remove_image_btn.setEnabled(False)
        
        image_buttons_layout.addWidget(self.upload_btn)
        image_buttons_layout.addWidget(self.remove_image_btn)
        image_layout.addLayout(image_buttons_layout)
        
        image_group.setLayout(image_layout)
        form_layout.addWidget(image_group, 9, 0, 1, 2)

        # Ingredients / Recipe Section
        recipe_group = QGroupBox("🥗 Ingredients / Recipe")
        recipe_layout = QVBoxLayout()
        recipe_layout.setSpacing(8)

        recipe_controls = QGridLayout()
        recipe_controls.setHorizontalSpacing(10)
        recipe_controls.setVerticalSpacing(6)

        self.ingredient_combo = QComboBox()
        self.ingredient_combo.setMinimumWidth(260)
        self.ingredient_combo.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        recipe_controls.addWidget(QLabel("Ingredient:"), 0, 0)
        recipe_controls.addWidget(self.ingredient_combo, 0, 1, 1, 3)

        # Size selector (Standard or one of the custom sizes for this menu item)
        self.size_combo = QComboBox()
        self.size_combo.setMinimumWidth(180)
        self.size_combo.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        recipe_controls.addWidget(QLabel("Size:"), 0, 4)
        recipe_controls.addWidget(self.size_combo, 0, 5)

        self.ingredient_qty = QDoubleSpinBox()
        self.ingredient_qty.setMaximum(999999.0)
        self.ingredient_qty.setDecimals(3)
        self.ingredient_qty.setSingleStep(0.1)
        self.ingredient_qty.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        self.ingredient_qty.setMinimumWidth(120)
        recipe_controls.addWidget(QLabel("Qty:"), 0, 6)
        recipe_controls.addWidget(self.ingredient_qty, 0, 7)

        add_update_btn = QPushButton("➕ Add/Update")
        add_update_btn.setToolTip("Add this ingredient to the recipe (or update quantity if already added)")
        add_update_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 8px; border-radius: 5px;")
        add_update_btn.clicked.connect(self.add_or_update_recipe_item)
        recipe_controls.addWidget(add_update_btn, 0, 8)

        remove_btn = QPushButton("🗑️ Remove Selected")
        remove_btn.setToolTip("Remove selected ingredient from the recipe")
        remove_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 8px; border-radius: 5px;")
        remove_btn.clicked.connect(self.remove_selected_recipe_item)
        recipe_controls.addWidget(remove_btn, 0, 9)

        recipe_controls.setColumnStretch(1, 1)
        recipe_controls.setColumnStretch(2, 1)
        recipe_controls.setColumnStretch(3, 1)
        recipe_layout.addLayout(recipe_controls)

        self.recipe_table = QTableWidget()
        self.recipe_table.setColumnCount(5)
        self.recipe_table.setHorizontalHeaderLabels(["Ingredient", "Size", "Unit", "Quantity", "Cost"])
        recipe_header = self.recipe_table.horizontalHeader()
        recipe_header.setSectionResizeMode(0, QHeaderView.Stretch)
        recipe_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # size
        recipe_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        recipe_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        recipe_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.recipe_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.recipe_table.setMinimumHeight(180)
        self.recipe_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.recipe_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                gridline-color: #ECF0F1;
                font-size: 13px;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                padding: 8px;
                font-weight: bold;
                border: none;
            }
        """)
        recipe_layout.addWidget(self.recipe_table)
        recipe_group.setLayout(recipe_layout)
        recipe_group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        form_layout.addWidget(recipe_group, 10, 0, 1, 2)
        
        # Options Section
        options_group = QGroupBox("Options")
        options_layout = QGridLayout()
        
        self.is_vegetarian = QCheckBox("Vegetarian")
        options_layout.addWidget(self.is_vegetarian, 0, 0)
        
        self.is_gluten_free = QCheckBox("Gluten Free")
        options_layout.addWidget(self.is_gluten_free, 0, 1)
        
        self.is_available = QCheckBox("Available")
        self.is_available.setChecked(True)
        options_layout.addWidget(self.is_available, 1, 0)
        
        self.is_featured = QCheckBox("Featured")
        options_layout.addWidget(self.is_featured, 1, 1)
        
        self.not_discounted = QCheckBox("Not Discounted (exclude from order discounts)")
        self.not_discounted.setToolTip("When checked, percentage/fixed discounts will NOT be applied to this item in fast food orders.")
        options_layout.addWidget(self.not_discounted, 2, 0)
        
        options_group.setLayout(options_layout)
        form_layout.addWidget(options_group, 11, 0, 1, 2)

        # Let the recipe section take extra vertical space so it doesn't get squashed
        try:
            form_layout.setRowStretch(10, 1)
        except Exception:
            pass

        scroll_area.setWidget(form_container)
        layout.addWidget(scroll_area, 1)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_item)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 8px;")
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)

        # Load ingredient choices once UI exists
        self.load_ingredients_catalog()
        self.populate_ingredient_combo()
        self.populate_size_combo()
        
    def load_categories(self):
        """Load categories into combo box"""
        try:
            # Try to load with is_active filter first, fallback to all if field doesn't exist
            try:
                categories = self.session.query(FastFoodCategory).filter_by(is_active=True).all()
            except:
                categories = self.session.query(FastFoodCategory).all()
                
            for category in categories:
                self.category_combo.addItem(category.name, category.id)
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
            
    def load_data(self):
        """Load existing data for editing"""
        if self.is_edit and self.fast_food_item:
            self.name_input.setText(self.fast_food_item.name)
            self.code_input.setText(self.fast_food_item.code or "")
            self.description_input.setPlainText(self.fast_food_item.description or "")
            self.base_price.setValue(self.fast_food_item.base_price)
            self.is_vegetarian.setChecked(self.fast_food_item.is_vegetarian)
            self.is_gluten_free.setChecked(self.fast_food_item.is_gluten_free)
            self.spice_level_combo.setCurrentText(self.fast_food_item.spice_level)
            self.preparation_time.setValue(self.fast_food_item.preparation_time)
            self.is_available.setChecked(self.fast_food_item.is_available)
            self.is_featured.setChecked(self.fast_food_item.is_featured)
            self.not_discounted.setChecked(getattr(self.fast_food_item, 'not_discounted', False))

            # Kitchen type
            try:
                kt = (getattr(self.fast_food_item, "kitchen_type", None) or "cafe").strip().lower()
            except Exception:
                kt = "cafe"
            idx = self.kitchen_type_combo.findData(kt)
            if idx >= 0:
                self.kitchen_type_combo.setCurrentIndex(idx)
            
            # Set category
            if self.fast_food_item.category_id:
                index = self.category_combo.findData(self.fast_food_item.category_id)
                if index >= 0:
                    self.category_combo.setCurrentIndex(index)
            
            # Load image if exists
            if self.fast_food_item.image_path:
                self.load_image(self.fast_food_item.image_path)

            # Load recipe mappings
            self.load_recipe_items()
        else:
            # New item: start with empty recipe
            self.recipe_rows = []
            self.refresh_recipe_table()

    def load_ingredients_catalog(self):
        """Cache ingredient list for lookups and cost calculation."""
        try:
            ingredients = self.session.query(Ingredient).order_by(Ingredient.name.asc()).all()
            self._ingredients_by_id = {ing.id: ing for ing in ingredients}
        except Exception as e:
            logger.error(f"Error loading ingredients catalog: {e}")
            self._ingredients_by_id = {}

    def populate_ingredient_combo(self):
        """Populate ingredient dropdown from cached catalog."""
        self.ingredient_combo.clear()
        for ing in self._ingredients_by_id.values():
            label = f"{ing.name} ({ing.unit})" if ing.unit else ing.name
            self.ingredient_combo.addItem(label, ing.id)

    def populate_size_combo(self):
        """Populate sizes dropdown for this menu item (Standard + any FastFoodSize rows)."""
        self.size_combo.clear()
        self._sizes_by_id = {}

        # Standard/base recipe
        self.size_combo.addItem("Standard", None)

        if not (self.is_edit and self.fast_food_item and self.fast_food_item.id):
            return
        try:
            sizes = (
                self.session.query(FastFoodSize)
                .filter_by(fast_food_menu_item_id=self.fast_food_item.id)
                .order_by(FastFoodSize.size_name.asc())
                .all()
            )
            for s in sizes:
                self._sizes_by_id[s.id] = s
                self.size_combo.addItem(s.size_name, s.id)
        except Exception as e:
            logger.error(f"Error loading sizes for recipe combo: {e}")

    def load_recipe_items(self):
        """Load FastFoodIngredient rows for the current menu item into staged state."""
        if not (self.is_edit and self.fast_food_item and self.fast_food_item.id):
            self.recipe_rows = []
            self.refresh_recipe_table()
            return

        try:
            mappings = (
                self.session.query(FastFoodIngredient)
                .filter_by(fast_food_menu_item_id=self.fast_food_item.id)
                .all()
            )
            self.recipe_rows = [
                {
                    "ingredient_id": m.ingredient_id,
                    "fast_food_size_id": getattr(m, "fast_food_size_id", None),
                    "quantity": float(m.quantity or 0.0),
                }
                for m in mappings
            ]
            self.refresh_recipe_table()
        except Exception as e:
            logger.error(f"Error loading recipe items: {e}")
            self.recipe_rows = []
            self.refresh_recipe_table()

    def refresh_recipe_table(self):
        """Render staged recipe rows into the table."""
        try:
            self.recipe_table.setRowCount(len(self.recipe_rows))
            for row_idx, row in enumerate(self.recipe_rows):
                ing = self._ingredients_by_id.get(row["ingredient_id"])
                ing_name = ing.name if ing else f"Ingredient #{row['ingredient_id']}"
                unit = ing.unit if (ing and ing.unit) else ""
                qty = float(row.get("quantity") or 0.0)
                size_id = row.get("fast_food_size_id")
                size_name = "Standard"
                if size_id:
                    s = self._sizes_by_id.get(size_id) or self.session.query(FastFoodSize).filter_by(id=size_id).first()
                    if s:
                        self._sizes_by_id[s.id] = s
                        size_name = s.size_name
                price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                cost = qty * price

                self.recipe_table.setItem(row_idx, 0, QTableWidgetItem(ing_name))
                self.recipe_table.setItem(row_idx, 1, QTableWidgetItem(size_name))
                self.recipe_table.setItem(row_idx, 2, QTableWidgetItem(unit))
                qty_item = QTableWidgetItem(f"{qty:.3f}")
                qty_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.recipe_table.setItem(row_idx, 3, qty_item)
                cost_item = QTableWidgetItem(f"Rs. {cost:.2f}")
                cost_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.recipe_table.setItem(row_idx, 4, cost_item)
        except Exception as e:
            logger.error(f"Error refreshing recipe table: {e}")

    def add_or_update_recipe_item(self):
        """Add ingredient to staged recipe or update quantity if already present."""
        ing_id = self.ingredient_combo.currentData()
        size_id = self.size_combo.currentData()
        qty = float(self.ingredient_qty.value())

        if not ing_id:
            QMessageBox.warning(self, "Validation Error", "Please select an ingredient.")
            return
        if qty <= 0:
            QMessageBox.warning(self, "Validation Error", "Quantity must be greater than 0.")
            return

        for r in self.recipe_rows:
            if r["ingredient_id"] == ing_id and (r.get("fast_food_size_id") or None) == (size_id or None):
                r["quantity"] = qty
                self.refresh_recipe_table()
                return

        self.recipe_rows.append({"ingredient_id": int(ing_id), "fast_food_size_id": (int(size_id) if size_id else None), "quantity": qty})
        self.refresh_recipe_table()

    def remove_selected_recipe_item(self):
        """Remove currently selected ingredient row from staged recipe."""
        selected = self.recipe_table.currentRow()
        if selected < 0 or selected >= len(self.recipe_rows):
            QMessageBox.information(self, "Remove Ingredient", "Please select a recipe row to remove.")
            return
        del self.recipe_rows[selected]
        self.refresh_recipe_table()

    def _sync_recipe_to_db(self, menu_item_id: int):
        """Persist staged recipe into `fast_food_ingredients` table (FastFoodIngredient ORM)."""
        desired = {
            (int(r["ingredient_id"]), (int(r["fast_food_size_id"]) if r.get("fast_food_size_id") else None)): float(r.get("quantity") or 0.0)
            for r in self.recipe_rows
            if r.get("ingredient_id")
        }

        existing = (
            self.session.query(FastFoodIngredient)
            .filter_by(fast_food_menu_item_id=menu_item_id)
            .all()
        )
        existing_by_key = {}
        duplicates = []
        for m in existing:
            key = (int(m.ingredient_id), (int(getattr(m, "fast_food_size_id", None)) if getattr(m, "fast_food_size_id", None) else None))
            if key in existing_by_key:
                duplicates.append(m)
            else:
                existing_by_key[key] = m
        for d in duplicates:
            self.session.delete(d)

        # Delete removed mappings
        for key, mapping in list(existing_by_key.items()):
            if key not in desired:
                self.session.delete(mapping)

        # Upsert desired mappings
        for (ing_id, size_id), qty in desired.items():
            ing = self._ingredients_by_id.get(ing_id) or self.session.query(Ingredient).filter_by(id=ing_id).first()
            price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
            cost_per_item = qty * price

            key = (ing_id, size_id)
            if key in existing_by_key:
                m = existing_by_key[key]
                m.quantity = qty
                m.cost_per_item = cost_per_item
                m.fast_food_size_id = size_id
            else:
                self.session.add(FastFoodIngredient(
                    fast_food_menu_item_id=menu_item_id,
                    ingredient_id=ing_id,
                    fast_food_size_id=size_id,
                    quantity=qty,
                    cost_per_item=cost_per_item
                ))
                
    def upload_image(self):
        """Upload an image for the fast food item"""
        from PyQt5.QtWidgets import QFileDialog
        from PyQt5.QtGui import QPixmap
        import os
        
        # Open file dialog for image selection
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Select Image", 
            "", 
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif);;All Files (*)"
        )
        
        if file_path:
            # Validate file size (max 5MB)
            file_size = os.path.getsize(file_path) / (1024 * 1024)  # Convert to MB
            if file_size > 5:
                QMessageBox.warning(self, "File Too Large", "Image file size must be less than 5MB!")
                return
            
            # Load and display the image
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.warning(self, "Invalid Image", "Selected file is not a valid image!")
                return
            
            # Store the file path for later use
            self.selected_image_path = file_path
            self.load_image(file_path)
            
    def load_image(self, image_path):
        """Load and display an image"""
        from PyQt5.QtGui import QPixmap
        
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            # Scale image to fit the label while maintaining aspect ratio
            scaled_pixmap = pixmap.scaled(
                200, 150, 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            self.image_label.setPixmap(scaled_pixmap)
            self.image_label.setStyleSheet("border: none; background-color: transparent;")
            self.remove_image_btn.setEnabled(True)
        else:
            self.image_label.setText("Failed to load image")
            self.remove_image_btn.setEnabled(False)
            
    def remove_image(self):
        """Remove the current image"""
        self.image_label.setText("No image selected")
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-style: italic;
            }
        """)
        self.selected_image_path = None
        self.remove_image_btn.setEnabled(False)
        
    def save_item(self):
        """Save the fast food item"""
        try:
            # Validate inputs
            name = self.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Validation Error", "Name is required!")
                return
                
            code = self.code_input.text().strip()
            if not code:
                QMessageBox.warning(self, "Validation Error", "Code is required!")
                return
                
            category_id = self.category_combo.currentData()
            if not category_id:
                QMessageBox.warning(self, "Validation Error", "Category is required!")
                return

            kitchen_type = (self.kitchen_type_combo.currentData() or "cafe")
            kitchen_type = (str(kitchen_type).strip().lower() or "cafe")
            if kitchen_type not in ("cafe", "barbeque"):
                kitchen_type = "cafe"
                
            # Handle image upload
            image_path = None
            if hasattr(self, 'selected_image_path') and self.selected_image_path:
                # Copy image to application's image directory
                import os
                import shutil
                
                # Create images directory if it doesn't exist
                images_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'images', 'fast_food')
                os.makedirs(images_dir, exist_ok=True)
                
                # Generate unique filename
                file_ext = os.path.splitext(self.selected_image_path)[1]
                filename = f"{code}_{int(datetime.now().timestamp())}{file_ext}"
                image_path = os.path.join(images_dir, filename)
                
                # Copy the image
                shutil.copy2(self.selected_image_path, image_path)
                
            # Create or update item
            if self.is_edit:
                self.fast_food_item.name = name
                self.fast_food_item.code = code
                self.fast_food_item.description = self.description_input.toPlainText().strip()
                self.fast_food_item.base_price = self.base_price.value()
                self.fast_food_item.spice_level = self.spice_level_combo.currentText()
                self.fast_food_item.preparation_time = self.preparation_time.value()
                self.fast_food_item.is_vegetarian = self.is_vegetarian.isChecked()
                self.fast_food_item.is_gluten_free = self.is_gluten_free.isChecked()
                self.fast_food_item.is_available = self.is_available.isChecked()
                self.fast_food_item.is_featured = self.is_featured.isChecked()
                self.fast_food_item.not_discounted = self.not_discounted.isChecked()
                self.fast_food_item.category_id = category_id
                # Kitchen routing
                self.fast_food_item.kitchen_type = kitchen_type
                if image_path:
                    self.fast_food_item.image_path = image_path
                menu_item = self.fast_food_item
            else:
                new_item = FastFoodMenuItem(
                    name=name,
                    code=code,
                    description=self.description_input.toPlainText().strip(),
                    base_price=self.base_price.value(),
                    spice_level=self.spice_level_combo.currentText(),
                    preparation_time=self.preparation_time.value(),
                    is_vegetarian=self.is_vegetarian.isChecked(),
                    is_gluten_free=self.is_gluten_free.isChecked(),
                    is_available=self.is_available.isChecked(),
                    is_featured=self.is_featured.isChecked(),
                    not_discounted=self.not_discounted.isChecked(),
                    category_id=category_id,
                    kitchen_type=kitchen_type,
                    image_path=image_path
                )
                self.session.add(new_item)
                menu_item = new_item

            # Ensure menu_item has an id (needed for recipe mappings)
            self.session.flush()

            # Persist ingredients/recipe mappings
            if menu_item and menu_item.id:
                self._sync_recipe_to_db(menu_item.id)
                
            self.session.commit()
            trigger_menu_sync()
            self.accept()
            
        except IntegrityError as e:
            logger.warning(f"Duplicate/constraint error saving fast food item: {e}")
            self.session.rollback()
            QMessageBox.warning(self, "Duplicate", _friendly_duplicate_message(e, "menu item"))
        except Exception as e:
            logger.error(f"Error saving fast food item: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save item: {e}")
            self.session.rollback()


class CategoryDialog(QDialog):
    """Dialog for adding/editing fast food categories"""
    
    def __init__(self, session, parent=None, category=None):
        super().__init__(parent)
        self.session = session
        self.category = category
        self.is_edit = category is not None
        
        self.setWindowTitle("Edit Category" if self.is_edit else "Add New Category")
        self.setModal(True)
        self.setMinimumWidth(400)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("✏️ Edit Category" if self.is_edit else "➕ Add New Category")
        title.setStyleSheet("font-size:18px;font-weight:bold;color:#2C3E50;")
        layout.addWidget(title)
        
        # Form layout
        form_layout = QGridLayout()
        form_layout.setHorizontalSpacing(10)
        form_layout.setVerticalSpacing(10)
        
        # Name
        name_lbl = QLabel("Name:")
        name_lbl.setStyleSheet("font-weight:bold;color:#2C3E50;")
        form_layout.addWidget(name_lbl, 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter category name")
        self.name_input.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")
        form_layout.addWidget(self.name_input, 0, 1)
        
        # Description
        desc_lbl = QLabel("Description:")
        desc_lbl.setStyleSheet("font-weight:bold;color:#2C3E50;")
        form_layout.addWidget(desc_lbl, 1, 0)
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(80)
        self.description_input.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")
        form_layout.addWidget(self.description_input, 1, 1)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_category)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 8px;")
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("padding: 8px 14px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
    def load_data(self):
        """Load existing data for editing"""
        if self.is_edit and self.category:
            self.name_input.setText(self.category.name)
            self.description_input.setPlainText(self.category.description or "")
            
    def save_category(self):
        """Save the fast food category"""
        try:
            # Validate inputs
            name = self.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Validation Error", "Name is required!")
                return
                
            # Create or update category
            if self.is_edit:
                self.category.name = name
                self.category.description = self.description_input.toPlainText().strip()
            else:
                new_category = FastFoodCategory(
                    name=name,
                    description=self.description_input.toPlainText().strip()
                )
                self.session.add(new_category)
                
            self.session.commit()
            trigger_menu_sync()
            self.accept()
            
        except IntegrityError as e:
            logger.warning(f"Duplicate/constraint error saving fast food category: {e}")
            self.session.rollback()
            QMessageBox.warning(self, "Duplicate", _friendly_duplicate_message(e, "category"))
        except Exception as e:
            logger.error(f"Error saving category: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save category: {e}")
            self.session.rollback()


class SizeDialog(QDialog):
    """Dialog for adding/editing fast food sizes"""
    
    def __init__(self, session, parent=None, fast_food_size=None):
        super().__init__(parent)
        self.session = session
        self.fast_food_size = fast_food_size
        self.is_edit = fast_food_size is not None
        
        self.setWindowTitle("Edit Fast Food Size" if self.is_edit else "Add New Fast Food Size")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("✏️ Edit Fast Food Size" if self.is_edit else "➕ Add New Fast Food Size")
        title.setStyleSheet("font-size:18px;font-weight:bold;color:#2C3E50;")
        layout.addWidget(title)
        
        # Form layout
        form_layout = QGridLayout()
        form_layout.setHorizontalSpacing(10)
        form_layout.setVerticalSpacing(10)
        
        # Fast Food Item
        item_lbl = QLabel("Fast Food Item:")
        item_lbl.setStyleSheet("font-weight:bold;color:#2C3E50;")
        form_layout.addWidget(item_lbl, 0, 0)
        self.fast_food_item_combo = QComboBox()
        self.fast_food_item_combo.setEditable(True)  # QLineEdit + suggestions
        self.fast_food_item_combo.setInsertPolicy(QComboBox.NoInsert)
        try:
            self.fast_food_item_combo.lineEdit().setPlaceholderText("Type to search menu items...")
        except Exception:
            pass
        self.load_fast_food_items()
        self.fast_food_item_combo.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")

        # Better suggestions behavior (contains-match + case-insensitive)
        try:
            items = [self.fast_food_item_combo.itemText(i) for i in range(self.fast_food_item_combo.count())]
            c = QCompleter(items, self.fast_food_item_combo)
            c.setCaseSensitivity(Qt.CaseInsensitive)
            c.setFilterMode(Qt.MatchContains)
            c.setCompletionMode(QCompleter.PopupCompletion)
            self.fast_food_item_combo.setCompleter(c)
        except Exception:
            pass
        form_layout.addWidget(self.fast_food_item_combo, 0, 1)

        # When adding a NEW size, keep item selection empty (only prefill in edit mode)
        if not self.is_edit:
            try:
                self.fast_food_item_combo.setCurrentIndex(-1)
                if self.fast_food_item_combo.isEditable() and self.fast_food_item_combo.lineEdit():
                    self.fast_food_item_combo.lineEdit().clear()
            except Exception:
                pass
        
        # Size Name
        size_lbl = QLabel("Size Name:")
        size_lbl.setStyleSheet("font-weight:bold;color:#2C3E50;")
        form_layout.addWidget(size_lbl, 1, 0)
        self.size_name_input = QLineEdit()
        self.size_name_input.setPlaceholderText("Enter size name (e.g., Small, Medium, Large)")
        self.size_name_input.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")
        # Suggestions for common size names + existing size names
        try:
            common = ["Small", "Medium", "Large", "XL", "Regular", "Family", "Half", "Full", "Jumbo"]
            existing = [r[0] for r in self.session.query(FastFoodSize.size_name).distinct().all() if r and r[0]]
            size_suggestions = sorted({*(common or []), *(existing or [])})
            sc = QCompleter(size_suggestions, self.size_name_input)
            sc.setCaseSensitivity(Qt.CaseInsensitive)
            sc.setFilterMode(Qt.MatchContains)
            sc.setCompletionMode(QCompleter.PopupCompletion)
            self.size_name_input.setCompleter(sc)
        except Exception:
            pass
        form_layout.addWidget(self.size_name_input, 1, 1)
        
        # Size Description
        size_desc_lbl = QLabel("Size Description:")
        size_desc_lbl.setStyleSheet("font-weight:bold;color:#2C3E50;")
        form_layout.addWidget(size_desc_lbl, 2, 0)
        self.size_description_input = QTextEdit()
        self.size_description_input.setMaximumHeight(80)
        self.size_description_input.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")
        form_layout.addWidget(self.size_description_input, 2, 1)
        
        # Pricing
        pricing_group = QGroupBox("Pricing (Rs.)")
        pricing_group.setStyleSheet("QGroupBox{font-weight:bold;color:#2C3E50;}")
        pricing_layout = QGridLayout()
        
        pricing_layout.addWidget(QLabel("Base Price:"), 0, 0)
        self.base_price_input = QDoubleSpinBox()
        self.base_price_input.setMaximum(9999.99)
        self.base_price_input.setDecimals(2)
        self.base_price_input.setStyleSheet("padding:8px;border:2px solid #BDC3C7;border-radius:6px;")
        pricing_layout.addWidget(self.base_price_input, 0, 1)
        
        pricing_group.setLayout(pricing_layout)
        form_layout.addWidget(pricing_group, 3, 0, 1, 2)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_size)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 8px;")
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("padding: 8px 14px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
    def load_fast_food_items(self):
        """Load fast food items into combo box"""
        try:
            fast_food_items = self.session.query(FastFoodMenuItem).filter_by(is_available=True).all()
            # keep list stable for better completer UX
            fast_food_items = sorted(fast_food_items, key=lambda x: (x.name or "").lower())
            for item in fast_food_items:
                self.fast_food_item_combo.addItem(item.name, item.id)
        except Exception as e:
            logger.error(f"Error loading fast food items for size: {e}")
            
    def load_data(self):
        """Load existing data for editing"""
        if self.is_edit and self.fast_food_size:
            self.fast_food_item_combo.setCurrentIndex(self.fast_food_item_combo.findData(self.fast_food_size.fast_food_menu_item_id))
            self.size_name_input.setText(self.fast_food_size.size_name)
            self.size_description_input.setPlainText(self.fast_food_size.size_description or "")
            self.base_price_input.setValue(self.fast_food_size.base_price)
            
    def save_size(self):
        """Save the fast food size"""
        try:
            # Validate inputs
            fast_food_item_id = self.fast_food_item_combo.currentData()
            if not fast_food_item_id:
                # User may have typed; try to resolve by text
                typed = (self.fast_food_item_combo.currentText() or "").strip()
                if typed:
                    idx = self.fast_food_item_combo.findText(typed, Qt.MatchFixedString)
                    if idx >= 0:
                        self.fast_food_item_combo.setCurrentIndex(idx)
                        fast_food_item_id = self.fast_food_item_combo.currentData()
            if not fast_food_item_id:
                QMessageBox.warning(self, "Validation Error", "Fast Food Item is required!")
                return
                
            size_name = self.size_name_input.text().strip()
            if not size_name:
                QMessageBox.warning(self, "Validation Error", "Size Name is required!")
                return
                
            # Create or update size
            if self.is_edit:
                self.fast_food_size.fast_food_menu_item_id = fast_food_item_id
                self.fast_food_size.size_name = size_name
                self.fast_food_size.size_description = self.size_description_input.toPlainText().strip()
                self.fast_food_size.base_price = self.base_price_input.value()
            else:
                new_size = FastFoodSize(
                    fast_food_menu_item_id=fast_food_item_id,
                    size_name=size_name,
                    size_description=self.size_description_input.toPlainText().strip(),
                    base_price=self.base_price_input.value()
                )
                self.session.add(new_size)
                
            self.session.commit()
            trigger_menu_sync()
            self.accept()
            
        except IntegrityError as e:
            logger.warning(f"Duplicate/constraint error saving fast food size: {e}")
            self.session.rollback()
            QMessageBox.warning(self, "Duplicate", _friendly_duplicate_message(e, "size"))
        except Exception as e:
            logger.error(f"Error saving fast food size: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save size: {e}")
            self.session.rollback()


