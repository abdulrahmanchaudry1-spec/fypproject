# src/views/main_window.py
from sqlalchemy.sql import text
from models import role_view_permission
from sqlalchemy import select
from functools import partial
import os
import logging
from PyQt5.QtGui import QCursor, QIcon, QFont, QKeySequence, QColor
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QPushButton, QLabel, QTabWidget, QHBoxLayout,
    QMessageBox, QFrame, QSizePolicy, QStyle, QSpacerItem, QScrollArea, QAction,
    QToolBar, QStatusBar, QSplitter, QToolTip, QToolButton, QShortcut, QLineEdit, QListWidget, QListWidgetItem
)
#from .quick_add_product import QuickAddProductTab
from views.Payments import PaymentExpenseView
from views.generic_view import FormulationView
from views.emp_view import EmployeeManagementView
from views.banks_view import BankView
from sqlalchemy.exc import SQLAlchemyError
from PyQt5.QtCore import Qt, QSize, pyqtSignal, QTimer, QCoreApplication
from views.shorcuts import ShortcutsWindow
from views.product_receipt import ProductReceiptView
from views.register_history_view import RegisterHistoryView
from views.register_view import RegisterView
from views.dashboard import DashboardView
from views.product_expirary_view import ProductExpiryView
from views.sales_view import SalesFormView
from views.customer_view import CustomerView
from views.inventory_view import InventoryView
from views.supplier_view import SupplierView
from views.fast_food_menu_view import FastFoodMenuView
from views.ingredient_management_view import IngredientManagementView
from views.fast_food_order_view import FastFoodOrderView
from views.sale_history_form import SaleHistoryForm
from views.purchase_order_form import CreatePurchaseOrderDialog, PurchaseOrderForm
from views.sales_reports import SalesReportsView
from views.company_details_form import CompanyDetailsForm
from views.user_view import UserView
from views.backup_settings_view import BackupSettingsView
#from views.barcode_generator_view import BarcodeGeneratorView
from views.stock_management_view import StockManagementView
from views.expense_view import ExpenseFormView
from views.login_form import LoginForm
from views.category_view import CategoryView
from views.shelf_view import ShelfView
from views.vendor_view import VendorView
from views.wear_house import Warehouse, WarehouseManagementView
from views.student_view import StudentManagementView
from views.course_view import CourseManagementView
from views.card_management_view import CardManagementView
#from views.unit_view import UnitView
from views.profit_view import TransactionViewsss
from models import RegisterSession, SessionLocal, User, UserRoleEnum, ViewPermission

# Enable DPI scaling before any UI elements are created
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

# Configure logging for MainWindow
logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.setLevel(logging.DEBUG)
    handler = logging.FileHandler('main_window.log')
    handler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


class MainWindow(QMainWindow):
    """A comprehensive and visually appealing Main Window for RMS(OT)."""

    # Reference resolution for scaling
    REFERENCE_WIDTH = 1920
    REFERENCE_HEIGHT = 1080

    # Define a signal for data changes
    data_changed = pyqtSignal()

    def __init__(self, user: User):
        """
        Initializes the MainWindow.

        :param user: The currently authenticated user object.
        """
        super().__init__()

        # Set initial and minimum sizes
        self.setMinimumSize(800, 600)
        self.setWindowTitle("RMS(OT)")
        path_window = os.path.join(os.path.dirname(__file__), 'pics', 'ur.ico')
        self.setWindowIcon(QIcon(path_window))

        # Initialize SQLAlchemy session
        self.session = SessionLocal()
        try:
            self.user = self.session.merge(user)
            if not self.user:
                raise ValueError("User object is invalid or does not exist in the database.")
        except Exception as e:
            logger.exception(f"Error attaching user to session: {e}")
            QMessageBox.critical(
                self, "Session Error",
                "Failed to attach user session. Please try logging in again."
            )
            self.logout()
            return

        self.current_user = self.user
        logger.info(f"User '{self.current_user.username}' logged in successfully.")

        # Advanced styling for ToolTips
        QToolTip.setFont(QFont('Arial', 12))
        self.setStyleSheet("""
            QToolTip {
                color: #ffffff;
                background-color: #5C5C5C;
                border: 1px solid #aaaaaa;
                font-size: 12px;
            }
        """)
        self.backup_settings_view = BackupSettingsView(session=self.session, main_window=self)

        # Calculate scaling factor
        self.scaling_factor = self.calculate_scaling_factor()
        
        # Store all sidebar buttons and their view classes for search functionality
        self.all_actions = []

        # Initialize UI components
        self.init_ui()

        # Initialize and add all views
        self.init_views()

        # Apply role-based restrictions
        self.apply_role_restrictions()

        # Adjust UI based on screen size
        QTimer.singleShot(0, self.adjust_ui_for_screen)

    def calculate_scaling_factor(self):
        """Calculate scaling factor based on current screen size relative to 1920x1080."""
        screen = QCoreApplication.instance().primaryScreen()
        screen_size = screen.availableSize()  # Use available size to account for taskbars
        current_width = screen_size.width()
        current_height = screen_size.height()

        width_scale = current_width / self.REFERENCE_WIDTH
        height_scale = current_height / self.REFERENCE_HEIGHT
        return min(width_scale, height_scale)

    def handle_backup_triggered(self):
        """Handles the backup operation when triggered."""
        try:
            self.backup_settings_view.perform_backup()
            self.status_bar.showMessage("Backup completed successfully.", 5000)
            logger.info("Backup completed successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Backup Error", f"An error occurred during backup: {e}")
            logger.exception(f"Error during backup: {e}")

    def get_icon(self, icon_name):
        """Helper function to load icons from the 'src/views/icons' directory."""
        icon_path = os.path.join(os.path.dirname(__file__), 'icons', icon_name)
        if os.path.exists(icon_path):
            return QIcon(icon_path)
        logger.error(f"Icon not found: {icon_path}. Using default icon.")
        if icon_name == "left_arrow.png":
            return self.style().standardIcon(QStyle.SP_ArrowBack)
        elif icon_name == "right_arrow.png":
            return self.style().standardIcon(QStyle.SP_ArrowForward)
        return self.style().standardIcon(QStyle.SP_FileIcon)

    def init_ui(self):
        """Initializes the UI components with enhanced styling and layout."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.init_menu_bar()

        self.header = self.create_scrollable_header()
        main_layout.addWidget(self.header)
        self.header.setVisible(False)

        # Use QSplitter for responsive resizing
        self.splitter = QSplitter(Qt.Horizontal)
        # Allow the sidebar pane to fully collapse to 0 when hidden
        self.splitter.setChildrenCollapsible(True)
        self.splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.splitter.setHandleWidth(1)  # Thinner handle for more modern look

        # Create a container widget for the sidebar with a subtle shadow effect
        self.sidebar_container = QWidget()
        sidebar_container_layout = QVBoxLayout(self.sidebar_container)
        sidebar_container_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_container_layout.setSpacing(0)
        
        self.sidebar_scroll = QScrollArea()
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.sidebar = self.create_sidebar()
        self.sidebar_scroll.setWidget(self.sidebar)
        sidebar_width = int(250 * self.scaling_factor)
        # Ensure the sidebar can collapse to 0 width when hidden
        self.sidebar_container.setMinimumWidth(0)
        self.sidebar_scroll.setMinimumWidth(0)
        self.sidebar_scroll.setFixedWidth(sidebar_width)
        self.sidebar_scroll.setStyleSheet("""
            QScrollArea { 
                border: none; 
                background-color: #2C3E50;
            }
            QScrollBar:vertical {
                border: none;
                background: #34495E;
                width: 10px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #455A64;
                min-height: 20px;
                border-radius: 5px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                border: none;
                background: none;
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        
        sidebar_container_layout.addWidget(self.sidebar_scroll)
        self.splitter.addWidget(self.sidebar_container)

        # Main content area with improved tab widget and activity panel
        main_content = QWidget()
        main_content_layout = QVBoxLayout(main_content)
        main_content_layout.setContentsMargins(0, 0, 0, 0)
        main_content_layout.setSpacing(0)
        
        # Quick actions toolbar
      #  quick_action_bar = QWidget()
       # quick_action_layout = QHBoxLayout(quick_action_bar)
       # quick_action_layout.setContentsMargins(10, 5, 10, 5)
       # quick_action_bar.setStyleSheet("""
        '''   QWidget {
                background-color: #ECEFF1;
                border-bottom: 1px solid #B0BEC5;
            }
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 5px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #34495E;
            }
            QLabel {
                color: #455A64;
                font-weight: bold;
            }
        """)
        
        quick_action_layout.addWidget(QLabel("Quick Actions:"))
        
        # Add quick action buttons
        quick_actions = [
            ("New Sale", self.open_new_sale, "sales.png"),
            ("Inventory", lambda: self.open_tab(InventoryView, "Inventory & Stock"), "inventory.png"),
            ("CashBook", lambda: self.open_tab(RegisterView, "CashBook"), "register.png"),
            ("Dashboard", lambda: self.open_tab(DashboardView, "Dashboard"), "dashboard.png")
        ]
        
        for name, handler, icon_name in quick_actions:
            btn = QPushButton(name)
            btn.setIcon(self.get_icon(icon_name))
            btn.clicked.connect(handler)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            quick_action_layout.addWidget(btn)
        '''
        # Add global search
        self.global_search = QLineEdit()
        self.global_search.setPlaceholderText("Search features...")
        self.global_search.setFixedWidth(200)
        self.global_search.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 1px solid #B0BEC5;
                border-radius: 15px;
                padding: 5px 10px;
            }
            QLineEdit:focus {
               
            }
        """)
        self.global_search.textChanged.connect(self.filter_global_search)
       # quick_action_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
     #   quick_action_layout.addWidget(self.global_search)
        
      #  main_content_layout.addWidget(quick_action_bar)
        
        # Improved tab widget with better styling
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_tab)
        self.tab_widget.currentChanged.connect(self.on_tab_changed)
        self.tab_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.tab_widget.setDocumentMode(True)  # More modern look
        
        # Enhanced tab styling with active tab highlighting
        self.tab_widget.setStyleSheet("""
            /* Default tab styling */
            QTabBar::tab {
                background-color: #34495E;          /* Inactive tab background */
                color: #ECEFF1;                     /* Inactive tab text color */
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-weight: normal;
                border: none;
            }

            /* Active/Selected tab styling */
            QTabBar::tab:selected {
                background-color: #2C3E50;         /* Active tab background - darker */
                color: #FFFFFF;                     /* Active tab text color - white */
                font-weight: bold;                  /* Bold text for active tab */
                border-bottom: 3px solid #3498DB;   /* Blue underline for active tab */
            }

            /* Hover effect for inactive tabs */
            QTabBar::tab:hover:!selected {
                background-color: #3E5871;         /* Hover background - lighter */
                color: #FFFFFF;                     /* Hover text color - white */
            }

            /* Hover effect for active tab */
            QTabBar::tab:selected:hover {
                background-color: #2C3E50;         /* Keep same background on hover */
                color: #FFFFFF;                     /* Keep white text on hover */
            }

            /* Close button styling */
            QTabBar::close-button {
                image: url(""" + os.path.join(os.path.dirname(__file__), 'icons', 'close.png').replace('\\', '/') + """);
                subcontrol-position: right;
            }
            QTabBar::close-button:hover {
                background-color: rgba(255, 255, 255, 0.2);
                border-radius: 2px;
            }
        """)
        
        main_content_layout.addWidget(self.tab_widget)
        self.splitter.addWidget(main_content)
        self.splitter.setStretchFactor(1, 1)

        main_layout.addWidget(self.splitter)

        self.init_status_bar()

        self.header_shortcut = QShortcut(QKeySequence("Ctrl+Q"), self)
        self.header_shortcut.activated.connect(self.toggle_header_via_shortcut)
        
        # Global search shortcuts
        self.search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.search_shortcut.activated.connect(self.focus_global_search)

        # Apply a subtle shadow to the sidebar
        shadow_effect = """
         
        """
        self.sidebar_container.setObjectName("sidebar_container")
        self.sidebar_container.setStyleSheet(shadow_effect)
        
        # Create search results popup
        self.search_results = QListWidget()
        self.search_results.setWindowFlags(Qt.Popup)
        self.search_results.setStyleSheet("""
            QListWidget {
                background-color: white;
                border: 1px solid #B0BEC5;
                border-radius: 4px;
                padding: 5px;
                font-size: 14px;
            }
            QListWidget::item {
                padding: 5px;
                border-bottom: 1px solid #ECEFF1;
            }
            QListWidget::item:hover {
                background-color: #ECEFF1;
            }
            QListWidget::item:selected {
                background-color: #2C3E50;
                color: white;
            }
        """)
        self.search_results.itemClicked.connect(self.open_search_result)
        self.search_results.hide()
        
        # Add keyboard navigation for search results
        self.global_search.installEventFilter(self)

    def create_scrollable_header(self):
        """Creates a scrollable header with arrow buttons to navigate through header buttons."""
        header_container = QWidget()
        header_layout = QHBoxLayout(header_container)
        header_layout.setContentsMargins(int(5 * self.scaling_factor), int(5 * self.scaling_factor),
                                        int(5 * self.scaling_factor), int(5 * self.scaling_factor))
        header_layout.setSpacing(int(10 * self.scaling_factor))
        header_container.setFixedHeight(int(80 * self.scaling_factor))
        header_container.setStyleSheet("""
            QWidget {
                background-color: #34495E;
                color: white;
            }
        """)

        # Modern arrow buttons with rounded design
        self.header_left_arrow = QPushButton("<")
        arrow_size = int(30 * self.scaling_factor)
        self.header_left_arrow.setFixedSize(arrow_size, arrow_size)
        self.header_left_arrow.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: #ECF0F1;
                border: none;
                font-size: %dpx;
                border-radius: %dpx;
            }
            
            QPushButton:pressed {
                background-color: #1A252F;
                padding-top: 1px;
            }
        """ % (int(16 * self.scaling_factor), int(15 * self.scaling_factor)))
        self.header_left_arrow.clicked.connect(self.scroll_header_left)
        header_layout.addWidget(self.header_left_arrow)

        self.header_scroll_area = QScrollArea()
        self.header_scroll_area.setWidgetResizable(True)
        self.header_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.header_scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.header_scroll_area.setStyleSheet("""
            QScrollArea { 
                border: none; 
            }
            QScrollBar:horizontal {
                border: none;
                background: #34495E;
                height: 6px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background: #455A64;
                min-width: 20px;
                border-radius: 3px;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                border: none;
                background: none;
                width: 0px;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
        """)
        
        header_buttons_container = QWidget()
        self.header_buttons_layout = QHBoxLayout(header_buttons_container)
        self.header_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.header_buttons_layout.setSpacing(int(10 * self.scaling_factor))
        header_buttons_container.setLayout(self.header_buttons_layout)

        header_buttons = [
            ("Dashboard", "dashboard.png", DashboardView),
            ("Fast Food Orders", "sales.png", "FastFoodOrderView"),  # Changed from Pizza Orders
            ("Sales History", "sales_history.png", SaleHistoryForm),
            ("CashBook", "register.png", RegisterView),
            ("CashBook History", "history.png", RegisterHistoryView),
            ("Menu Management", "inventory.png", "FastFoodMenuView"),  # Changed from Pizza Menu
            ("Ingredients & Stock", "stock_management.png", "IngredientManagementView"),  # Changed from Ingredients
            ("Companies", "suppliers.png", SupplierView),
            ("Accounts", "customers.png", CustomerView),
            ("Expirary", "expirary.png", ProductExpiryView),
            ("Banks", "banks.png", BankView),
            ("Categories", "categories.png", CategoryView),
            #("Barcode Generator", "barcode.png", BarcodeGeneratorView),
            ("Product Receipt ", "receipt.png", ProductReceiptView),
            ("Shelves", "shelves.png", ShelfView),
            ("Formulations", "formulations.png", FormulationView),
            ("Payments", "payment.png", PaymentExpenseView),
            ("Dilay Proft", "profit.png", TransactionViewsss),
            ("Ware House ", "warehouse.png", Warehouse),
            ("User Management", "user_management.png", UserView),
            ("Business Details", "company_details.png", CompanyDetailsForm),
            ("Backup Settings", "backup_settings.png", BackupSettingsView),
            ("Expense", "expense.png", ExpenseFormView),
            ("Purchase Orders", "purchase_orders.png", PurchaseOrderForm),
            ("Reports", "reports.png", SalesReportsView),
            ("Employee Management", "employees.png", EmployeeManagementView),
           # ("Quick Add/Edit Products", "quick_add.png", QuickAddProductTab),
            ("Card Management", "business_card.png", CardManagementView),
        ]

        for name, icon_name, view_class in header_buttons:
            btn = QToolButton()
            btn.setText(name)
            btn.setIcon(self.get_icon(icon_name))
            icon_size = int(32 * self.scaling_factor)
            btn.setIconSize(QSize(icon_size, icon_size))
            btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            btn.setToolTip(f"<b>{name}</b><br/>{self.get_tooltip_text(name)}")
            btn.setStyleSheet("""
                QToolButton {
                    background-color: transparent;
                    color: #ECF0F1;
                    border: none;
                    border-radius: 6px;
                    padding: 8px;
                    font-weight: normal;
                }
                QToolButton:hover {
                    background-color: rgba(255, 255, 255, 0.1);
                    color: #69F0AE;
                }
                QToolButton:pressed {
                    background-color: rgba(0, 0, 0, 0.1);
                }
            """)
            if view_class:
                btn.clicked.connect(partial(self.open_tab, view_class, name))
            self.header_buttons_layout.addWidget(btn)

        btn_logout = QToolButton()
        btn_logout.setText("Logout")
        btn_logout.setIcon(self.get_icon("logout.png"))
        btn_logout.setIconSize(QSize(int(32 * self.scaling_factor), int(32 * self.scaling_factor)))
        btn_logout.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        btn_logout.setToolTip("<b>Logout</b><br/>Exit your current session securely.")
        btn_logout.clicked.connect(self.logout)
        btn_logout.setStyleSheet("""
            QToolButton {
                background-color: transparent;
                color: #ECF0F1;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-weight: normal;
            }
            QToolButton:hover {
                background-color: rgba(244, 67, 54, 0.2);
                color: #FF5252;
            }
            QToolButton:pressed {
                background-color: rgba(244, 67, 54, 0.3);
            }
        """)
        self.header_buttons_layout.addWidget(btn_logout)

        self.header_buttons_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
        self.header_scroll_area.setWidget(header_buttons_container)
        header_layout.addWidget(self.header_scroll_area)

        self.header_right_arrow = QPushButton(">")
        self.header_right_arrow.setFixedSize(arrow_size, arrow_size)
        self.header_right_arrow.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: #ECF0F1;
                border: none;
                font-size: %dpx;
                border-radius: %dpx;
            }
            QPushButton:hover {
                background-color: #1A252F;
                color: #69F0AE;
            }
            QPushButton:pressed {
                background-color: #1A252F;
                padding-top: 1px;
            }
        """ % (int(16 * self.scaling_factor), int(15 * self.scaling_factor)))
        self.header_right_arrow.clicked.connect(self.scroll_header_right)
        header_layout.addWidget(self.header_right_arrow)

        return header_container

    def scroll_header_left(self):
        """Scrolls the header buttons to the left."""
        current_pos = self.header_scroll_area.horizontalScrollBar().value()
        self.header_scroll_area.horizontalScrollBar().setValue(current_pos - 100)

    def scroll_header_right(self):
        """Scrolls the header buttons to the right."""
        current_pos = self.header_scroll_area.horizontalScrollBar().value()
        self.header_scroll_area.horizontalScrollBar().setValue(current_pos + 100)

    def get_tooltip_text(self, name):
        """Returns tooltip text based on the button name."""
        tooltips = {
            "Dashboard": "Overview of key metrics and activities.",
            "Sales Panel": "Open the sales interface.",
            "Sales History": "View past sales transactions.",
            "CashBook": "Open or close the register.",
            "CashBook History": "View previous register records.",
            "Inventory & Stock": "Manage and update product inventory.",
            "Stock Management": "Oversee stock levels and movements.",
            "Companies": "Manage supplier companies.",
            "Vendors": "Manage vendor accounts.",
            "Categories": "Organize products by category.",
            "Shelves": "Organize products by shelf location.",
            "User Management": "Add, update, or remove system users.",
            "Business Details": "View or modify company information.",
            "Backup Settings": "Configure database backup parameters.",
            "Expense": "Record and monitor business expenses.",
            "Customers": "Manage customer records.",
            "Car rental": "Manage car rent records.",
            "Purchase Orders": "Track orders placed with suppliers.",
            "Reports": "Generate or review reports.",
            "Employee Management": "Manage Employees",
            "Card Management": "Manage business card orders.",
        }
        return tooltips.get(name, "")

    def create_sidebar(self):
        """Creates and styles the sidebar with navigation buttons."""
        sidebar_widget = QWidget()
        sidebar_layout = QVBoxLayout(sidebar_widget)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        sidebar_widget.setStyleSheet("""
            QWidget {
                background-color: #2C3E50;
                color: #ECF0F1;
            }
            QLabel#userLabel {
                color: #ECF0F1;
                font-size: %dpx;
                font-weight: bold;
            }
            QFrame#userFrame {
                background-color: #1C2833;
                border-radius: 4px;
                margin: 4px;
            }
        """ % (int(18 * self.scaling_factor)))

        # Enhanced user profile section
        user_frame = QFrame()
        user_frame.setObjectName("userFrame")
        user_frame.setFixedHeight(int(100 * self.scaling_factor))
        user_layout = QVBoxLayout(user_frame)
        user_layout.setContentsMargins(int(15 * self.scaling_factor), int(15 * self.scaling_factor),
                                     int(15 * self.scaling_factor), int(15 * self.scaling_factor))

        username = (
            f"{self.current_user.first_name} {self.current_user.last_name}"
            if self.current_user and hasattr(self.current_user, 'first_name') and hasattr(self.current_user, 'last_name')
            else "User"
        )
        user_label = QLabel(f"Hello, {username}")
        user_label.setObjectName("userLabel")
        user_label.setFont(QFont("Arial", int(14 * self.scaling_factor), QFont.Bold))
        user_label.setAlignment(Qt.AlignCenter)
        user_role_label = QLabel(f"Role: {self.current_user.role.value}")
        user_role_label.setAlignment(Qt.AlignCenter)
        user_role_label.setStyleSheet("color: #B0BEC5; font-size: 12px;")
        
        user_layout.addWidget(user_label)
        user_layout.addWidget(user_role_label)
        sidebar_layout.addWidget(user_frame)

        # Add a subtle separator
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        separator.setStyleSheet("background-color: #34495E; max-height: 1px; margin: 5px 10px;")
        sidebar_layout.addWidget(separator)

        self.sidebar_buttons = {}

        buttons = [
            ("Dashboard", self.open_tab, "dashboard.png",
             "<b>Dashboard</b><br/>Overview of key metrics and activities.", DashboardView),
            ("Fast Food Orders", self.open_tab, "sales.png",
             "<b>Fast Food Orders</b><br/>Manage fast food orders and sales.", "FastFoodOrderView"),
            ("CashBook", self.open_tab, "register.png",
             "<b>CashBook</b><br/>Open or close the register.", RegisterView),
            ("Accounts", self.open_tab, "customers.png",
             "<b>Customers</b><br/>Manage customer records.", CustomerView),
            ("Sales History", self.open_tab, "sales_history.png",
             "<b>Sales History</b><br/>View past sales transactions.", SaleHistoryForm),
            ("CashBook History", self.open_tab, "history.png",
             "<b>CashBook History</b><br/>View previous register records.", RegisterHistoryView),
            ("Menu Management", self.open_tab, "inventory.png",
             "<b>Menu Management</b><br/>Manage fast food menu items and categories.", "FastFoodMenuView"),
            ("Ingredients & Stock", self.open_tab, "stock_management.png",
             "<b>Ingredients & Stock</b><br/>Manage fast food ingredients and stock.", "IngredientManagementView"),
            # ("Barcode Generator", self.open_tab, "barcode.png",
            #"<b>Barcode Generator</b><br/>Generate and print barcodes or price tags for products.", BarcodeGeneratorView),
            ("Companies", self.open_tab, "suppliers.png",
             "<b>Companies</b><br/>Manage supplier companies.", SupplierView),
            ("Categories", self.open_tab, "categories.png",
             "<b>Categories</b><br/>Organize products by category.", CategoryView),
            ("Courses", self.open_tab, "categories.png",
             "<b>Courses</b><br/>Manage available courses.", CourseManagementView),
            ("Shelves", self.open_tab, "shelves.png",
             "<b>Shelves</b><br/>Organize products by shelf location.", ShelfView),
             ("Formulations", self.open_tab, "formulations.png",
             "<b>Formulations</b><br/>Organize products by formulation.", FormulationView),
            ("Ware House", self.open_tab, "warehouse.png",
             "<b>Ware House</b><br/>To store stock holds.", Warehouse),

            ("Payments", self.open_tab, "payment.png",
             "<b>Payments</b><br/>Truck dipo related details.", PaymentExpenseView),
            ("Dilay Profits", self.open_tab, "profit.png",
             "<b>Dilay Profits</b><br/>Dilay profit related details.", TransactionViewsss),
            ("Banks", self.open_tab, "banks.png",
             "<b>Banks</b><br/>Manage bank accounts and related details.", BankView),
            ("User Management", self.open_tab, "user_management.png",
             "<b>User Management</b><br/>Add, update, or remove system users.", UserView),
            ("Business Details", self.open_tab, "company_details.png",
             "<b>Business Details</b><br/>View or modify company information.", CompanyDetailsForm),
            ("Employee Management", self.open_tab, "employees.png",
             "<b>Employee Details</b><br/>View or modify Employee information.", EmployeeManagementView),
            ("Student Management", self.open_tab, "employees.png",
             "<b>Student Details</b><br/>View or modify Student information.", StudentManagementView),
            ("Backup Settings", self.open_tab, "backup_settings.png",
             "<b>Backup Settings</b><br/>Configure database backup parameters.", BackupSettingsView),
            ("Expense", self.open_tab, "expense.png",
             "<b>Expense</b><br/>Record and monitor business expenses.", ExpenseFormView),
            ("Expirary", self.open_tab, "expirary.png",
             "<b>Expirary</b><br/>Manage Expirary records.", ProductExpiryView),
            ("Purchase Orders", self.open_tab, "purchase_orders.png",
             "<b>Purchase Orders</b><br/>Track orders placed with suppliers.", PurchaseOrderForm),
            ("Reports", self.open_tab, "reports.png",
             "<b>Reports</b><br/>Generate or review reports.", SalesReportsView),
             #("Quick Add/Edit Products", self.open_tab, "quick_add.png",
            #"<b>Quick Add/Edit Products</b><br/>Quickly add or edit products in bulk.", QuickAddProductTab),
            ("Card Management", self.open_tab, "business_card.png",
             "<b>Card Management</b><br/>Manage business card orders.", CardManagementView),
            ("Logout", self.logout, "logout.png",
             "<b>Logout</b><br/>Exit your current session securely.", None)
        ]

        # Create a container for buttons with category groups
        buttons_container = QWidget()
        buttons_layout = QVBoxLayout(buttons_container)
        buttons_layout.setContentsMargins(4, 8, 4, 8)
        buttons_layout.setSpacing(2)

        # Add category headers (single source of truth)
        categories = self.get_navigation_categories()

        # Only allowed titles should be searchable/openable from global search
        allowed_titles = self.get_navigation_view_titles()
        self.all_actions = []
        for name, handler, icon_name, tooltip, view_class in buttons:
            if name not in allowed_titles:
                continue
            self.all_actions.append({
                'name': name,
                'handler': handler,
                'view_class': view_class,
                'tooltip': tooltip,
                'icon': icon_name
            })

        # Create sidebar search (this one for filtering the sidebar only)
        self.sidebar_search = QLineEdit()
        self.sidebar_search.setPlaceholderText("Filter menu...")
        self.sidebar_search.setStyleSheet("""
            QLineEdit {
                background-color: #34495E;
                color: #ECF0F1;
                border-radius: 15px;
                padding: 5px 10px;
                margin: 5px 8px;
            }
      
        """)
        self.sidebar_search.textChanged.connect(self.filter_sidebar)
        sidebar_layout.addWidget(self.sidebar_search)

        # Create dictionary for all buttons
        button_dict = {name: (handler, icon, tooltip, view_class) for name, handler, icon, tooltip, view_class in buttons}
        
        # Create widgets for each category that can be shown/hidden
        self.category_widgets = {}
        
        for category, button_names in categories.items():
            # Create a container for this category
            category_container = QWidget()
            category_layout = QVBoxLayout(category_container)
            category_layout.setContentsMargins(0, 0, 0, 0)
            category_layout.setSpacing(2)
            
            # Add category header with collapsible arrow
            category_header = QPushButton(category)
            category_header.setStyleSheet("""
                QPushButton {
                    color: #B0BEC5;
                    font-weight: bold;
                    text-align: left;
                    padding: 8px 12px;
                    font-size: 13px;
                    background-color: transparent;
                    border: none;
                }
                QPushButton:hover {
                    color: #FFFFFF;
                }
            """)
            category_header.setCheckable(True)
            category_header.setChecked(True)
            
            # Store the category container
            self.category_widgets[category] = {
                'container': category_container,
                'buttons': []  # Will store buttons for this category
            }
            
            category_layout.addWidget(category_header)
            
            # Add buttons for this category
            for button_name in button_names:
                if button_name in button_dict:
                    handler, icon_name, tooltip, view_class = button_dict[button_name]
                    
                    if view_class:
                        btn = self.create_sidebar_button(button_name, handler, self.get_icon(icon_name), tooltip, view_class)
                        btn.setObjectName(button_name.lower().replace(" ", "_"))
                        btn.setStyleSheet("""
                            QPushButton {
                                text-align: left;
                                padding: 10px 15px 10px 15px;
                                border: none;
                                background-color: transparent;
                                color: #ECF0F1;
                                font-size: %dpx;
                                border-radius: 4px;
                                margin: 2px 5px;
                            }
                            QPushButton:hover {
                                background-color: #34495E;
                                color: #69F0AE;
                                border-left: 2px solid #69F0AE;
                            }
                            QPushButton:checked {
                                background-color: #2C3E50;
                                color: #FFFFFF;
                                font-weight: bold;
                                border-left: 3px solid #3498DB;
                                border-radius: 4px;
                            }
                            QPushButton:checked:hover {
                                background-color: #2C3E50;
                                color: #FFFFFF;
                                border-left: 3px solid #3498DB;
                            }
                        """ % (int(14 * self.scaling_factor)))
                        category_layout.addWidget(btn)
                        self.sidebar_buttons[btn.objectName()] = btn
                        # Add to category buttons list for filtering
                        self.category_widgets[category]['buttons'].append((btn, button_name))
                    else:
                        # Special styling for Logout button
                        btn = QPushButton(button_name)
                        btn.setCheckable(False)
                        btn.clicked.connect(handler)
                        btn.setIcon(self.get_icon(icon_name))
                        btn.setIconSize(QSize(int(18 * self.scaling_factor), int(18 * self.scaling_factor)))
                        btn.setToolTip(tooltip)
                        btn.setStyleSheet("""
                            QPushButton {
                                text-align: left;
                                padding: 10px 15px 10px 15px;
                                border: none;
                                background-color: transparent;
                                color: #ECF0F1;
                                font-size: %dpx;
                                border-radius: 4px;
                                margin: 2px 5px;
                            }
                            QPushButton:hover {
                                background-color: rgba(244, 67, 54, 0.2);
                                color: #FF5252;
                            }
                        """ % (int(14 * self.scaling_factor)))
                        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                        category_layout.addWidget(btn)
                        # Add to category buttons list for filtering
                        self.category_widgets[category]['buttons'].append((btn, button_name))
            
            # Add the category container to the sidebar
            buttons_layout.addWidget(category_container)
            
            # Connect category header to toggle visibility
            category_header.clicked.connect(lambda checked, c=category: self.toggle_category(c, checked))
            
            # Add a separator after each category except the last one
            if category != list(categories.keys())[-1]:
                separator = QFrame()
                separator.setFrameShape(QFrame.HLine)
                separator.setFrameShadow(QFrame.Sunken)
                separator.setStyleSheet("background-color: #34495E; max-height: 1px; margin: 10px 10px;")
                buttons_layout.addWidget(separator)

        buttons_layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        sidebar_layout.addWidget(buttons_container)

        fullscreen_icon = self.get_icon("fullscreen.png")
        fullscreen_btn = QPushButton("Toggle Full Screen")
        fullscreen_btn.setCheckable(True)
        fullscreen_btn.setFont(QFont("Arial", int(14 * self.scaling_factor)))
        fullscreen_btn.setIcon(fullscreen_icon)
        fullscreen_btn.setIconSize(QSize(int(18 * self.scaling_factor), int(18 * self.scaling_factor)))
        fullscreen_btn.setStyleSheet("""
            QPushButton {
                text-align: left;
                padding: 8px 15px;
                border: none;
                background-color: rgba(0, 0, 0, 0.2);
                color: #ECF0F1;
                font-size: %dpx;
                border-radius: 4px;
                margin: 8px;
            }
            QPushButton:hover {
                background-color: rgba(0, 0, 0, 0.3);
                color: #69F0AE;
            }
            QPushButton:checked {
                background-color: rgba(0, 200, 83, 0.2);
                color: #69F0AE;
            }
        """ % (int(14 * self.scaling_factor)))
        fullscreen_btn.setToolTip("<b>Toggle Full Screen</b><br/>Switch between fullscreen and windowed mode.")
        fullscreen_btn.clicked.connect(self.toggle_fullscreen)
        sidebar_layout.addWidget(fullscreen_btn)
        self.sidebar_buttons["toggle_full_screen"] = fullscreen_btn

        return sidebar_widget

    def create_sidebar_button(self, name, handler, icon, tooltip, view_class):
        """Creates a styled sidebar button with an icon and advanced HTML tooltip."""
        btn = QPushButton(name)
        btn.setCheckable(True)
        
        def button_clicked(checked):
            # Uncheck all other buttons first
            for button_name, button in self.sidebar_buttons.items():
                if button != btn and hasattr(button, 'setChecked'):
                    button.setChecked(False)
            # Check the clicked button
            btn.setChecked(True)
            # Call the original handler
            handler(view_class, name)
        
        btn.clicked.connect(button_clicked)
        btn.setIcon(icon)
        btn.setIconSize(QSize(int(18 * self.scaling_factor), int(18 * self.scaling_factor)))
        btn.setToolTip(tooltip)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        return btn

    def get_navigation_categories(self):
        """
        Single source of truth for what appears in Navigation (sidebar) AND what can be granted
        in the User Access/Permissions panel.
        """
        return {
            "Main": ["Dashboard", "Fast Food Orders", "CashBook", "Accounts"],
            "Records": ["Sales History", "CashBook History"],
            "Fast Food": ["Menu Management", "Ingredients & Stock"],
            "Finance": ["Payments", "Dilay Profits", "Banks", "Expense"],
            "Management": ["User Management", "Business Details", "Employee Management", "Backup Settings", "Expirary", "Purchase Orders", "Reports", "Quick Add/Edit Products"],
            "System": ["Logout"],
        }

    def get_navigation_view_titles(self):
        """Flattened whitelist of allowed view titles in navigation & permissions."""
        cats = self.get_navigation_categories()
        allowed = []
        for names in cats.values():
            allowed.extend(list(names))
        return set(allowed)

    def init_menu_bar(self):
        """Initializes the menu bar with organized menus and submenus."""
        menu_bar = self.menuBar()
        menu_bar.setNativeMenuBar(False)
        self.menu_actions = {}
        navigation_menu = menu_bar.addMenu("Navigation")
        allowed_titles = self.get_navigation_view_titles()

        sales_menu = navigation_menu.addMenu("Sales")
        sales_items = [
            ("Sales Panel", self.open_tab, "sales.png", "Ctrl+S",
             "<b>Sales Panel</b><br/>Access the main sales form and process orders.", SalesFormView),
            ("Sales History", self.open_tab, "sales_history.png", "Ctrl+Shift+S",
             "<b>Sales History</b><br/>View past sales transactions.", SaleHistoryForm)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in sales_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            sales_menu.addAction(action)
            self.menu_actions[name] = action

        cashbook_menu = navigation_menu.addMenu("CashBook")
        cashbook_items = [
            ("CashBook History", self.open_tab, "history.png", "Ctrl+H",
             "<b>CashBook History</b><br/>View previous register records.", RegisterHistoryView)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in cashbook_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            cashbook_menu.addAction(action)
            self.menu_actions[name] = action

        inventory_menu = navigation_menu.addMenu("Inventory")
        inventory_items = [
            ("Inventory & Stock", self.open_tab, "inventory.png", "Ctrl+I",
             "<b>Inventory & Stock</b><br/>Manage and update product inventory.", InventoryView),
            ("Stock Management", self.open_tab, "stock_management.png", "Ctrl+M",
             "<b>Stock Management</b><br/>Oversee stock levels and movements.", StockManagementView),
            #("Units", self.open_tab, "units.png", "Ctrl+U",
            #"<b>Units</b><br/>Manage units and subunits for products.", UnitView),
           # ("Barcode Generator", self.open_tab, "barcode.png", "Ctrl+B",
     #"<b>Barcode Generator</b><br/>Generate and print barcodes or price tags for products.", BarcodeGeneratorView)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in inventory_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            inventory_menu.addAction(action)
            self.menu_actions[name] = action

        suppliers_menu = navigation_menu.addMenu("Suppliers")
        suppliers_items = [
            ("Companies", self.open_tab, "suppliers.png", "Ctrl+P",
             "<b>Companies</b><br/>Manage supplier companies.", SupplierView),
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in suppliers_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            suppliers_menu.addAction(action)
            self.menu_actions[name] = action

        categories_menu = navigation_menu.addMenu("Categories")
        categories_items = [
            ("Categories", self.open_tab, "categories.png", "Ctrl+G",
             "<b>Categories</b><br/>Organize products by category.", CategoryView),
            ("Courses", self.open_tab, "categories.png", "Ctrl+Shift+G",
             "<b>Courses</b><br/>Manage available courses.", CourseManagementView),
            ("Card Management", self.open_tab, "business_card.png", "Ctrl+Shift+C",
             "<b>Card Management</b><br/>Manage business card orders.", CardManagementView),
            ("Product Receipt", self.open_tab, "receipt.png", "Ctrl+;",
             "<b>Product Receipt</b><br/>Product for printing.", ProductReceiptView),
            ("Shelves", self.open_tab, "shelves.png", "Ctrl+L",
             "<b>Shelves</b><br/>Organize products by shelf location.", ShelfView),
            ("Ware House", self.open_tab, "warehouse.png", "Ctrl+A",
             "<b>Ware House</b><br/>Stock holds.", Warehouse),
            ("Formulations", self.open_tab, "formulations.png", "Ctrl+F",
            "<b>Formulations</b><br/>Manage product formulations or recipes.", FormulationView)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in categories_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            categories_menu.addAction(action)
            self.menu_actions[name] = action

        management_menu = navigation_menu.addMenu("Management")
        management_items = [
            ("User Management", self.open_tab, "user_management.png", "Ctrl+U",
             "<b>User Management</b><br/>Add, update, or remove system users.", UserView),
            ("Business Details", self.open_tab, "company_details.png", "Ctrl+B",
             "<b>Business Details</b><br/>View or modify company information.", CompanyDetailsForm),
            ("Backup Settings", self.open_tab, "backup_settings.png", "Ctrl+K",
             "<b>Backup Settings</b><br/>Configure database backup parameters.", BackupSettingsView),
            ("Payments", self.open_tab, "payment.png", "Ctrl+X",
             "<b>Payments</b><br/>Payments records.", PaymentExpenseView),
            ("Profit Transactions", self.open_tab, "profit.png", "Ctrl+X",
             "<b>Dilay profit</b><br/>Dilay profit records.", TransactionViewsss),
            ("Expense", self.open_tab, "expense.png", "Ctrl+E",
             "<b>Expense</b><br/>Record and monitor business expenses.", ExpenseFormView),
            ("Banks", self.open_tab, "banks.png", "Ctrl+W",
             "<b>Banks</b><br/>Manage bank accounts and related details.", BankView),
            ("Employee Management", self.open_tab, "employees.png", "Ctrl+J",
             "<b>Employee Management</b><br/>Manage employees and their salaries.", EmployeeManagementView),
            ("Student Management", self.open_tab, "employees.png", "Ctrl+Shift+J",
             "<b>Student Management</b><br/>Manage students and their courses.", StudentManagementView),
            ("Card Management", self.open_tab, "business_card.png", "Ctrl+Shift+C",
             "<b>Card Management</b><br/>Manage business card orders.", CardManagementView),
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in management_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            management_menu.addAction(action)
            self.menu_actions[name] = action

        reports_menu = navigation_menu.addMenu("Reports")
        reports_items = [
            ("Sales Reports", self.open_tab, "reports.png", "Ctrl+R",
             "<b>Sales Reports</b><br/>Generate or review sales reports.", SalesReportsView),
            ("Purchase Orders", self.open_tab, "purchase_orders.png", "Ctrl+O",
             "<b>Purchase Orders</b><br/>Track orders placed with suppliers.", PurchaseOrderForm)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in reports_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            action.triggered.connect(partial(handler, view_class, name))
            action.setToolTip(tooltip)
            reports_menu.addAction(action)
            self.menu_actions[name] = action

        general_items = [
            ("Dashboard", self.open_tab, "dashboard.png", "Ctrl+D",
             "<b>Dashboard</b><br/>Overview of key metrics and activities.", DashboardView),
            ("Customers", self.open_tab, "customers.png", "Ctrl+Y",
             "<b>Customers</b><br/>Manage customer records.", CustomerView),
            ("Expirary", self.open_tab, "expirary.png", "Ctrl+,",
             "<b>Expirary</b><br/>Manage Expirary records.", ProductExpiryView),
            ("Logout", self.logout, "logout.png", "Ctrl+Shift+Q",
             "<b>Logout</b><br/>Exit your current session securely.", None)
        ]
        for name, handler, icon_name, shortcut, tooltip, view_class in general_items:
            if name not in allowed_titles:
                continue
            action = QAction(QIcon(self.get_icon(icon_name)), name, self)
            action.setShortcut(shortcut)
            if view_class:
                action.triggered.connect(partial(handler, view_class, name))
            else:
                action.triggered.connect(handler)
            action.setToolTip(tooltip)
            navigation_menu.addAction(action)
            self.menu_actions[name] = action

        view_menu = menu_bar.addMenu("View")
        self.toggle_sidebar_action = QAction("Toggle Sidebar", self, checkable=True)
        self.toggle_sidebar_action.setChecked(True)
        self.toggle_sidebar_action.setShortcut("Ctrl+T")
        self.toggle_sidebar_action.setToolTip("<b>Toggle Sidebar</b><br/>Show or hide the sidebar.")
        self.toggle_sidebar_action.triggered.connect(self.toggle_sidebar)
        view_menu.addAction(self.toggle_sidebar_action)

        self.toggle_header_action = QAction("Toggle Header", self, checkable=True)
        self.toggle_header_action.setChecked(False)
        self.toggle_header_action.setShortcut("Ctrl+H")
        self.toggle_header_action.setToolTip("<b>Toggle Header</b><br/>Show or hide the header.")
        self.toggle_header_action.triggered.connect(self.toggle_header)
        view_menu.addAction(self.toggle_header_action)

        help_menu = menu_bar.addMenu("Help")
        about_action = QAction("About", self)
        about_action.setToolTip("<b>About</b><br/>Learn more about this application.")
        shortcuts_menu = menu_bar.addMenu("Shortcuts")
        self.shortcuts_action = QAction("Shortcuts Guide", self)
        self.shortcuts_action.setShortcut("Ctrl+Shift+H")
        self.shortcuts_action.setToolTip("<b>Shortcuts Guide</b><br/>View all system shortcuts.")
        self.shortcuts_action.triggered.connect(self.open_shortcuts_window)
        shortcuts_menu.addAction(self.shortcuts_action)

        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)

    def open_shortcuts_window(self):
        """Opens the Shortcuts Guide window."""
        try:
            if not hasattr(self, 'shortcuts_window') or self.shortcuts_window is None:
                self.shortcuts_window = ShortcutsWindow()
            self.shortcuts_window.show()
            self.shortcuts_window.raise_()
            self.shortcuts_window.activateWindow()
            logger.info("Shortcuts Guide opened.")
        except Exception as e:
            logger.exception(f"Error opening Shortcuts Guide: {e}")
            QMessageBox.critical(self, "Error", f"Failed to open Shortcuts Guide: {e}")

    def init_status_bar(self):
        """Initializes the status bar to provide feedback to the user."""
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #34495E;
                color: #ECF0F1;
                padding: 4px;
                font-size: 12px;
            }
        """)
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready", 5000)

    def toggle_header_via_shortcut(self):
        """Toggle the header visibility via Ctrl+Q shortcut."""
        self.toggle_header()
        self.toggle_header_action.setChecked(self.header.isVisible())

    def toggle_header(self):
        """Toggle the visibility of the header."""
        is_visible = self.header.isVisible()
        self.header.setVisible(not is_visible)
        state = "shown" if not is_visible else "hidden"
        logger.info(f"Header {state}.")
        self.status_bar.showMessage(f"Header {state.capitalize()}", 5000)

    def init_views(self):
        """Initialize all views."""
        try:
            self.register_view = RegisterView(session=self.session, user=self.current_user)
            self.add_tab(self.register_view, "CashBook")
            index = self.tab_widget.indexOf(self.register_view)
            self.tab_widget.tabBar().setTabVisible(index, False)
            logger.info("RegisterView initialized and added to tabs (hidden).")
        except Exception as e:
            logger.exception(f"Error initializing views: {e}")
            QMessageBox.critical(self, "Initialization Error", f"An error occurred while initializing views: {e}")

    def add_tab(self, widget, title):
        """Adds a new tab with the given widget and title."""
        for index in range(self.tab_widget.count()):
            if self.tab_widget.tabText(index) == title:
                self.tab_widget.setCurrentIndex(index)
                return

        if self.tab_widget.count() >= 20:
            QMessageBox.warning(self, "Tab Limit Reached", "Maximum number of tabs (20) reached.")
            return

        icon_path = os.path.join(os.path.dirname(__file__), 'icons', f'{title.lower().replace(' ', '_')}.png')
        icon = QIcon(icon_path) if os.path.exists(icon_path) else self.style().standardIcon(QStyle.SP_FileIcon)

        self.tab_widget.addTab(widget, icon, title)
        self.tab_widget.setCurrentWidget(widget)
        self.status_bar.showMessage(f"{title} Loaded", 5000)
        # Avoid UnicodeEncodeError on Windows console encodings (emoji in titles)
        safe_title = (title or "").encode("ascii", errors="backslashreplace").decode("ascii")
        logger.info(f"Opened tab: {safe_title}")

    def close_tab(self, index):
        """Closes the tab at the specified index."""
        widget = self.tab_widget.widget(index)
        if widget:
            widget.deleteLater()
        self.tab_widget.removeTab(index)
        self.status_bar.showMessage("Tab Closed", 5000)
        logger.info("Tab Closed")

    def open_tab(self, view_class, title):
        """Opens a new tab with the specified view class and title."""
        try:
            # Handle string-based view names for fast food views
            if isinstance(view_class, str):
                # Enforce register-open restriction for string-based fast food views too
                if view_class in ("FastFoodOrderView", "FastFoodMenuView", "IngredientManagementView"):
                    if not self.is_register_open():
                        QMessageBox.warning(self, "Register Closed", f"The cash register must be open to access {title}.")
                        return

                if view_class == "FastFoodOrderView":
                    view = FastFoodOrderView(session=self.session, main_window=self)
                elif view_class == "FastFoodMenuView":
                    view = FastFoodMenuView(session=self.session, main_window=self)
                elif view_class == "IngredientManagementView":
                    view = IngredientManagementView(session=self.session, main_window=self)
                else:
                    # Fallback to default behavior - skip this case for now
                    QMessageBox.warning(self, "Unknown View", f"Unknown view class: {view_class}")
                    return
                
                # Connect data changed signal for fast food views
                if hasattr(view, 'refresh'):
                    self.data_changed.connect(view.refresh)
                elif hasattr(view, 'load_data'):
                    self.data_changed.connect(view.load_data)
                elif hasattr(view, 'load_inventory'):
                    self.data_changed.connect(view.load_inventory)
                
                # Add tab and return early
                self.add_tab(view, title)
                return
            elif view_class in [SalesFormView, ExpenseFormView, PurchaseOrderForm, CustomerView, VendorView, BankView, EmployeeManagementView,FastFoodMenuView,FastFoodOrderView,IngredientManagementView]:
                if not self.is_register_open():
                    QMessageBox.warning(self, "Register Closed", f"The cash register must be open to access {title}.")
                    return
            if self.tab_widget.count() >= 20:
                QMessageBox.warning(self, "Tab Limit Reached", "Maximum number of tabs (20) reached.")
                return

            if view_class == DashboardView:
                view = view_class(session=self.session, main_window=self)
            elif view_class == SalesFormView:
                view = view_class(session=self.session, main_window=self, user=self.current_user, register_view=self.register_view)
            elif view_class == RegisterView:
                view = view_class(session=self.session, user=self.current_user)
            #elif view_class == QuickAddProductTab:  # Add this condition
                #view = view_class(session=self.session, main_window=self)
            #elif view_class == UnitView:
               # view = view_class(session=self.session,main_window=self)
            elif view_class == RegisterHistoryView:
                view = view_class(session=self.session, main_window=self, user=self.current_user)
            elif view_class == SaleHistoryForm:
                view = view_class(session=self.session, user=self.current_user, main_window=self)
            elif view_class == UserView:
                view = view_class(session=self.session, main_window=self, user=self.current_user)
            elif view_class == CategoryView:
                view = view_class(session=self.session)
            elif view_class == CourseManagementView:
                view = view_class(session=self.session)
            elif view_class == ProductReceiptView:
                view = view_class(session=self.session)
            elif view_class == Warehouse:
                view = WarehouseManagementView(session=self.session)
                title = "Ware House"
            elif view_class == ShelfView:
                view = view_class(session=self.session)
            elif view_class == TransactionViewsss:
                view = view_class(session=self.session)
            elif view_class == PaymentExpenseView:
                view = view_class(register_view=self.register_view, session=self.session)
            elif view_class == CompanyDetailsForm:
                view = view_class(session=self.session, main_window=self, user=self.current_user)
            elif view_class == SalesReportsView:
                view = view_class(session=self.session)
            elif view_class == CustomerView:
                view = view_class(register_view=self.register_view, session=self.session, main_window=self)
            elif view_class == ProductExpiryView:
                view = view_class(session=self.session, main_window=self)
            elif view_class == ExpenseFormView:
                view = view_class(session=self.session, main_window=self, user=self.current_user, register_view=self.register_view)
            elif view_class == FormulationView:
               view = view_class(session=self.session)
            #elif view_class == BarcodeGeneratorView:
              #  view = view_class(session=self.session, main_window=self)
            elif view_class == VendorView:
                view = view_class(session=self.session, main_window=self)
            elif view_class == EmployeeManagementView:
                view = view_class(session=self.session, register_view=self.register_view, main_window=self)
            elif view_class == StudentManagementView:
                view = view_class(session=self.session, main_window=self)
            elif view_class == PurchaseOrderForm:
                view = view_class(session=self.session, register_view=self.register_view, main_window=self)
            elif view_class == BankView:
                view = view_class(register_view=self.register_view, session=self.session, main_window=self)
            elif view_class == CardManagementView:
                view = view_class(session=self.session, main_window=self)
            else:
                view = view_class(session=self.session, main_window=self)

            if hasattr(view, 'refresh'):
                self.data_changed.connect(view.refresh)
            elif hasattr(view, 'load_data'):
                self.data_changed.connect(view.load_data)
            elif hasattr(view, 'load_inventory'):
                self.data_changed.connect(view.load_inventory)

            self.add_tab(view, title)

        except TypeError as te:
            logger.error(f"TypeError while opening tab '{title}': {te}")
            QMessageBox.critical(self, "Error", f"Failed to open {title} tab: {te}")
        except Exception as e:
            logger.exception(f"Error opening tab '{title}': {e}")
            QMessageBox.critical(self, "Error", f"Failed to open {title} tab: {e}")

    def show_dashboard(self):
        """Display the Dashboard view in a new tab."""
        self.open_tab(DashboardView, "Dashboard")

    def apply_role_restrictions(self):
        """Hide or show buttons and menu actions based on user's role and permissions."""
        if not self.user or not self.user.role:
            QMessageBox.critical(self, "Role Error", "User information is missing. Access denied.")
            self.logout()
            return

        nav_whitelist = self.get_navigation_view_titles()
        if self.user.role == UserRoleEnum.admin:
            allowed_views = set(nav_whitelist)
        else:
            allowed_views = set(self.get_user_permissions()).intersection(nav_whitelist)

        for btn_key, btn in self.sidebar_buttons.items():
            btn.hide()

        for view_name in allowed_views:
            btn_key = view_name.lower().replace(" ", "_")
            btn = self.sidebar_buttons.get(btn_key)
            if btn:
                btn.show()

        for action_name, action in self.menu_actions.items():
            action.setVisible(action_name in allowed_views)

        logger.info(f"Applied role-based restrictions. Allowed views: {allowed_views}")

    def get_user_permissions(self):
        """Retrieve the list of view names the current user has access to."""
        role_permissions = self.get_role_permissions(role=None)
        user_permissions = self.session.query(ViewPermission.view_name).filter_by(user_id=self.user.id).all()
        user_permissions = [perm.view_name for perm in user_permissions]
        allowed_views = set(role_permissions).union(set(user_permissions))
        allowed_views = allowed_views.intersection(self.get_navigation_view_titles())
        logger.debug(f"Role-based permissions: {role_permissions}")
        logger.debug(f"User-specific permissions: {user_permissions}")
        logger.debug(f"Total allowed views: {allowed_views}")
        return list(allowed_views)

    def get_role_permissions(self, role):
        """Fetch permissions for the given role from the role_view_permission table."""
        try:
            stmt = select(role_view_permission.c.view_name).where(role_view_permission.c.role == role)
            result = self.session.execute(stmt).all()
            return [row.view_name for row in result]
        except Exception as e:
            print(f"Error fetching permissions for role {role}: {e}")
            return []

    def remove_restricted_views(self):
        """Remove restricted views from the tab widget."""
        restricted_views = [
            "user_management_view", "backup_settings_view", "company_details_view", "purchase_orders_view",
            "reports_view", "stock_management_view", "barcode_generator_view", "customer_view", "inventory_view",
            "car_rental", "suppliers_view", "sales_history_view", "expense_view", "category_view", "shelf_view",
            "formulation_view", "vendor_view"
        ]
        for view_name in restricted_views:
            view = getattr(self, view_name, None)
            if view:
                index = self.tab_widget.indexOf(view)
                if index != -1:
                    self.tab_widget.removeTab(index)
                    view.deleteLater()
                    setattr(self, view_name, None)
        logger.info("Restricted views removed from tabs.")

    def toggle_fullscreen(self):
        """Toggle between full-screen and normal window mode."""
        if self.isFullScreen():
            self.showNormal()
            self.sidebar_scroll.setVisible(True)
            # Readjust splitter so sidebar regains its width proportion
            try:
                total = max(self.width(), 1)
                sidebar_width = int(250 * self.scaling_factor)
                main_width = max(total - sidebar_width, 1)
                self.splitter.setSizes([sidebar_width, main_width])
            except Exception:
                pass
            logger.info("Exited full-screen mode.")
            self.status_bar.showMessage("Exited Full-Screen Mode", 5000)
        else:
            self.showFullScreen()
            self.sidebar_scroll.setVisible(False)
            # Give all space to main content when fullscreen without sidebar
            try:
                self.splitter.setSizes([0, max(self.width(), 1)])
            except Exception:
                pass
            logger.info("Entered full-screen mode.")
            self.status_bar.showMessage("Entered Full-Screen Mode", 5000)

    def toggle_sidebar(self):
        """Toggle the visibility of the sidebar."""
        is_visible = self.sidebar_scroll.isVisible()
        self.sidebar_scroll.setVisible(not is_visible)
        # Adjust splitter sizes so main content reflows properly
        try:
            if not is_visible:
                # We are hiding the sidebar
                # Hard set first pane to 0 to avoid leftover gap
                self.sidebar_container.setMaximumWidth(0)
                self.splitter.setSizes([0, max(self.width(), 1)])
            else:
                # We are showing the sidebar again
                self.sidebar_container.setMaximumWidth(16777215)
                sidebar_width = int(250 * self.scaling_factor)
                total = max(self.width(), 1)
                main_width = max(total - sidebar_width, 1)
                self.splitter.setSizes([sidebar_width, main_width])
        except Exception:
            pass
        self.toggle_sidebar_action.setChecked(not is_visible)
        state = "shown" if not is_visible else "hidden"
        logger.info(f"Sidebar {state}.")
        self.status_bar.showMessage(f"Sidebar {state.capitalize()}", 5000)

    def toggle_toolbar(self):
        """Toggle the visibility of the toolbar."""
        is_visible = self.toolbar.isVisible()
        self.toolbar.setVisible(not is_visible)
        self.toggle_toolbar_action.setChecked(not is_visible)
        state = "shown" if not is_visible else "hidden"
        logger.info(f"Toolbar {state}.")
        self.status_bar.showMessage(f"Toolbar {state.capitalize()}", 5000)

    def set_theme(self, theme):
        """Set the application's theme."""
        if theme == "dark":
            self.setStyleSheet("""
                QMainWindow {
                    background-color: #34495E;
                    color: #ECF0F1;
                }
                QMenuBar {
                    background-color: #2C3E50;
                    color: #ECF0F1;
                }

    
                QMenu {
                    background-color: #2C3E50;
                    color: #ECF0F1;
                }

    
                QToolBar {
                    background-color: #2C3E50;
                }
                QToolTip {
                    color: #ffffff;
                    background-color: #5C5C5C;
                    border: 1px solid #aaaaaa;
                }
                QTabWidget::pane {
                    border: 1px solid #ccc;
                }

                QStatusBar {
                    background-color: #2C3E50;
                    color: #ECF0F1;
                }
            """)
            self.status_bar.setStyleSheet("QStatusBar { background-color: #2C3E50; color: #ECF0F1; }")
            logger.info("Dark theme applied.")
            self.status_bar.showMessage("Dark Theme Applied", 5000)
        else:
            self.setStyleSheet("""
                QTabWidget::pane {
                    border: none;
                }
                QTabBar::tab:selected {
                    background: #e0e0e0;
                    color: black;
                }
                QStatusBar {
                    background-color: #f0f0f0;
                    color: black;
                }
            """)
            self.status_bar.setStyleSheet("")
            logger.info("Light theme applied.")
            self.status_bar.showMessage("Light Theme Applied", 5000)

    def show_about_dialog(self):
        """Display the About dialog."""
        QMessageBox.about(self, "About RMS(OT)", "RMS(OT)\n\nVersion 2.0\n\n© 2026 RMS(OT). All rights reserved.")

    def logout(self):
        """Handle user logout."""
        confirm = QMessageBox.question(self, "Logout", "Are you sure you want to logout?",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if confirm == QMessageBox.Yes:
            try:
                self.session.close()
                self.close()
                self.open_login()
                logger.info("User logged out successfully.")
            except Exception as e:
                logger.exception(f"Error during logout: {e}")
                QMessageBox.critical(self, "Logout Error", f"An error occurred during logout: {e}")

    def open_login(self):
        """Open the login form after logout."""
        try:
            self.login_form = LoginForm()
            self.login_form.setWindowTitle("RMS(OT) - Login")
            self.login_form.setMinimumSize(600, 500)
            self.login_form.show()
            self.login_form.raise_()
            self.login_form.activateWindow()
            logger.info("Login form opened.")
        except Exception as e:
            logger.exception(f"Error opening login form: {e}")
            QMessageBox.critical(self, "Login Error", f"Failed to open login form: {e}")

    def closeEvent(self, event):
        """Ensure the session is closed and backup is performed when the window is closed."""
        try:
            if self.backup_settings_view.is_backup_enabled():
                self.backup_settings_view.perform_backup()
        except Exception as e:
            logger.exception(f"Error during automatic backup on close: {e}")
        finally:
            self.session.close()
            event.accept()
            logger.info("Application closed.")

    def is_backup_enabled(self):
        """Returns True if backup is enabled, False otherwise."""
        return True  # Replace with actual logic

    def adjust_ui_for_screen(self):
        """Adjust UI elements based on the scaling factor."""
        self.scaling_factor = self.calculate_scaling_factor()
        sidebar_width = int(250 * self.scaling_factor)
        self.sidebar_scroll.setFixedWidth(sidebar_width)
        header_height = int(80 * self.scaling_factor)
        self.header.setFixedHeight(header_height)
        base_font_size = int(14 * self.scaling_factor)
        self.adjust_fonts(base_font_size)
        # Respect current sidebar visibility and reassign splitter sizes
        try:
            total = max(self.width(), 1)
            if self.sidebar_scroll.isVisible():
                self.sidebar_container.setMaximumWidth(16777215)
                main_width = max(total - sidebar_width, 1)
                self.splitter.setSizes([sidebar_width, main_width])
            else:
                self.sidebar_container.setMaximumWidth(0)
                self.splitter.setSizes([0, total])
        except Exception:
            pass

    def adjust_fonts(self, base_size):
        """Adjust font sizes for various widgets based on the scaled base size."""
        user_label = self.sidebar.findChild(QLabel, "userLabel")
        if user_label:
            user_label.setFont(QFont("Arial", base_size, QFont.Bold))

        for btn_name, btn in self.sidebar_buttons.items():
            font_size = base_size if btn_name != "toggle_full_screen" else base_size + int(2 * self.scaling_factor)
            btn.setFont(QFont("Arial", font_size))

    @staticmethod
    def run_app():
        """Run the application."""
        import sys
        from PyQt5.QtWidgets import QApplication, QMessageBox
        from models import SessionLocal, User, UserRoleEnum

        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        app = QApplication(sys.argv)

        logger.info("Starting RMS(OT) System.")

        session = SessionLocal()
        user = session.query(User).filter_by(username='admin').first()
        session.close()

        if user:
            window = MainWindow(user)
            window.show()
            sys.exit(app.exec_())
        else:
            QMessageBox.critical(None, "User Not Found", "Admin user not found.")
            sys.exit(1)

    def is_register_open(self):
        """Check if the register is open."""
        register_session = self.session.query(RegisterSession).filter_by(status='open').first()
        return bool(register_session)

    def user_has_access(self, view_title):
        """Check if the current user has access to the given view."""
        if view_title not in self.get_navigation_view_titles():
            return False
        if self.user.role == UserRoleEnum.admin:
            return True
        allowed_views = self.get_user_permissions()
        return view_title in allowed_views

    # Add new methods for search functionality
    
    def open_new_sale(self):
        """Opens a new sales panel."""
        self.open_tab(SalesFormView, "Sales Panel")
        
    def focus_global_search(self):
        """Focus the global search box."""
        self.global_search.setFocus()
        self.global_search.selectAll()
        
    def filter_global_search(self, text):
        """Filter the global search results based on user input."""
        if not text:
            self.search_results.hide()
            return
            
        # Clear current results
        self.search_results.clear()
        
        # Match actions against search text
        matched_count = 0
        
        # First add exact matches
        exact_matches = []
        partial_matches = []
        
        for action in self.all_actions:
            # Check if this is an exact match (starts with search text)
            if action['name'].lower().startswith(text.lower()):
                exact_matches.append(action)
            # Check if it's a partial match (contains search text)
            elif text.lower() in action['name'].lower() or (action['tooltip'] and text.lower() in action['tooltip'].lower()):
                partial_matches.append(action)
                
        # Add exact matches first, then partial matches
        for action in exact_matches + partial_matches:
            item = QListWidgetItem(action['name'])
            item.setIcon(self.get_icon(action['icon']))
            # Add a tooltip showing the detailed information
            item.setToolTip(action['tooltip'] if action['tooltip'] else action['name'])
            # Store the action data with the item
            item.setData(Qt.UserRole, action)
            self.search_results.addItem(item)
            matched_count += 1
            
            # Limit to 10 results for performance
            if matched_count >= 10:
                break
        
        # Show results if we have any
        if self.search_results.count() > 0:
            # Position the popup below the search box
            global_search_pos = self.global_search.mapToGlobal(self.global_search.rect().bottomLeft())
            self.search_results.setFixedWidth(self.global_search.width() + 150)
            self.search_results.setMaximumHeight(300)
            self.search_results.move(global_search_pos.x(), global_search_pos.y() + 5)
            self.search_results.show()
            self.search_results.setCurrentRow(0)  # Select first item
        else:
            no_results_item = QListWidgetItem("No results found")
            no_results_item.setFlags(Qt.NoItemFlags)  # Make it non-selectable
            no_results_item.setForeground(QColor("#B0BEC5"))  # Gray color
            self.search_results.addItem(no_results_item)
            
            global_search_pos = self.global_search.mapToGlobal(self.global_search.rect().bottomLeft())
            self.search_results.setFixedWidth(self.global_search.width() + 100)
            self.search_results.setMaximumHeight(50)
            self.search_results.move(global_search_pos.x(), global_search_pos.y() + 5)
            self.search_results.show()
            
    def open_search_result(self, item):
        """Open the selected search result."""
        action_data = item.data(Qt.UserRole)
        if action_data:
            handler = action_data['handler']
            view_class = action_data['view_class']
            
            # Close the search results popup
            self.search_results.hide()
            self.global_search.clear()
            
            # Execute the action
            if view_class:
                handler(view_class, action_data['name'])
            else:
                handler()
                
    def filter_sidebar(self, text):
        """Filter the sidebar buttons based on the search text."""
        if not text:
            # Show all categories and buttons if no search text
            for category, widgets in self.category_widgets.items():
                widgets['container'].setVisible(True)
                for button, button_name in widgets['buttons']:
                    button.setVisible(True)
            return
        
        # Hide all items initially
        for category, widgets in self.category_widgets.items():
            # Hide all buttons by default
            has_visible_buttons = False
            
            for button, button_name in widgets['buttons']:
                if text.lower() in button_name.lower():
                    button.setVisible(True)
                    has_visible_buttons = True
                else:
                    button.setVisible(False)
            
            # Show/hide category based on whether it has visible buttons
            widgets['container'].setVisible(has_visible_buttons)
            
    def toggle_category(self, category, is_visible):
        """Toggle the visibility of buttons in a category."""
        for button, _ in self.category_widgets[category]['buttons']:
            button.setVisible(is_visible)

    def eventFilter(self, source, event):
        """Handle key press events for search functionality."""
        if source is self.global_search and event.type() == event.KeyPress:
            if event.key() == Qt.Key_Down:
                # Move selection down in dropdown
                if self.search_results.isVisible():
                    current_row = self.search_results.currentRow()
                    if current_row < self.search_results.count() - 1:
                        self.search_results.setCurrentRow(current_row + 1)
                    return True
            elif event.key() == Qt.Key_Up:
                # Move selection up in dropdown
                if self.search_results.isVisible():
                    current_row = self.search_results.currentRow()
                    if current_row > 0:
                        self.search_results.setCurrentRow(current_row - 1)
                    return True
            elif event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
                # Select current item in dropdown
                if self.search_results.isVisible() and self.search_results.currentItem():
                    self.open_search_result(self.search_results.currentItem())
                    return True
            elif event.key() == Qt.Key_Escape:
                # Hide dropdown
                if self.search_results.isVisible():
                    self.search_results.hide()
                    return True
        
        # Let other event filters handle the event if not processed here
        return super().eventFilter(source, event)

    def on_tab_changed(self, index):
        """Handle tab change events."""
        if index >= 0:
            current_widget = self.tab_widget.widget(index)
            if current_widget:
                tab_title = self.tab_widget.tabText(index)
                self.status_bar.showMessage(f"Switched to {tab_title}", 2000)
                safe_title = (tab_title or "").encode("ascii", errors="backslashreplace").decode("ascii")
                logger.info(f"Tab changed to: {safe_title}")
                
                # Update sidebar button states
                self.update_active_sidebar_button(tab_title)

    def update_active_sidebar_button(self, tab_title):
        """Update the active state of sidebar buttons based on the current tab."""
        # First, uncheck all sidebar buttons
        for button_name, button in self.sidebar_buttons.items():
            if hasattr(button, 'setChecked'):
                button.setChecked(False)
        
        # Find and check the button that corresponds to the current tab
        for button_name, button in self.sidebar_buttons.items():
            if hasattr(button, 'setChecked'):
                # Check if the button text matches the tab title
                if button.text() == tab_title:
                    button.setChecked(True)
                    break


if __name__ == "__main__":
    MainWindow.run_app()


