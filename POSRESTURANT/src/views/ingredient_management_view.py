# Ingredient Management View
# This handles PURCHASE ITEMS (ingredients) - separate from sales items (menu items)

from datetime import datetime
import logging
import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog,
    QTabWidget, QTextEdit, QCheckBox, QDateEdit
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent, QDate, QTimer
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy import or_

# Import models
from models import (
    Ingredient, IngredientCategory, Supplier, FastFoodIngredient, 
    SessionLocal, Base, engine
)

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='ingredient_management_view.log',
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
        hint = ""
        if "code" in low:
            hint = " (code already exists)"
        elif "name" in low:
            hint = " (name already exists)"
        return f"This {entity_label} already exists{hint}. Please use a different value."
    return f"Could not save {entity_label}. Please check your input and try again."

class IngredientManagementView(QWidget):
    """Ingredient Management View - Handles PURCHASE ITEMS (ingredients)"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Header (modern)
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #E67E22, stop:1 #D35400);
                border-radius: 10px;
                padding: 14px;
            }
        """)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 10, 15, 10)
        header = QLabel("🥩 Ingredient Management")
        header.setStyleSheet("""
            QLabel {
                font-size: 26px;
                font-weight: bold;
                color: white;
                background: transparent;
            }
        """)
        header_layout.addWidget(header)
        header_layout.addStretch()
        header_frame.setLayout(header_layout)
        layout.addWidget(header_frame)
        
        # Tab widget for different sections
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                background: white;
                top: -1px;
            }
            QTabBar::tab {
                background: #ECF0F1;
                border: 1px solid #D5DBDB;
                padding: 8px 14px;
                margin-right: 2px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: bold;
                color: #2C3E50;
            }
            QTabBar::tab:selected {
                background: white;
                border-bottom-color: white;
            }
        """)
        
        # Tab 1: Ingredients
        self.ingredients_tab = self.create_ingredients_tab()
        self.tab_widget.addTab(self.ingredients_tab, "Ingredients")
        
        # Tab 2: Categories
        self.categories_tab = self.create_categories_tab()
        self.tab_widget.addTab(self.categories_tab, "Categories")
        
        # Tab 3: Stock Management
        self.stock_tab = self.create_stock_tab()
        self.tab_widget.addTab(self.stock_tab, "Stock Management")
        
        # Wrap tabs in scroll area (horizontal + vertical) for low-res screens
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
        
    def create_ingredients_tab(self):
        """Create the ingredients management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Toolbar (modern)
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
        
        add_btn = QPushButton("➕ Add New Ingredient")
        add_btn.clicked.connect(self.add_new_ingredient)
        add_btn.setStyleSheet("""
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
        toolbar.addWidget(add_btn)
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_ingredients)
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
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search ingredients (name / code / category)...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumWidth(360)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #BDC3C7;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #E67E22;
                background-color: #FFF6EF;
            }
        """)
        self._ingredients_search_timer = QTimer(self)
        self._ingredients_search_timer.setSingleShot(True)
        self._ingredients_search_timer.timeout.connect(self.filter_ingredients)
        self.search_input.textChanged.connect(lambda _t: self._ingredients_search_timer.start(200))
        toolbar.addWidget(self.search_input)
        
        toolbar_frame.setLayout(toolbar)
        layout.addWidget(toolbar_frame)
        
        # Ingredients table
        self.ingredients_table = QTableWidget()
        self.ingredients_table.setColumnCount(10)
        self.ingredients_table.setHorizontalHeaderLabels([
            "ID", "Name", "Code", "Category", "Stock", "Unit", "Min Stock", "Purchase Price", "Description", "Actions"
        ])
        self.ingredients_table.setStyleSheet("""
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
                background-color: #E67E22;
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
        self.ingredients_table.setAlternatingRowColors(True)
        self.ingredients_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        # Set table properties
        header = self.ingredients_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Code
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Category
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Stock
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Unit
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Min Stock
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Purchase Price
        header.setSectionResizeMode(8, QHeaderView.Stretch)  # Description
        header.setSectionResizeMode(9, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.ingredients_table)
        
        # Load initial data
        self.load_ingredients()
        
        widget.setLayout(layout)
        return widget
        
    def create_categories_tab(self):
        """Create the ingredient categories management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Toolbar (modern)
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
        refresh_btn.clicked.connect(lambda: self.load_categories(getattr(self, "cat_search_input", None).text().strip() if hasattr(self, "cat_search_input") else ""))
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

        self.cat_search_input = QLineEdit()
        self.cat_search_input.setPlaceholderText("Search categories...")
        self.cat_search_input.setClearButtonEnabled(True)
        self.cat_search_input.setMinimumWidth(340)
        self.cat_search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #BDC3C7;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #E67E22;
                background-color: #FFF6EF;
            }
        """)
        self._cat_search_timer = QTimer(self)
        self._cat_search_timer.setSingleShot(True)
        self._cat_search_timer.timeout.connect(lambda: self.load_categories(self.cat_search_input.text().strip()))
        self.cat_search_input.textChanged.connect(lambda _t: self._cat_search_timer.start(200))
        toolbar.addWidget(self.cat_search_input)
        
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
                background-color: #E67E22;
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
        cat_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        cat_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        cat_header.setSectionResizeMode(2, QHeaderView.Stretch)
        cat_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        
        layout.addWidget(self.categories_table)
        
        # Load categories
        self.load_categories()
        
        widget.setLayout(layout)
        return widget
        
    def create_stock_tab(self):
        """Create the stock management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Toolbar
        toolbar = QHBoxLayout()
        
        update_stock_btn = QPushButton("📊 Update Stock")
        update_stock_btn.clicked.connect(self.update_stock)
        update_stock_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 10px; border-radius: 5px;")
        toolbar.addWidget(update_stock_btn)
        
        low_stock_btn = QPushButton("⚠️ Low Stock Alert")
        low_stock_btn.clicked.connect(self.show_low_stock)
        low_stock_btn.setStyleSheet("background-color: #F39C12; color: white; font-weight: bold; padding: 10px; border-radius: 5px;")
        toolbar.addWidget(low_stock_btn)
        
        expiry_btn = QPushButton("⏰ Expiry Alert")
        expiry_btn.clicked.connect(self.show_expiry_alerts)
        expiry_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px; border-radius: 5px;")
        toolbar.addWidget(expiry_btn)
        
        cost_analysis_btn = QPushButton("💰 Cost Analysis")
        cost_analysis_btn.clicked.connect(self.show_cost_analysis)
        cost_analysis_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px; border-radius: 5px;")
        toolbar.addWidget(cost_analysis_btn)
        
        toolbar.addStretch()
        
        layout.addLayout(toolbar)
        
        # Stock summary cards
        summary_layout = QHBoxLayout()
        
        # Total Ingredients Card
        total_card = QFrame()
        total_card.setStyleSheet("background-color: #3498DB; border-radius: 8px; padding: 15px;")
        total_layout = QVBoxLayout()
        total_label = QLabel("Total Ingredients")
        total_label.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        self.total_count_label = QLabel("0")
        self.total_count_label.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        total_layout.addWidget(total_label)
        total_layout.addWidget(self.total_count_label)
        total_card.setLayout(total_layout)
        summary_layout.addWidget(total_card)
        
        # Low Stock Card
        low_stock_card = QFrame()
        low_stock_card.setStyleSheet("background-color: #F39C12; border-radius: 8px; padding: 15px;")
        low_layout = QVBoxLayout()
        low_label = QLabel("Low Stock Items")
        low_label.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        self.low_stock_count_label = QLabel("0")
        self.low_stock_count_label.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        low_layout.addWidget(low_label)
        low_layout.addWidget(self.low_stock_count_label)
        low_stock_card.setLayout(low_layout)
        summary_layout.addWidget(low_stock_card)
        
        # Total Value Card
        value_card = QFrame()
        value_card.setStyleSheet("background-color: #27AE60; border-radius: 8px; padding: 15px;")
        value_layout = QVBoxLayout()
        value_label = QLabel("Total Stock Value")
        value_label.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        self.total_value_label = QLabel("Rs. 0.00")
        self.total_value_label.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        value_layout.addWidget(value_label)
        value_layout.addWidget(self.total_value_label)
        value_card.setLayout(value_layout)
        summary_layout.addWidget(value_card)
        
        # Critical Items Card
        critical_card = QFrame()
        critical_card.setStyleSheet("background-color: #E74C3C; border-radius: 8px; padding: 15px;")
        critical_layout = QVBoxLayout()
        critical_label = QLabel("Critical Items")
        critical_label.setStyleSheet("color: white; font-size: 14px; font-weight: bold;")
        self.critical_count_label = QLabel("0")
        self.critical_count_label.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        critical_layout.addWidget(critical_label)
        critical_layout.addWidget(self.critical_count_label)
        critical_card.setLayout(critical_layout)
        summary_layout.addWidget(critical_card)
        
        layout.addLayout(summary_layout)
        
        # Stock table
        self.stock_table = QTableWidget()
        self.stock_table.setColumnCount(8)
        self.stock_table.setHorizontalHeaderLabels([
            "ID", "Name", "Category", "Current Stock", "Min Stock", "Unit", "Value", "Status"
        ])
        self.stock_table.setStyleSheet("""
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
        self.stock_table.setAlternatingRowColors(True)
        self.stock_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        # Set table properties
        header = self.stock_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Category
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Current Stock
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Min Stock
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Unit
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Value
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Status
        
        layout.addWidget(self.stock_table)
        
        # Load stock data
        self.load_stock_data()
        
        widget.setLayout(layout)
        return widget
        
    def load_ingredients(self):
        """Load ingredients from database"""
        try:
            ingredients = self.session.query(Ingredient).order_by(Ingredient.id.asc()).all()
            self.ingredients_table.setRowCount(len(ingredients))
            
            for row, ingredient in enumerate(ingredients):
                # ID
                self.ingredients_table.setItem(row, 0, QTableWidgetItem(str(ingredient.id)))
                
                # Name
                self.ingredients_table.setItem(row, 1, QTableWidgetItem(ingredient.name))
                
                # Code
                self.ingredients_table.setItem(row, 2, QTableWidgetItem(ingredient.code or ""))
                
                # Category
                category_name = ingredient.category.name if ingredient.category else "No Category"
                self.ingredients_table.setItem(row, 3, QTableWidgetItem(category_name))
                
                # Stock
                stock_item = QTableWidgetItem(f"{ingredient.current_stock:.2f}")
                if ingredient.current_stock <= ingredient.min_stock_level:
                    stock_item.setBackground(QColor(255, 200, 200))  # Light red for low stock
                self.ingredients_table.setItem(row, 4, stock_item)
                
                # Unit
                self.ingredients_table.setItem(row, 5, QTableWidgetItem(ingredient.unit or ""))
                
                # Min Stock
                self.ingredients_table.setItem(row, 6, QTableWidgetItem(f"{ingredient.min_stock_level:.2f}"))
                
                # Purchase Price
                self.ingredients_table.setItem(row, 7, QTableWidgetItem(f"Rs. {ingredient.purchase_price_per_unit:.2f}"))
                
                # Description (supplier removed)
                desc = (getattr(ingredient, "description", None) or "").strip()
                # Keep table readable; show first ~60 chars
                if len(desc) > 60:
                    desc = desc[:57] + "..."
                self.ingredients_table.setItem(row, 8, QTableWidgetItem(desc))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Ingredient")
                edit_btn.clicked.connect(lambda checked, ing=ingredient: self.edit_ingredient(ing))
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
                delete_btn.setToolTip("Delete Ingredient")
                delete_btn.clicked.connect(lambda checked, ing=ingredient: self.delete_ingredient(ing))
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
                
                self.ingredients_table.setCellWidget(row, 9, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading ingredients: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load ingredients: {e}")
            
    def load_categories(self, search_text: str = ""):
        """Load ingredient categories from database (with optional search)."""
        try:
            q = self.session.query(IngredientCategory)
            if search_text:
                like = f"%{search_text}%"
                q = q.filter(or_(
                    IngredientCategory.name.ilike(like),
                    IngredientCategory.description.ilike(like),
                ))
            categories = q.order_by(IngredientCategory.id.asc()).all()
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
            
    def load_stock_data(self):
        """Load stock data for management"""
        try:
            ingredients = self.session.query(Ingredient).all()
            self.stock_table.setRowCount(len(ingredients))
            
            for row, ingredient in enumerate(ingredients):
                self.stock_table.setItem(row, 0, QTableWidgetItem(str(ingredient.id)))
                self.stock_table.setItem(row, 1, QTableWidgetItem(ingredient.name))
                
                category_name = ingredient.category.name if ingredient.category else "No Category"
                self.stock_table.setItem(row, 2, QTableWidgetItem(category_name))
                
                # Current Stock
                stock_item = QTableWidgetItem(f"{ingredient.current_stock:.2f}")
                if ingredient.current_stock <= ingredient.min_stock_level:
                    stock_item.setBackground(QColor(255, 200, 200))  # Light red for low stock
                elif ingredient.current_stock == 0:
                    stock_item.setBackground(QColor(255, 150, 150))  # Darker red for out of stock
                self.stock_table.setItem(row, 3, stock_item)
                
                # Min Stock
                self.stock_table.setItem(row, 4, QTableWidgetItem(f"{ingredient.min_stock_level:.2f}"))
                
                # Unit
                self.stock_table.setItem(row, 5, QTableWidgetItem(ingredient.unit))
                
                # Value
                value = ingredient.current_stock * ingredient.purchase_price_per_unit
                value_item = QTableWidgetItem(f"Rs. {value:.2f}")
                self.stock_table.setItem(row, 6, value_item)
                
                # Status
                if ingredient.current_stock == 0:
                    status = "Out of Stock"
                    status_color = QColor(255, 100, 100)
                elif ingredient.current_stock <= ingredient.min_stock_level:
                    status = "Low Stock"
                    status_color = QColor(255, 200, 100)
                else:
                    status = "In Stock"
                    status_color = QColor(100, 255, 100)
                    
                status_item = QTableWidgetItem(status)
                status_item.setBackground(status_color)
                self.stock_table.setItem(row, 7, status_item)
                
            # Update summary cards
            self.update_summary_cards()
                
        except Exception as e:
            logger.error(f"Error loading stock data: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load stock data: {e}")
            
    def add_new_ingredient(self):
        """Add a new ingredient"""
        dialog = IngredientDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_ingredients()
            self.load_stock_data()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Ingredient added successfully!")
        
    def add_new_category(self):
        """Add a new ingredient category"""
        dialog = CategoryDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_categories()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Category added successfully!")
        
    def edit_ingredient(self, ingredient):
        """Edit an ingredient"""
        dialog = IngredientDialog(self.session, self, ingredient)
        if dialog.exec_() == QDialog.Accepted:
            self.load_ingredients()
            self.load_stock_data()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Ingredient updated successfully!")
        
    def delete_ingredient(self, ingredient):
        """Delete an ingredient"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{ingredient.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(ingredient)
                self.session.commit()
                self.load_ingredients()
                self.load_stock_data()
                self.data_changed.emit()
                QMessageBox.information(self, "Success", "Ingredient deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting ingredient: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete ingredient: {e}")
                
    def edit_category(self, category):
        """Edit an ingredient category"""
        dialog = CategoryDialog(self.session, self, category)
        if dialog.exec_() == QDialog.Accepted:
            self.load_categories()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Category updated successfully!")
        
    def delete_category(self, category):
        """Delete an ingredient category"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{category.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(category)
                self.session.commit()
                self.load_categories()
                self.data_changed.emit()
                QMessageBox.information(self, "Success", "Category deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting category: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete category: {e}")
                
    def update_stock(self):
        """Update stock levels"""
        dialog = StockUpdateDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_ingredients()
            self.load_stock_data()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", "Stock updated successfully!")
        
    def show_low_stock(self):
        """Show low stock alerts"""
        try:
            low_stock_ingredients = self.session.query(Ingredient).filter(
                Ingredient.current_stock <= Ingredient.min_stock_level
            ).all()
            
            if low_stock_ingredients:
                message = "Low Stock Alert:\n\n"
                for ingredient in low_stock_ingredients:
                    message += f"• {ingredient.name}: {ingredient.current_stock:.2f} {ingredient.unit} (Min: {ingredient.min_stock_level:.2f})\n"
                
                QMessageBox.warning(self, "Low Stock Alert", message)
            else:
                QMessageBox.information(self, "Stock Status", "All ingredients are above minimum stock levels!")
                
        except Exception as e:
            logger.error(f"Error checking low stock: {e}")
            QMessageBox.critical(self, "Error", f"Failed to check stock levels: {e}")
            
    def show_expiry_alerts(self):
        """Show expiry alerts for ingredients"""
        try:
            # For now, show a placeholder message
            # In a real system, you would check actual expiry dates
            QMessageBox.information(self, "Expiry Alerts", "Expiry tracking will be implemented in the next version!")
        except Exception as e:
            logger.error(f"Error checking expiry alerts: {e}")
            QMessageBox.critical(self, "Error", f"Failed to check expiry alerts: {e}")
            
    def show_cost_analysis(self):
        """Show cost analysis for ingredients"""
        try:
            # Calculate total stock value
            ingredients = self.session.query(Ingredient).all()
            total_value = sum(ing.current_stock * ing.purchase_price_per_unit for ing in ingredients)
            
            # Group by category
            category_totals = {}
            for ing in ingredients:
                category_name = ing.category.name if ing.category else "No Category"
                if category_name not in category_totals:
                    category_totals[category_name] = 0
                category_totals[category_name] += ing.current_stock * ing.purchase_price_per_unit
            
            # Create detailed message
            message = f"💰 Cost Analysis Report\n\n"
            message += f"Total Stock Value: Rs. {total_value:.2f}\n"
            message += f"Total Ingredients: {len(ingredients)}\n\n"
            message += "By Category:\n"
            
            for category, value in sorted(category_totals.items(), key=lambda x: x[1], reverse=True):
                percentage = (value / total_value * 100) if total_value > 0 else 0
                message += f"• {category}: Rs. {value:.2f} ({percentage:.1f}%)\n"
                
            QMessageBox.information(self, "Cost Analysis", message)
            
        except Exception as e:
            logger.error(f"Error generating cost analysis: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate cost analysis: {e}")
            
    def update_summary_cards(self):
        """Update the summary cards with current data"""
        try:
            ingredients = self.session.query(Ingredient).all()
            
            # Total count
            self.total_count_label.setText(str(len(ingredients)))
            
            # Low stock count
            low_stock_count = len([ing for ing in ingredients if ing.current_stock <= ing.min_stock_level])
            self.low_stock_count_label.setText(str(low_stock_count))
            
            # Total value
            total_value = sum(ing.current_stock * ing.purchase_price_per_unit for ing in ingredients)
            self.total_value_label.setText(f"Rs. {total_value:.2f}")
            
            # Critical items (items with 0 stock)
            critical_count = len([ing for ing in ingredients if ing.current_stock == 0])
            self.critical_count_label.setText(str(critical_count))
            
        except Exception as e:
            logger.error(f"Error updating summary cards: {e}")
            
    def update_ingredient_stock(self, ingredient):
        """Update stock for a specific ingredient"""
        dialog = StockUpdateDialog(self.session, self, ingredient)
        if dialog.exec_() == QDialog.Accepted:
            self.load_ingredients()
            self.load_stock_data()
            self.data_changed.emit()
            QMessageBox.information(self, "Success", f"Stock updated for {ingredient.name}!")
        
    def refresh_ingredients(self):
        """Refresh the ingredients table"""
        self.load_ingredients()
        
    def filter_ingredients(self):
        """Filter ingredients based on search text"""
        search_text = (self.search_input.text() or "").strip().lower()
        
        for row in range(self.ingredients_table.rowCount()):
            name_item = self.ingredients_table.item(row, 1)
            code_item = self.ingredients_table.item(row, 2)
            cat_item = self.ingredients_table.item(row, 3)
            desc_item = self.ingredients_table.item(row, 8)
            hay = " ".join([
                (name_item.text() if name_item else ""),
                (code_item.text() if code_item else ""),
                (cat_item.text() if cat_item else ""),
                (desc_item.text() if desc_item else ""),
            ]).lower()
            self.ingredients_table.setRowHidden(row, bool(search_text) and (search_text not in hay))


class IngredientDialog(QDialog):
    """Professional dialog for adding/editing ingredients"""
    
    def __init__(self, session, parent=None, ingredient=None):
        super().__init__(parent)
        self.session = session
        self.ingredient = ingredient
        self.is_edit = ingredient is not None
        
        self.setWindowTitle("Edit Ingredient" if self.is_edit else "Add New Ingredient")
        self.setModal(True)
        # Fit dialog to screen (important for low-resolution displays)
        try:
            from PyQt5.QtWidgets import QApplication
            screen = QApplication.primaryScreen()
            geo = screen.availableGeometry() if screen else None
            max_w = int((geo.width() if geo else 900) * 0.95)
            max_h = int((geo.height() if geo else 800) * 0.90)
            self.setMinimumSize(640, 520)
            self.resize(min(900, max_w), min(800, max_h))
        except Exception:
            self.setMinimumSize(640, 520)
            self.resize(900, 700)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Make dialog scrollable so it fits on smaller screens
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        form_container = QWidget()
        
        # Form layout
        form_layout = QGridLayout(form_container)
        form_layout.setSpacing(15)
        
        # Basic Information Section
        basic_group = QGroupBox("📋 Basic Information")
        basic_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 16px;
                color: #2C3E50;
                border: 2px solid #3498DB;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 15px;
                background-color: #F8F9FA;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px 0 10px;
                background-color: #F8F9FA;
            }
        """)
        basic_layout = QGridLayout()
        basic_layout.setSpacing(15)
        
        # Name
        name_label = QLabel("Name:")
        name_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        basic_layout.addWidget(name_label, 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter ingredient name (e.g., Fresh Tomatoes, Ground Beef)")
        self.name_input.setMinimumHeight(45)
        self.name_input.setMinimumWidth(260)
        self.name_input.setStyleSheet("""
            QLineEdit {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 260px;
            }
            QLineEdit:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        basic_layout.addWidget(self.name_input, 0, 1)
        
        # Code
        code_label = QLabel("Code:")
        code_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        basic_layout.addWidget(code_label, 1, 0)
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("Enter unique code (e.g., TOM001, BEEF001)")
        self.code_input.setMinimumHeight(45)
        self.code_input.setMinimumWidth(260)
        self.code_input.setStyleSheet("""
            QLineEdit {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 260px;
            }
            QLineEdit:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        basic_layout.addWidget(self.code_input, 1, 1)
        
        # Category
        category_label = QLabel("Category:")
        category_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        basic_layout.addWidget(category_label, 2, 0)
        self.category_combo = QComboBox()
        self.category_combo.setMinimumHeight(45)
        self.category_combo.setMinimumWidth(260)
        self.category_combo.setStyleSheet("""
            QComboBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 260px;
            }
            QComboBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #7F8C8D;
                margin-right: 10px;
            }
        """)
        self.load_categories()
        basic_layout.addWidget(self.category_combo, 2, 1)
        
        # Description
        desc_label = QLabel("Description:")
        desc_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        basic_layout.addWidget(desc_label, 3, 0)
        self.description_input = QTextEdit()
        self.description_input.setMinimumHeight(100)
        self.description_input.setMinimumWidth(260)
        self.description_input.setPlaceholderText("Enter detailed description, quality notes, etc.")
        self.description_input.setStyleSheet("""
            QTextEdit {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                font-family: 'Segoe UI', Arial, sans-serif;
                min-width: 260px;
            }
            QTextEdit:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        basic_layout.addWidget(self.description_input, 3, 1)
        
        basic_group.setLayout(basic_layout)
        form_layout.addWidget(basic_group, 0, 0, 1, 2)
        
        # Stock & Pricing Section
        stock_group = QGroupBox("📊 Stock & Pricing")
        stock_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 16px;
                color: #2C3E50;
                border: 2px solid #27AE60;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 15px;
                background-color: #F8F9FA;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px 0 10px;
                background-color: #F8F9FA;
            }
        """)
        stock_layout = QGridLayout()
        stock_layout.setSpacing(15)
        
        # Current Stock
        stock_label = QLabel("Current Stock:")
        stock_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        stock_layout.addWidget(stock_label, 0, 0)
        self.stock_input = QDoubleSpinBox()
        self.stock_input.setMaximum(99999.99)
        self.stock_input.setDecimals(2)
        self.stock_input.setMinimumHeight(45)
        self.stock_input.setMinimumWidth(200)
        self.stock_input.setStyleSheet("""
            QDoubleSpinBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QDoubleSpinBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 25px;
                border: none;
                background-color: #ECF0F1;
                border-radius: 4px;
                margin: 2px;
            }
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #D5DBDB;
            }
        """)
        stock_layout.addWidget(self.stock_input, 0, 1)
        
        # Unit
        unit_label = QLabel("Unit:")
        unit_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        stock_layout.addWidget(unit_label, 1, 0)
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["kg", "g", "l", "ml", "pcs", "boxes", "bags", "cans", "bottles"])
        self.unit_combo.setMinimumHeight(45)
        self.unit_combo.setMinimumWidth(200)
        self.unit_combo.setStyleSheet("""
            QComboBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QComboBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #7F8C8D;
                margin-right: 10px;
            }
        """)
        stock_layout.addWidget(self.unit_combo, 1, 1)
        
        # Min Stock Level
        min_stock_label = QLabel("Min Stock Level:")
        min_stock_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        stock_layout.addWidget(min_stock_label, 2, 0)
        self.min_stock_input = QDoubleSpinBox()
        self.min_stock_input.setMaximum(99999.99)
        self.min_stock_input.setDecimals(2)
        self.min_stock_input.setValue(10.0)
        self.min_stock_input.setMinimumHeight(45)
        self.min_stock_input.setMinimumWidth(200)
        self.min_stock_input.setStyleSheet("""
            QDoubleSpinBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QDoubleSpinBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 25px;
                border: none;
                background-color: #ECF0F1;
                border-radius: 4px;
                margin: 2px;
            }
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #D5DBDB;
            }
        """)
        stock_layout.addWidget(self.min_stock_input, 2, 1)
        
        # Purchase Price
        price_label = QLabel("Purchase Price (Rs.):")
        price_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        stock_layout.addWidget(price_label, 3, 0)
        self.price_input = QDoubleSpinBox()
        self.price_input.setMaximum(99999.99)
        self.price_input.setDecimals(2)
        self.price_input.setMinimumHeight(45)
        self.price_input.setMinimumWidth(200)
        self.price_input.setStyleSheet("""
            QDoubleSpinBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QDoubleSpinBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 25px;
                border: none;
                background-color: #ECF0F1;
                border-radius: 4px;
                margin: 2px;
            }
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #D5DBDB;
            }
        """)
        stock_layout.addWidget(self.price_input, 3, 1)
        
        stock_group.setLayout(stock_layout)
        form_layout.addWidget(stock_group, 1, 0, 1, 2)
        # NOTE: Supplier fields removed from ingredient add/edit as requested.
        
        # Restaurant-Specific Options
        options_group = QGroupBox("🍽️ Restaurant Options")
        options_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 16px;
                color: #2C3E50;
                border: 2px solid #E74C3C;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 15px;
                background-color: #F8F9FA;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px 0 10px;
                background-color: #F8F9FA;
            }
        """)
        options_layout = QGridLayout()
        options_layout.setSpacing(15)
        
        # Is Perishable
        self.is_perishable = QCheckBox("Perishable Item")
        self.is_perishable.setStyleSheet("""
            QCheckBox {
                font-weight: bold; 
                color: #E74C3C; 
                font-size: 14px;
                spacing: 10px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #E74C3C;
                border-radius: 4px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                background-color: #E74C3C;
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);
            }
        """)
        options_layout.addWidget(self.is_perishable, 0, 0)
        
        # Is Seasonal
        self.is_seasonal = QCheckBox("Seasonal Item")
        self.is_seasonal.setStyleSheet("""
            QCheckBox {
                font-weight: bold; 
                color: #F39C12; 
                font-size: 14px;
                spacing: 10px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #F39C12;
                border-radius: 4px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                background-color: #F39C12;
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);
            }
        """)
        options_layout.addWidget(self.is_seasonal, 0, 1)
        
        # Is Critical
        self.is_critical = QCheckBox("Critical for Menu")
        self.is_critical.setStyleSheet("""
            QCheckBox {
                font-weight: bold; 
                color: #E74C3C; 
                font-size: 14px;
                spacing: 10px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #E74C3C;
                border-radius: 4px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                background-color: #E74C3C;
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);
            }
        """)
        options_layout.addWidget(self.is_critical, 1, 0)
        
        # Auto Reorder
        self.auto_reorder = QCheckBox("Auto Reorder")
        self.auto_reorder.setStyleSheet("""
            QCheckBox {
                font-weight: bold; 
                color: #27AE60; 
                font-size: 14px;
                spacing: 10px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #27AE60;
                border-radius: 4px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                background-color: #27AE60;
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);
            }
        """)
        options_layout.addWidget(self.auto_reorder, 1, 1)
        
        options_group.setLayout(options_layout)
        form_layout.addWidget(options_group, 3, 0, 1, 2)
        
        scroll_area.setWidget(form_container)
        layout.addWidget(scroll_area, 1)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Save Ingredient")
        save_btn.clicked.connect(self.save_ingredient)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
    def load_categories(self):
        """Load ingredient categories into combo box"""
        try:
            categories = self.session.query(IngredientCategory).all()
            for category in categories:
                self.category_combo.addItem(category.name, category.id)
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
            
    def load_data(self):
        """Load existing data for editing"""
        if self.is_edit and self.ingredient:
            self.name_input.setText(self.ingredient.name)
            self.code_input.setText(self.ingredient.code or "")
            self.description_input.setPlainText(self.ingredient.description or "")
            self.stock_input.setValue(self.ingredient.current_stock)
            self.min_stock_input.setValue(self.ingredient.min_stock_level)
            self.price_input.setValue(self.ingredient.purchase_price_per_unit)
            
            # Set category
            if self.ingredient.category_id:
                index = self.category_combo.findData(self.ingredient.category_id)
                if index >= 0:
                    self.category_combo.setCurrentIndex(index)
                    
            # Set unit
            if self.ingredient.unit:
                index = self.unit_combo.findText(self.ingredient.unit)
                if index >= 0:
                    self.unit_combo.setCurrentIndex(index)
                    
    def save_ingredient(self):
        """Save the ingredient"""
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
                
            # Create or update ingredient
            if self.is_edit:
                self.ingredient.name = name
                self.ingredient.code = code
                self.ingredient.description = self.description_input.toPlainText().strip()
                self.ingredient.current_stock = self.stock_input.value()
                self.ingredient.min_stock_level = self.min_stock_input.value()
                self.ingredient.purchase_price_per_unit = self.price_input.value()
                self.ingredient.unit = self.unit_combo.currentText()
                self.ingredient.category_id = category_id
            else:
                new_ingredient = Ingredient(
                    name=name,
                    code=code,
                    description=self.description_input.toPlainText().strip(),
                    current_stock=self.stock_input.value(),
                    min_stock_level=self.min_stock_input.value(),
                    purchase_price_per_unit=self.price_input.value(),
                    unit=self.unit_combo.currentText(),
                    category_id=category_id
                )
                self.session.add(new_ingredient)
                
            self.session.commit()
            self.accept()
            
        except IntegrityError as e:
            logger.warning(f"Duplicate/constraint error saving ingredient: {e}")
            self.session.rollback()
            QMessageBox.warning(self, "Duplicate", _friendly_duplicate_message(e, "ingredient"))
        except Exception as e:
            logger.error(f"Error saving ingredient: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save ingredient: {e}")
            self.session.rollback()


class CategoryDialog(QDialog):
    """Dialog for adding/editing ingredient categories"""
    
    def __init__(self, session, parent=None, category=None):
        super().__init__(parent)
        self.session = session
        self.category = category
        self.is_edit = category is not None
        
        self.setWindowTitle("Edit Category" if self.is_edit else "Add New Category")
        self.setModal(True)
        self.setMinimumWidth(700)
        self.setMinimumHeight(500)
        self.resize(700, 500)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Form layout
        form_layout = QGridLayout()
        form_layout.setSpacing(15)
        
        # Name
        name_label = QLabel("Category Name:")
        name_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(name_label, 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter category name (e.g., Vegetables, Meat, Dairy)")
        self.name_input.setMinimumHeight(45)
        self.name_input.setMinimumWidth(400)
        self.name_input.setStyleSheet("""
            QLineEdit {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 400px;
            }
            QLineEdit:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        form_layout.addWidget(self.name_input, 0, 1)
        
        # Description
        desc_label = QLabel("Description:")
        desc_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        form_layout.addWidget(desc_label, 1, 0)
        self.description_input = QTextEdit()
        self.description_input.setMinimumHeight(100)
        self.description_input.setMinimumWidth(400)
        self.description_input.setPlaceholderText("Enter category description and notes")
        self.description_input.setStyleSheet("""
            QTextEdit {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                font-family: 'Segoe UI', Arial, sans-serif;
                min-width: 400px;
            }
            QTextEdit:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        form_layout.addWidget(self.description_input, 1, 1)
        
        # Restaurant-specific options
        options_group = QGroupBox("🍽️ Restaurant Options")
        options_layout = QGridLayout()
        
        # Storage Type
        storage_label = QLabel("Storage Type:")
        storage_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        options_layout.addWidget(storage_label, 0, 0)
        self.storage_combo = QComboBox()
        self.storage_combo.addItems(["Dry Storage", "Refrigerated", "Frozen", "Room Temperature"])
        self.storage_combo.setMinimumHeight(45)
        self.storage_combo.setMinimumWidth(200)
        self.storage_combo.setStyleSheet("""
            QComboBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QComboBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        options_layout.addWidget(self.storage_combo, 0, 1)
        
        # Priority Level
        priority_label = QLabel("Priority Level:")
        priority_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        options_layout.addWidget(priority_label, 1, 0)
        self.priority_combo = QComboBox()
        self.priority_combo.addItems(["High", "Medium", "Low"])
        self.priority_combo.setMinimumHeight(45)
        self.priority_combo.setMinimumWidth(200)
        self.priority_combo.setStyleSheet("""
            QComboBox {
                padding: 12px 15px;
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                font-size: 14px;
                background-color: #FFFFFF;
                min-width: 200px;
            }
            QComboBox:focus {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        options_layout.addWidget(self.priority_combo, 1, 1)
        
        options_group.setLayout(options_layout)
        form_layout.addWidget(options_group, 2, 0, 1, 2)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Save Category")
        save_btn.clicked.connect(self.save_category)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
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
        """Save the category"""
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
                new_category = IngredientCategory(
                    name=name,
                    description=self.description_input.toPlainText().strip()
                )
                self.session.add(new_category)
                
            self.session.commit()
            self.accept()
            
        except IntegrityError as e:
            logger.warning(f"Duplicate/constraint error saving ingredient category: {e}")
            self.session.rollback()
            QMessageBox.warning(self, "Duplicate", _friendly_duplicate_message(e, "category"))
        except Exception as e:
            logger.error(f"Error saving category: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save category: {e}")
            self.session.rollback()


class StockUpdateDialog(QDialog):
    """Dialog for updating ingredient stock levels"""
    
    def __init__(self, session, parent=None, ingredient=None):
        super().__init__(parent)
        self.session = session
        self.ingredient = ingredient
        self.is_single = ingredient is not None
        
        self.setWindowTitle("Update Stock for " + ingredient.name if self.is_single else "Bulk Stock Update")
        self.setModal(True)
        self.setMinimumWidth(600)
        self.setMinimumHeight(500)
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        if self.is_single:
            # Single ingredient stock update
            self.create_single_update_ui(layout)
        else:
            # Bulk stock update
            self.create_bulk_update_ui(layout)
            
        self.setLayout(layout)
        
    def create_single_update_ui(self, layout):
        """Create UI for single ingredient update"""
        # Ingredient info
        info_group = QGroupBox("📦 Ingredient Information")
        info_layout = QGridLayout()
        
        info_layout.addWidget(QLabel("Name:"), 0, 0)
        name_label = QLabel(self.ingredient.name)
        name_label.setStyleSheet("font-weight: bold; color: #2C3E50; font-size: 14px;")
        info_layout.addWidget(name_label, 0, 1)
        
        info_layout.addWidget(QLabel("Current Stock:"), 1, 0)
        current_stock_label = QLabel(f"{self.ingredient.current_stock:.2f} {self.ingredient.unit}")
        current_stock_label.setStyleSheet("font-weight: bold; color: #27AE60; font-size: 14px;")
        info_layout.addWidget(current_stock_label, 1, 1)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # Stock update form
        update_group = QGroupBox("📊 Stock Update")
        update_layout = QGridLayout()
        
        update_layout.addWidget(QLabel("Update Type:"), 0, 0)
        self.update_type = QComboBox()
        self.update_type.addItems(["Add Stock", "Remove Stock", "Set Stock"])
        self.update_type.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.update_type, 0, 1)
        
        update_layout.addWidget(QLabel("Quantity:"), 1, 0)
        self.quantity_input = QDoubleSpinBox()
        self.quantity_input.setMaximum(99999.99)
        self.quantity_input.setDecimals(2)
        self.quantity_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.quantity_input, 1, 1)
        
        update_layout.addWidget(QLabel("Unit:"), 2, 0)
        unit_label = QLabel(self.ingredient.unit)
        unit_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        update_layout.addWidget(unit_label, 2, 1)
        
        update_layout.addWidget(QLabel("Reason:"), 3, 0)
        self.reason_input = QComboBox()
        self.reason_input.addItems(["Purchase", "Usage", "Adjustment", "Waste", "Return", "Other"])
        self.reason_input.setEditable(True)
        self.reason_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.reason_input, 3, 1)
        
        update_layout.addWidget(QLabel("Notes:"), 4, 0)
        self.notes_input = QTextEdit()
        self.notes_input.setMaximumHeight(80)
        self.notes_input.setPlaceholderText("Enter additional notes about this stock update")
        self.notes_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.notes_input, 4, 1)
        
        update_group.setLayout(update_layout)
        layout.addWidget(update_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Update Stock")
        save_btn.clicked.connect(self.update_stock)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        
    def create_bulk_update_ui(self, layout):
        """Create UI for bulk stock update"""
        # Bulk update form
        update_group = QGroupBox("📊 Bulk Stock Update")
        update_layout = QGridLayout()
        
        update_layout.addWidget(QLabel("Update Type:"), 0, 0)
        self.bulk_update_type = QComboBox()
        self.bulk_update_type.addItems(["Add Stock", "Remove Stock", "Set Stock"])
        self.bulk_update_type.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.bulk_update_type, 0, 1)
        
        update_layout.addWidget(QLabel("Reason:"), 1, 0)
        self.bulk_reason_input = QComboBox()
        self.bulk_reason_input.addItems(["Purchase", "Usage", "Adjustment", "Waste", "Return", "Other"])
        self.bulk_reason_input.setEditable(True)
        self.bulk_reason_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.bulk_reason_input, 1, 1)
        
        update_layout.addWidget(QLabel("Notes:"), 2, 0)
        self.bulk_notes_input = QTextEdit()
        self.bulk_notes_input.setMaximumHeight(80)
        self.bulk_notes_input.setPlaceholderText("Enter notes about this bulk stock update")
        self.bulk_notes_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        update_layout.addWidget(self.bulk_notes_input, 2, 1)
        
        update_group.setLayout(update_layout)
        layout.addWidget(update_group)
        
        # Ingredients selection
        selection_group = QGroupBox("🥩 Select Ingredients")
        selection_layout = QVBoxLayout()
        
        # Search
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search ingredients...")
        self.search_input.textChanged.connect(self.filter_ingredients)
        self.search_input.setStyleSheet("padding: 8px; border: 2px solid #BDC3C7; border-radius: 5px;")
        search_layout.addWidget(self.search_input)
        selection_layout.addLayout(search_layout)
        
        # Ingredients list
        self.ingredients_list = QTableWidget()
        self.ingredients_list.setColumnCount(5)
        self.ingredients_list.setHorizontalHeaderLabels([
            "Select", "Name", "Category", "Current Stock", "Update Quantity"
        ])
        
        header = self.ingredients_list.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Select
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Category
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Current Stock
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Update Quantity
        
        selection_layout.addWidget(self.ingredients_list)
        selection_group.setLayout(selection_layout)
        layout.addWidget(selection_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Update Selected")
        save_btn.clicked.connect(self.bulk_update_stock)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        
        # Load ingredients
        self.load_ingredients_for_bulk()
        
    def load_data(self):
        """Load initial data"""
        if self.is_single:
            self.quantity_input.setValue(0.0)
            
    def load_ingredients_for_bulk(self):
        """Load ingredients for bulk update"""
        try:
            ingredients = self.session.query(Ingredient).all()
            self.ingredients_list.setRowCount(len(ingredients))
            
            for row, ingredient in enumerate(ingredients):
                # Select checkbox
                checkbox = QCheckBox()
                self.ingredients_list.setCellWidget(row, 0, checkbox)
                
                # Name
                self.ingredients_list.setItem(row, 1, QTableWidgetItem(ingredient.name))
                
                # Category
                category_name = ingredient.category.name if ingredient.category else "No Category"
                self.ingredients_list.setItem(row, 2, QTableWidgetItem(category_name))
                
                # Current Stock
                self.ingredients_list.setItem(row, 3, QTableWidgetItem(f"{ingredient.current_stock:.2f} {ingredient.unit}"))
                
                # Update Quantity input
                quantity_input = QDoubleSpinBox()
                quantity_input.setMaximum(99999.99)
                quantity_input.setDecimals(2)
                quantity_input.setStyleSheet("padding: 4px; border: 1px solid #BDC3C7; border-radius: 3px;")
                self.ingredients_list.setCellWidget(row, 4, quantity_input)
                
        except Exception as e:
            logger.error(f"Error loading ingredients for bulk update: {e}")
            
    def filter_ingredients(self):
        """Filter ingredients based on search text"""
        search_text = self.search_input.text().lower()
        
        for row in range(self.ingredients_list.rowCount()):
            name_item = self.ingredients_list.item(row, 1)
            if name_item:
                name = name_item.text().lower()
                self.ingredients_list.setRowHidden(row, search_text not in name)
                
    def update_stock(self):
        """Update stock for single ingredient"""
        try:
            quantity = self.quantity_input.value()
            if quantity <= 0:
                QMessageBox.warning(self, "Validation Error", "Quantity must be greater than 0!")
                return
                
            update_type = self.update_type.currentText()
            current_stock = self.ingredient.current_stock
            
            if update_type == "Add Stock":
                new_stock = current_stock + quantity
            elif update_type == "Remove Stock":
                if quantity > current_stock:
                    QMessageBox.warning(self, "Validation Error", "Cannot remove more stock than available!")
                    return
                new_stock = current_stock - quantity
            else:  # Set Stock
                new_stock = quantity
                
            self.ingredient.current_stock = new_stock
            self.session.commit()
            
            QMessageBox.information(self, "Success", f"Stock updated successfully! New stock: {new_stock:.2f} {self.ingredient.unit}")
            self.accept()
            
        except Exception as e:
            logger.error(f"Error updating stock: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update stock: {e}")
            self.session.rollback()
            
    def bulk_update_stock(self):
        """Update stock for multiple ingredients"""
        try:
            update_type = self.bulk_update_type.currentText()
            reason = self.bulk_reason_input.currentText()
            notes = self.bulk_notes_input.toPlainText().strip()
            
            updated_count = 0
            
            for row in range(self.ingredients_list.rowCount()):
                checkbox = self.ingredients_list.cellWidget(row, 0)
                if checkbox and checkbox.isChecked():
                    quantity_input = self.ingredients_list.cellWidget(row, 4)
                    if quantity_input and quantity_input.value() > 0:
                        # Get ingredient name to find the actual ingredient
                        name_item = self.ingredients_list.item(row, 1)
                        if name_item:
                            ingredient_name = name_item.text()
                            ingredient = self.session.query(Ingredient).filter_by(name=ingredient_name).first()
                            
                            if ingredient:
                                quantity = quantity_input.value()
                                current_stock = ingredient.current_stock
                                
                                if update_type == "Add Stock":
                                    ingredient.current_stock = current_stock + quantity
                                elif update_type == "Remove Stock":
                                    if quantity <= current_stock:
                                        ingredient.current_stock = current_stock - quantity
                                    else:
                                        continue  # Skip if not enough stock
                                else:  # Set Stock
                                    ingredient.current_stock = quantity
                                    
                                updated_count += 1
                                
            if updated_count > 0:
                self.session.commit()
                QMessageBox.information(self, "Success", f"Stock updated for {updated_count} ingredients!")
                self.accept()
            else:
                QMessageBox.warning(self, "No Updates", "No ingredients were selected or updated!")
                
        except Exception as e:
            logger.error(f"Error in bulk stock update: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update stock: {e}")
            self.session.rollback()


