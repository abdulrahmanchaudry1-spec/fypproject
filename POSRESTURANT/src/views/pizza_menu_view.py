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
    QTabWidget, QTextEdit, QCheckBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

# Import models
from models import (
    PizzaMenuItem, PizzaCategory, Ingredient, PizzaIngredient, 
    PizzaSize, SessionLocal, Base, engine
)

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='pizza_menu_view.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )

class PizzaMenuView(QWidget):
    """Pizza Menu Management View - Handles SALES ITEMS (menu items)"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("🍕 Pizza Menu Management")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Tab widget for different sections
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
        
    def create_menu_items_tab(self):
        """Create the menu items management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Toolbar
        toolbar = QHBoxLayout()
        
        add_btn = QPushButton("➕ Add New Pizza")
        add_btn.clicked.connect(self.add_new_pizza)
        toolbar.addWidget(add_btn)
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_menu_items)
        toolbar.addWidget(refresh_btn)
        
        toolbar.addStretch()
        
        # Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search pizzas...")
        self.search_input.textChanged.connect(self.filter_menu_items)
        toolbar.addWidget(self.search_input)
        
        layout.addLayout(toolbar)
        
        # Menu items table
        self.menu_table = QTableWidget()
        self.menu_table.setColumnCount(8)
        self.menu_table.setHorizontalHeaderLabels([
            "ID", "Name", "Category", "Small", "Medium", "Large", "XL", "Actions"
        ])
        
        # Set table properties
        header = self.menu_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # ID
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Category
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Small
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Medium
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Large
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # XL
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.menu_table)
        
        # Load initial data
        self.load_menu_items()
        
        widget.setLayout(layout)
        return widget
        
    def create_categories_tab(self):
        """Create the categories management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Toolbar
        toolbar = QHBoxLayout()
        
        add_cat_btn = QPushButton("➕ Add Category")
        add_cat_btn.clicked.connect(self.add_new_category)
        toolbar.addWidget(add_cat_btn)
        
        toolbar.addStretch()
        
        layout.addLayout(toolbar)
        
        # Categories table
        self.categories_table = QTableWidget()
        self.categories_table.setColumnCount(4)
        self.categories_table.setHorizontalHeaderLabels([
            "ID", "Name", "Description", "Actions"
        ])
        
        layout.addWidget(self.categories_table)
        
        # Load categories
        self.load_categories()
        
        widget.setLayout(layout)
        return widget
        
    def create_sizes_tab(self):
        """Create the sizes and pricing management tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Toolbar
        toolbar = QHBoxLayout()
        
        add_size_btn = QPushButton("➕ Add Size")
        add_size_btn.clicked.connect(self.add_new_size)
        toolbar.addWidget(add_size_btn)
        
        toolbar.addStretch()
        
        layout.addLayout(toolbar)
        
        # Sizes table
        self.sizes_table = QTableWidget()
        self.sizes_table.setColumnCount(5)
        self.sizes_table.setHorizontalHeaderLabels([
            "ID", "Pizza", "Size", "Diameter", "Price"
        ])
        
        layout.addWidget(self.sizes_table)
        
        # Load sizes
        self.load_sizes()
        
        widget.setLayout(layout)
        return widget
        
    def load_menu_items(self):
        """Load pizza menu items from database"""
        try:
            menu_items = self.session.query(PizzaMenuItem).all()
            self.menu_table.setRowCount(len(menu_items))
            
            for row, item in enumerate(menu_items):
                # ID
                self.menu_table.setItem(row, 0, QTableWidgetItem(str(item.id)))
                
                # Name
                self.menu_table.setItem(row, 1, QTableWidgetItem(item.name))
                
                # Category
                category_name = item.category.name if item.category else "No Category"
                self.menu_table.setItem(row, 2, QTableWidgetItem(category_name))
                
                # Prices
                self.menu_table.setItem(row, 3, QTableWidgetItem(f"Rs. {item.base_price_small:.0f}"))
                self.menu_table.setItem(row, 4, QTableWidgetItem(f"Rs. {item.base_price_medium:.0f}"))
                self.menu_table.setItem(row, 5, QTableWidgetItem(f"Rs. {item.base_price_large:.0f}"))
                self.menu_table.setItem(row, 6, QTableWidgetItem(f"Rs. {item.base_price_xl:.0f}"))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Pizza")
                edit_btn.clicked.connect(lambda checked, item=item: self.edit_pizza(item))
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Pizza")
                delete_btn.clicked.connect(lambda checked, item=item: self.delete_pizza(item))
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(delete_btn)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_widget.setLayout(actions_layout)
                
                self.menu_table.setCellWidget(row, 7, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading menu items: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load menu items: {e}")
            
    def load_categories(self):
        """Load pizza categories from database"""
        try:
            categories = self.session.query(PizzaCategory).all()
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
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Category")
                delete_btn.clicked.connect(lambda checked, cat=category: self.delete_category(cat))
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(delete_btn)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_widget.setLayout(actions_layout)
                
                self.categories_table.setCellWidget(row, 3, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load categories: {e}")
            
    def load_sizes(self):
        """Load pizza sizes from database"""
        try:
            sizes = self.session.query(PizzaSize).all()
            self.sizes_table.setRowCount(len(sizes))
            
            for row, size in enumerate(sizes):
                self.sizes_table.setItem(row, 0, QTableWidgetItem(str(size.id)))
                self.sizes_table.setItem(row, 1, QTableWidgetItem(size.pizza_menu_item.name if size.pizza_menu_item else "Unknown"))
                self.sizes_table.setItem(row, 2, QTableWidgetItem(size.size_name))
                self.sizes_table.setItem(row, 3, QTableWidgetItem(f"{size.diameter}\"" if size.diameter else "N/A"))
                self.sizes_table.setItem(row, 4, QTableWidgetItem(f"Rs. {size.base_price:.0f}"))
                
        except Exception as e:
            logger.error(f"Error loading sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load sizes: {e}")
            
    def add_new_pizza(self):
        """Add a new pizza menu item"""
        # Placeholder for now - will implement dialog later
        QMessageBox.information(self, "Info", "Add New Pizza functionality will be implemented in the next step")
        
    def add_new_category(self):
        """Add a new pizza category"""
        # Placeholder for now - will implement dialog later
        QMessageBox.information(self, "Info", "Add New Category functionality will be implemented in the next step")
        
    def add_new_size(self):
        """Add a new pizza size"""
        # Placeholder for now - will implement dialog later
        QMessageBox.information(self, "Info", "Add New Size functionality will be implemented in the next step")
        
    def edit_pizza(self, pizza_item):
        """Edit a pizza menu item"""
        # Placeholder for now - will implement dialog later
        QMessageBox.information(self, "Info", f"Edit Pizza '{pizza_item.name}' functionality will be implemented in the next step")
        
    def delete_pizza(self, pizza_item):
        """Delete a pizza menu item"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete '{pizza_item.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(pizza_item)
                self.session.commit()
                self.load_menu_items()
                self.data_changed.emit()
                QMessageBox.information(self, "Success", "Pizza deleted successfully!")
            except Exception as e:
                logger.error(f"Error deleting pizza: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete pizza: {e}")
                
    def edit_category(self, category):
        """Edit a pizza category"""
        # Placeholder for now - will implement dialog later
        QMessageBox.information(self, "Info", f"Edit Category '{category.name}' functionality will be implemented in the next step")
        
    def delete_category(self, category):
        """Delete a pizza category"""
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
                
    def refresh_menu_items(self):
        """Refresh the menu items table"""
        self.load_menu_items()
        
    def filter_menu_items(self):
        """Filter menu items based on search text"""
        search_text = self.search_input.text().lower()
        
        for row in range(self.menu_table.rowCount()):
            name_item = self.menu_table.item(row, 1)
            if name_item:
                name = name_item.text().lower()
                self.menu_table.setRowHidden(row, search_text not in name)


