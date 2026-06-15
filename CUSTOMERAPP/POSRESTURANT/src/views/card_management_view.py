from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QDialog, QFormLayout, QLabel,
    QLineEdit, QComboBox, QMessageBox, QDialogButtonBox, QDateEdit, QHeaderView, QTextEdit, QCompleter, QSizePolicy,
    QTabWidget, QScrollArea, QFrame, QGridLayout, QCheckBox, QSpinBox, QDoubleSpinBox
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont, QIcon, QColor
from models import CardOrder, CardVendor, Customer
from functools import partial


class CardManagementView(QWidget):
    def __init__(self, session=None, main_window=None):
        super().__init__()
        if session is not None:
            self.session = session
        
        self.main_window = main_window
        self.init_ui()
        self.load_orders()

    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # --- Main Section Header ---
        title_label = QLabel("Business Card Order Management")
        title_label.setFont(QFont("Segoe UI", 28, QFont.Bold))
        title_label.setStyleSheet("color: #22304a; margin: 18px 0 8px 0; letter-spacing: 0.5px;")
        layout.addWidget(title_label)
        # --- FILTERS AND ACTION BUTTONS ROW ---
        filter_card = QFrame()
        filter_card.setStyleSheet("""
            QFrame {
                background: #f4f6fa;
                border: 1.5px solid #e0e4ea;
                border-radius: 16px;
                margin-top: 8px;
                margin-bottom: 18px;
                padding: 18px 24px 14px 24px;
            }
        """)
        filter_action_row = QHBoxLayout(filter_card)
        filter_action_row.setSpacing(18)
        filter_action_row.setContentsMargins(0, 0, 0, 0)
        # New Order, Add Vendor, and View Vendors buttons (left side)
        add_order_btn = QPushButton(QIcon.fromTheme("list-add"), "New Order")
        add_order_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3b82f6, stop:1 #6366f1);
                color: white;
                border: none;
                padding: 6px 16px;
                border-radius: 7px;
                font-weight: 700;
                font-size: 13px;
                letter-spacing: 0.5px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5);
            }
        """)
        add_order_btn.clicked.connect(self.open_add_order_dialog)
        add_vendor_btn = QPushButton(QIcon.fromTheme("user-new"), "Add Vendor")
        add_vendor_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f093fb, stop:1 #f5576c);
                color: white;
                border: none;
                padding: 6px 14px;
                border-radius: 7px;
                font-weight: 700;
                font-size: 13px;
                letter-spacing: 0.5px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e085e8, stop:1 #e54b5f);
            }
        """)
        add_vendor_btn.clicked.connect(self.open_add_vendor_dialog)
        view_vendors_btn = QPushButton(QIcon.fromTheme("view-list-details"), "View Vendors")
        view_vendors_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f093fb, stop:1 #f5576c);
                color: white;
                border: none;
                padding: 6px 14px;
                border-radius: 7px;
                font-weight: 700;
                font-size: 13px;
                letter-spacing: 0.5px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e085e8, stop:1 #e54b5f);
            }
        """)
        view_vendors_btn.clicked.connect(self.open_view_vendors_dialog)
        filter_action_row.addWidget(add_order_btn)
        filter_action_row.addWidget(add_vendor_btn)
        filter_action_row.addWidget(view_vendors_btn)
        filter_action_row.addSpacing(28)
        # Filter label and filter buttons (right side)
        filter_label = QLabel("Filter Orders:")
        filter_label.setFont(QFont("Segoe UI", 13, QFont.Bold))
        filter_label.setStyleSheet("color: #22304a; margin-right: 10px;")
        filter_action_row.addWidget(filter_label)
        self.all_btn = QPushButton("All Orders")
        self.pending_btn = QPushButton("Pending")
        self.delivered_btn = QPushButton("Delivered")
        self.payment_pending_btn = QPushButton("Payment Pending")
        for btn in [self.all_btn, self.pending_btn, self.delivered_btn, self.payment_pending_btn]:
            btn.setCheckable(True)
            btn.setMinimumWidth(120)
            btn.setMinimumHeight(28)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setStyleSheet("""
                QPushButton {
                    background: #ffffff;
                    border: 2px solid #e0e4ea;
                    border-radius: 7px;
                    padding: 6px 10px;
                    font-weight: 700;
                    font-size: 12px;
                    color: #22304a;
                }
                QPushButton:checked {
                    background: #2563eb;
                    border-color: #2563eb;
                    color: white;
                }
                QPushButton:hover {
                    border-color: #3b82f6;
                    background: #e3eafe;
                }
            """)
            filter_action_row.addWidget(btn, stretch=1)
        self.status_filter = 'all'
        self.all_btn.setChecked(True)
        self.all_btn.clicked.connect(lambda: self.set_status_filter('all'))
        self.pending_btn.clicked.connect(lambda: self.set_status_filter('pending'))
        self.delivered_btn.clicked.connect(lambda: self.set_status_filter('delivered'))
        self.payment_pending_btn.clicked.connect(lambda: self.set_status_filter('payment_pending'))
        layout.addWidget(filter_card)
        layout.addSpacing(10)

        # Table
        self.order_table = QTableWidget()
        self.order_table.setColumnCount(12)
        self.order_table.setHorizontalHeaderLabels([
            "ID", "Client", "Vendor", "Order Date", "Design Status", "Client Paid", "Vendor Paid", 
            "Printing Cost", "Profit", "Delivery Status", "Payment Status", "Actions"
        ])
        self.order_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.order_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.order_table.setSelectionMode(QTableWidget.SingleSelection)
        self.order_table.setAlternatingRowColors(True)
        self.order_table.setEditTriggers(QTableWidget.NoEditTriggers)
        # --- Table Styling ---
        self.order_table.setStyleSheet("""
            QTableWidget {
                background: #fafdff;
                border: 1.5px solid #e0e4ea;
                border-radius: 10px;
                gridline-color: #e9ecef;
                font-size: 12px;
            }
            QTableWidget::item {
                padding: 4px;
                border-bottom: 1px solid #f8f9fa;
            }
            QTableWidget::item:selected {
                background: #e3f2fd;
                color: #1976d2;
            }
            QHeaderView::section {
                background: #f4f6fa;
                padding: 6px 4px;
                border: none;
                border-bottom: 2px solid #dee2e6;
                font-weight: bold;
                color: #22304a;
                font-size: 13px;
            }
        """)
        # --- Table with Scroll Area (horizontal and vertical, compact) ---
        self.order_table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        self.order_table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.order_table.setSizeAdjustPolicy(QTableWidget.AdjustToContents)
        # Set compact row height and font
        self.compact_row_height = 40
        compact_font = QFont("Segoe UI", 10)
        self.order_table.setFont(compact_font)
        self.order_table.verticalHeader().setDefaultSectionSize(self.compact_row_height)
        for row in range(self.order_table.rowCount()):
            self.order_table.setRowHeight(row, self.compact_row_height)
        table_scroll = QScrollArea()
        table_scroll.setWidgetResizable(True)
        table_scroll.setStyleSheet("border: none;")
        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.addWidget(self.order_table)
        table_scroll.setWidget(table_container)
        layout.addWidget(table_scroll)
        # --- Refresh Button ---
        refresh_btn = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background: #e0e4ea;
                color: #22304a;
                border: none;
                padding: 10px 32px;
                border-radius: 10px;
                font-weight: 700;
                font-size: 16px;
                margin-top: 10px;
            }
            QPushButton:hover {
                background: #cfd8dc;
            }
        """)
        refresh_btn.clicked.connect(self.load_orders)
        layout.addWidget(refresh_btn, alignment=Qt.AlignRight)

        # Action Buttons
        button_layout = QHBoxLayout()
        edit_button = QPushButton(QIcon.fromTheme("document-edit"), "Edit Order")
        edit_button.setStyleSheet("""
            QPushButton {
                background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: linear-gradient(135deg, #43a3f0 0%, #00e6f0 100%);
            }
        """)
        edit_button.clicked.connect(self.open_edit_order_dialog)
        
        view_button = QPushButton(QIcon.fromTheme("eye"), "View Details")
        view_button.setStyleSheet("""
            QPushButton {
                background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: linear-gradient(135deg, #3cd870 0%, #32e6c3 100%);
            }
        """)
        view_button.clicked.connect(self.open_view_order_dialog)
        
        payment_button = QPushButton(QIcon.fromTheme("credit-card"), "Update Payment")
        payment_button.setStyleSheet("""
            QPushButton {
                background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: linear-gradient(135deg, #f0658a 0%, #fdd030 100%);
            }
        """)
        payment_button.clicked.connect(self.open_payment_dialog)
        
        button_layout.addWidget(edit_button)
        button_layout.addWidget(view_button)
        button_layout.addWidget(payment_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)

    def set_status_filter(self, status):
        self.status_filter = status
        self.all_btn.setChecked(status == 'all')
        self.pending_btn.setChecked(status == 'pending')
        self.delivered_btn.setChecked(status == 'delivered')
        self.payment_pending_btn.setChecked(status == 'payment_pending')
        self.load_orders()

    def load_orders(self):
        self.order_table.setRowCount(0)
        orders = self.session.query(CardOrder).all()
        row_idx = 0
        
        for order in orders:
            # Apply filters
            if self.status_filter == 'pending' and order.delivery_status != 'pending':
                continue
            if self.status_filter == 'delivered' and order.delivery_status != 'delivered':
                continue
            if self.status_filter == 'payment_pending':
                total_due = order.client_advance + order.client_final
                total_paid = order.client_advance + order.client_final  # You may want to track actual received payments
                if total_paid >= total_due:
                    continue
            
            self.order_table.insertRow(row_idx)
            
            # ID
            id_item = QTableWidgetItem(str(order.id))
            id_item.setFont(QFont("Segoe UI", 9, QFont.Bold))
            self.order_table.setItem(row_idx, 0, id_item)
            
            # Client
            client_item = QTableWidgetItem(order.customer.name if order.customer else "")
            self.order_table.setItem(row_idx, 1, client_item)
            
            # Vendor
            vendor_item = QTableWidgetItem(order.vendor.name if order.vendor else "")
            self.order_table.setItem(row_idx, 2, vendor_item)
            
            # Order Date
            date_item = QTableWidgetItem(str(order.order_date))
            self.order_table.setItem(row_idx, 3, date_item)
            
            # Design Status
            design_item = QTableWidgetItem(order.design_status or "pending")
            if order.design_status == "complete":
                design_item.setBackground(QColor("#d4edda"))
            elif order.design_status == "pending":
                design_item.setBackground(QColor("#fff3cd"))
            self.order_table.setItem(row_idx, 4, design_item)
            
            # Client Payment
            client_paid = order.client_advance + order.client_final
            client_item = QTableWidgetItem(f"₹{client_paid:.2f}")
            if client_paid > 0:
                client_item.setBackground(QColor("#d1ecf1"))
            self.order_table.setItem(row_idx, 5, client_item)
            
            # Vendor Payment
            vendor_paid = order.vendor_advance + order.vendor_final
            vendor_item = QTableWidgetItem(f"₹{vendor_paid:.2f}")
            if vendor_paid > 0:
                vendor_item.setBackground(QColor("#d1ecf1"))
            self.order_table.setItem(row_idx, 6, vendor_item)
            
            # Printing Cost
            cost_item = QTableWidgetItem(f"₹{order.printing_cost:.2f}")
            self.order_table.setItem(row_idx, 7, cost_item)
            
            # Profit
            profit_item = QTableWidgetItem(f"₹{order.profit:.2f}")
            if order.profit > 0:
                profit_item.setBackground(QColor("#d4edda"))
                profit_item.setForeground(QColor("#155724"))
            else:
                profit_item.setBackground(QColor("#f8d7da"))
                profit_item.setForeground(QColor("#721c24"))
            self.order_table.setItem(row_idx, 8, profit_item)
            
            # Delivery Status
            delivery_item = QTableWidgetItem(order.delivery_status or "pending")
            if order.delivery_status == "delivered":
                delivery_item.setBackground(QColor("#d4edda"))
            elif order.delivery_status == "pending":
                delivery_item.setBackground(QColor("#fff3cd"))
            self.order_table.setItem(row_idx, 9, delivery_item)
            
            # Payment Status and Pending Amount
            total_due = order.client_advance + order.client_final
            total_paid = order.client_advance + order.client_final  # You may want to track actual received payments
            if total_paid >= total_due:
                payment_status = "Paid"
                payment_item = QTableWidgetItem(payment_status)
                payment_item.setBackground(QColor("#d4edda"))
            else:
                payment_status = "Pending"
                payment_item = QTableWidgetItem(f"Pending (₹{total_due - total_paid:.2f})")
                payment_item.setBackground(QColor("#f8d7da"))
            self.order_table.setItem(row_idx, 10, payment_item)
            
            # Actions (real buttons)
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.setSpacing(4)
            edit_btn = QPushButton("Edit")
            edit_btn.setStyleSheet("padding:1px 4px;font-weight:bold;background:#4facfe;color:white;border-radius:3px;font-size:11px;")
            view_btn = QPushButton("View")
            view_btn.setStyleSheet("padding:1px 4px;font-weight:bold;background:#43e97b;color:white;border-radius:3px;font-size:11px;")
            payment_btn = QPushButton("Payment")
            payment_btn.setStyleSheet("padding:1px 4px;font-weight:bold;background:#fa709a;color:white;border-radius:3px;font-size:11px;")
            # Use functools.partial to pass order_id
            edit_btn.clicked.connect(partial(self.open_edit_order_dialog_for_id, order.id))
            view_btn.clicked.connect(partial(self.open_view_order_dialog_for_id, order.id))
            payment_btn.clicked.connect(partial(self.open_payment_dialog_for_id, order.id))
            action_layout.addWidget(edit_btn)
            action_layout.addWidget(view_btn)
            action_layout.addWidget(payment_btn)
            self.order_table.setCellWidget(row_idx, 11, action_widget)
            
            self.order_table.setRowHeight(row_idx, self.compact_row_height)
            row_idx += 1

    def open_add_vendor_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Card Vendor")
        dialog.setMinimumWidth(400)
        form = QFormLayout(dialog)
        
        name_edit = QLineEdit()
        name_edit.setPlaceholderText("Enter vendor name")
        contact_edit = QLineEdit()
        contact_edit.setPlaceholderText("Enter contact number")
        email_edit = QLineEdit()
        email_edit.setPlaceholderText("Enter email address")
        address_edit = QTextEdit()
        address_edit.setMaximumHeight(80)
        address_edit.setPlaceholderText("Enter vendor address")
        
        form.addRow("Vendor Name:", name_edit)
        form.addRow("Contact:", contact_edit)
        form.addRow("Email:", email_edit)
        form.addRow("Address:", address_edit)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        
        if dialog.exec_() == QDialog.Accepted:
            vendor = CardVendor(
                name=name_edit.text(),
                contact=contact_edit.text(),
                email=email_edit.text(),
                address=address_edit.toPlainText()
            )
            self.session.add(vendor)
            self.session.commit()
            QMessageBox.information(self, "Success", "Vendor added successfully!")
            # Refresh vendor dropdowns in open dialogs if needed
            self.load_orders()  # Optionally refresh table if vendor is shown

    def open_add_order_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Card Order")
        dialog.setMinimumWidth(500)
        
        # Create tab widget
        tab_widget = QTabWidget()
        
        # Basic Info Tab
        basic_tab = QWidget()
        basic_layout = QFormLayout(basic_tab)
        
        # Client selection (searchable)
        customer_combo = QComboBox()
        customers = self.session.query(Customer).all()
        customer_map = {c.name: c for c in customers}
        customer_combo.addItems(customer_map.keys())
        customer_combo.setEditable(True)
        completer = QCompleter(customer_map.keys())
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        customer_combo.setCompleter(completer)
        
        # Vendor selection (always reload latest vendors)
        vendor_combo = QComboBox()
        vendors = self.session.query(CardVendor).all()
        vendor_map = {v.name: v for v in vendors}
        vendor_combo.clear()
        vendor_combo.addItems(["-"] + list(vendor_map.keys()))
        
        # Order date
        order_date_edit = QDateEdit()
        order_date_edit.setCalendarPopup(True)
        order_date_edit.setDate(QDate.currentDate())
        
        # Design status
        design_status_combo = QComboBox()
        design_status_combo.addItems(["pending", "self", "outsourced", "complete"])
        design_by_edit = QLineEdit()
        design_file_edit = QLineEdit()
        
        basic_layout.addRow("Client:", customer_combo)
        basic_layout.addRow("Vendor:", vendor_combo)
        basic_layout.addRow("Order Date:", order_date_edit)
        basic_layout.addRow("Design Status:", design_status_combo)
        basic_layout.addRow("Design By:", design_by_edit)
        basic_layout.addRow("Design File:", design_file_edit)
        
        # Payment Tab
        payment_tab = QWidget()
        payment_layout = QFormLayout(payment_tab)
        
        client_advance_edit = QDoubleSpinBox()
        client_advance_edit.setMaximum(999999.99)
        client_advance_edit.setPrefix("₹")
        
        client_final_edit = QDoubleSpinBox()
        client_final_edit.setMaximum(999999.99)
        client_final_edit.setPrefix("₹")
        
        vendor_advance_edit = QDoubleSpinBox()
        vendor_advance_edit.setMaximum(999999.99)
        vendor_advance_edit.setPrefix("₹")
        
        vendor_final_edit = QDoubleSpinBox()
        vendor_final_edit.setMaximum(999999.99)
        vendor_final_edit.setPrefix("₹")
        
        printing_cost_edit = QDoubleSpinBox()
        printing_cost_edit.setMaximum(999999.99)
        printing_cost_edit.setPrefix("₹")
        
        payment_layout.addRow("Client Advance:", client_advance_edit)
        payment_layout.addRow("Client Final:", client_final_edit)
        payment_layout.addRow("Vendor Advance:", vendor_advance_edit)
        payment_layout.addRow("Vendor Final:", vendor_final_edit)
        payment_layout.addRow("Printing Cost:", printing_cost_edit)
        
        # Delivery Tab
        delivery_tab = QWidget()
        delivery_layout = QFormLayout(delivery_tab)
        
        delivery_status_combo = QComboBox()
        delivery_status_combo.addItems(["pending", "delivered"])
        delivery_date_edit = QDateEdit()
        delivery_date_edit.setCalendarPopup(True)
        delivery_date_edit.setDate(QDate.currentDate())
        notes_edit = QTextEdit()
        notes_edit.setMaximumHeight(80)
        
        delivery_layout.addRow("Delivery Status:", delivery_status_combo)
        delivery_layout.addRow("Delivery Date:", delivery_date_edit)
        delivery_layout.addRow("Notes:", notes_edit)
        
        # Add tabs
        tab_widget.addTab(basic_tab, "Basic Info")
        tab_widget.addTab(payment_tab, "Payment Details")
        tab_widget.addTab(delivery_tab, "Delivery Info")
        
        # Main layout
        main_layout = QVBoxLayout(dialog)
        main_layout.addWidget(tab_widget)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        main_layout.addWidget(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        
        if dialog.exec_() == QDialog.Accepted:
            customer = customer_map[customer_combo.currentText()]
            vendor = vendor_map.get(vendor_combo.currentText())
            if not vendor:
                QMessageBox.warning(self, "Missing Vendor", "Please select or add a vendor before creating the order.")
                return
            
            total_client = client_advance_edit.value() + client_final_edit.value()
            total_vendor = vendor_advance_edit.value() + vendor_final_edit.value()
            total_cost = total_vendor + printing_cost_edit.value()
            profit = total_client - total_cost
            
            order = CardOrder(
                customer_id=customer.id,
                vendor_id=vendor.id if vendor else None,
                order_date=order_date_edit.date().toPyDate(),
                design_status=design_status_combo.currentText(),
                design_by=design_by_edit.text(),
                design_file=design_file_edit.text(),
                client_advance=client_advance_edit.value(),
                client_final=client_final_edit.value(),
                vendor_advance=vendor_advance_edit.value(),
                vendor_final=vendor_final_edit.value(),
                printing_cost=printing_cost_edit.value(),
                delivery_status=delivery_status_combo.currentText(),
                delivery_date=delivery_date_edit.date().toPyDate(),
                profit=profit,
                notes=notes_edit.toPlainText()
            )
            self.session.add(order)
            self.session.commit()
            self.load_orders()
            QMessageBox.information(self, "Success", "Order created successfully!")

    def open_edit_order_dialog(self):
        row = self.order_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select an order to edit.")
            return
        
        order_id = int(self.order_table.item(row, 0).text())
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        
        # Check if order is delivered
        if order.delivery_status == "delivered":
            QMessageBox.warning(self, "Cannot Edit", "Delivered orders cannot be modified.")
            return
        
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Edit Order #{order.id}")
        dialog.setMinimumWidth(500)
        
        # Create tab widget
        tab_widget = QTabWidget()
        
        # Basic Info Tab
        basic_tab = QWidget()
        basic_layout = QFormLayout(basic_tab)
        
        # Client selection (searchable)
        customer_combo = QComboBox()
        customers = self.session.query(Customer).all()
        customer_map = {c.name: c for c in customers}
        customer_combo.addItems(customer_map.keys())
        customer_combo.setEditable(True)
        completer = QCompleter(customer_map.keys())
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        customer_combo.setCompleter(completer)
        customer_combo.setCurrentText(order.customer.name if order.customer else "")
        
        # Vendor selection
        vendor_combo = QComboBox()
        vendors = self.session.query(CardVendor).all()
        vendor_map = {v.name: v for v in vendors}
        vendor_combo.addItems(["-"] + list(vendor_map.keys()))
        vendor_combo.setCurrentText(order.vendor.name if order.vendor else "-")
        
        # Order date
        order_date_edit = QDateEdit()
        order_date_edit.setCalendarPopup(True)
        order_date_edit.setDate(QDate(order.order_date.year, order.order_date.month, order.order_date.day))
        
        # Design status
        design_status_combo = QComboBox()
        design_status_combo.addItems(["pending", "self", "outsourced", "complete"])
        design_status_combo.setCurrentText(order.design_status or "pending")
        design_by_edit = QLineEdit(order.design_by or "")
        design_file_edit = QLineEdit(order.design_file or "")
        
        basic_layout.addRow("Client:", customer_combo)
        basic_layout.addRow("Vendor:", vendor_combo)
        basic_layout.addRow("Order Date:", order_date_edit)
        basic_layout.addRow("Design Status:", design_status_combo)
        basic_layout.addRow("Design By:", design_by_edit)
        basic_layout.addRow("Design File:", design_file_edit)
        
        # Payment Tab
        payment_tab = QWidget()
        payment_layout = QFormLayout(payment_tab)
        
        client_advance_edit = QDoubleSpinBox()
        client_advance_edit.setMaximum(999999.99)
        client_advance_edit.setPrefix("₹")
        client_advance_edit.setValue(order.client_advance)
        
        client_final_edit = QDoubleSpinBox()
        client_final_edit.setMaximum(999999.99)
        client_final_edit.setPrefix("₹")
        client_final_edit.setValue(order.client_final)
        
        vendor_advance_edit = QDoubleSpinBox()
        vendor_advance_edit.setMaximum(999999.99)
        vendor_advance_edit.setPrefix("₹")
        vendor_advance_edit.setValue(order.vendor_advance)
        
        vendor_final_edit = QDoubleSpinBox()
        vendor_final_edit.setMaximum(999999.99)
        vendor_final_edit.setPrefix("₹")
        vendor_final_edit.setValue(order.vendor_final)
        
        printing_cost_edit = QDoubleSpinBox()
        printing_cost_edit.setMaximum(999999.99)
        printing_cost_edit.setPrefix("₹")
        printing_cost_edit.setValue(order.printing_cost)
        
        payment_layout.addRow("Client Advance:", client_advance_edit)
        payment_layout.addRow("Client Final:", client_final_edit)
        payment_layout.addRow("Vendor Advance:", vendor_advance_edit)
        payment_layout.addRow("Vendor Final:", vendor_final_edit)
        payment_layout.addRow("Printing Cost:", printing_cost_edit)
        
        # Delivery Tab
        delivery_tab = QWidget()
        delivery_layout = QFormLayout(delivery_tab)
        
        delivery_status_combo = QComboBox()
        delivery_status_combo.addItems(["pending", "delivered"])
        delivery_status_combo.setCurrentText(order.delivery_status or "pending")
        
        delivery_date_edit = QDateEdit()
        delivery_date_edit.setCalendarPopup(True)
        if order.delivery_date:
            delivery_date_edit.setDate(QDate(order.delivery_date.year, order.delivery_date.month, order.delivery_date.day))
        else:
            delivery_date_edit.setDate(QDate.currentDate())
        
        notes_edit = QTextEdit()
        notes_edit.setMaximumHeight(80)
        notes_edit.setPlainText(order.notes or "")
        
        delivery_layout.addRow("Delivery Status:", delivery_status_combo)
        delivery_layout.addRow("Delivery Date:", delivery_date_edit)
        delivery_layout.addRow("Notes:", notes_edit)
        
        # Add tabs
        tab_widget.addTab(basic_tab, "Basic Info")
        tab_widget.addTab(payment_tab, "Payment Details")
        tab_widget.addTab(delivery_tab, "Delivery Info")
        
        # Main layout
        main_layout = QVBoxLayout(dialog)
        main_layout.addWidget(tab_widget)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        main_layout.addWidget(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        
        if dialog.exec_() == QDialog.Accepted:
            customer = customer_map[customer_combo.currentText()]
            vendor = vendor_map.get(vendor_combo.currentText())
            if not vendor:
                QMessageBox.warning(self, "Missing Vendor", "Please select or add a vendor before saving the order.")
                return
            order.customer_id = customer.id
            order.vendor_id = vendor.id if vendor else None
            order.order_date = order_date_edit.date().toPyDate()
            order.design_status = design_status_combo.currentText()
            order.design_by = design_by_edit.text()
            order.design_file = design_file_edit.text()
            order.client_advance = client_advance_edit.value()
            order.client_final = client_final_edit.value()
            order.vendor_advance = vendor_advance_edit.value()
            order.vendor_final = vendor_final_edit.value()
            order.printing_cost = printing_cost_edit.value()
            order.delivery_status = delivery_status_combo.currentText()
            order.delivery_date = delivery_date_edit.date().toPyDate()
            
            total_client = client_advance_edit.value() + client_final_edit.value()
            total_vendor = vendor_advance_edit.value() + vendor_final_edit.value()
            total_cost = total_vendor + printing_cost_edit.value()
            order.profit = total_client - total_cost
            order.notes = notes_edit.toPlainText()
            
            self.session.commit()
            self.load_orders()
            QMessageBox.information(self, "Success", "Order updated successfully!")

    def open_payment_dialog(self):
        row = self.order_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select an order to update payment.")
            return
        
        order_id = int(self.order_table.item(row, 0).text())
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        
        if order.delivery_status == "delivered":
            QMessageBox.warning(self, "Cannot Edit Payment", "Cannot update payment for a delivered order.")
            return
        
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Update Payment - Order #{order.id}")
        dialog.setMinimumWidth(400)
        form = QFormLayout(dialog)
        
        # Client payment section
        client_label = QLabel("Client Payment")
        client_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        client_label.setStyleSheet("color: #2c3e50; padding: 10px; background: #ecf0f1; border-radius: 5px;")
        form.addRow(client_label)
        
        client_advance_edit = QDoubleSpinBox()
        client_advance_edit.setMaximum(999999.99)
        client_advance_edit.setPrefix("₹")
        client_advance_edit.setValue(order.client_advance)
        
        client_final_edit = QDoubleSpinBox()
        client_final_edit.setMaximum(999999.99)
        client_final_edit.setPrefix("₹")
        client_final_edit.setValue(order.client_final)
        
        form.addRow("Client Advance:", client_advance_edit)
        form.addRow("Client Final:", client_final_edit)
        
        # Vendor payment section
        vendor_label = QLabel("Vendor Payment")
        vendor_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        vendor_label.setStyleSheet("color: #2c3e50; padding: 10px; background: #ecf0f1; border-radius: 5px;")
        form.addRow(vendor_label)
        
        vendor_advance_edit = QDoubleSpinBox()
        vendor_advance_edit.setMaximum(999999.99)
        vendor_advance_edit.setPrefix("₹")
        vendor_advance_edit.setValue(order.vendor_advance)
        
        vendor_final_edit = QDoubleSpinBox()
        vendor_final_edit.setMaximum(999999.99)
        vendor_final_edit.setPrefix("₹")
        vendor_final_edit.setValue(order.vendor_final)
        
        form.addRow("Vendor Advance:", vendor_advance_edit)
        form.addRow("Vendor Final:", vendor_final_edit)
        
        # Payment summary
        summary_label = QLabel("Payment Summary")
        summary_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        summary_label.setStyleSheet("color: #2c3e50; padding: 10px; background: #ecf0f1; border-radius: 5px;")
        form.addRow(summary_label)
        
        total_client_label = QLabel(f"Total Client Payment: ₹{order.client_advance + order.client_final:.2f}")
        total_vendor_label = QLabel(f"Total Vendor Payment: ₹{order.vendor_advance + order.vendor_final:.2f}")
        profit_label = QLabel(f"Current Profit: ₹{order.profit:.2f}")
        
        form.addRow(total_client_label)
        form.addRow(total_vendor_label)
        form.addRow(profit_label)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        
        if dialog.exec_() == QDialog.Accepted:
            order.client_advance = client_advance_edit.value()
            order.client_final = client_final_edit.value()
            order.vendor_advance = vendor_advance_edit.value()
            order.vendor_final = vendor_final_edit.value()
            
            total_client = client_advance_edit.value() + client_final_edit.value()
            total_vendor = vendor_advance_edit.value() + vendor_final_edit.value()
            total_cost = total_vendor + order.printing_cost
            order.profit = total_client - total_cost
            
            self.session.commit()
            self.load_orders()
            QMessageBox.information(self, "Success", "Payment updated successfully!")

    def open_view_order_dialog(self):
        row = self.order_table.currentRow()
        if row == -1:
            QMessageBox.warning(self, "No Selection", "Please select an order to view.")
            return
        
        order_id = int(self.order_table.item(row, 0).text())
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Order Details - #{order.id}")
        dialog.setMinimumWidth(500)
        
        scroll = QScrollArea()
        scroll_widget = QWidget()
        layout = QVBoxLayout(scroll_widget)
        
        # Order Info Section
        info_frame = QFrame()
        info_frame.setStyleSheet("QFrame { border: 2px solid #3498db; border-radius: 8px; padding: 10px; background: #ebf3fd; }")
        info_layout = QFormLayout(info_frame)
        
        info_layout.addRow("Order ID:", QLabel(str(order.id)))
        info_layout.addRow("Client:", QLabel(order.customer.name if order.customer else ""))
        info_layout.addRow("Vendor:", QLabel(order.vendor.name if order.vendor else ""))
        info_layout.addRow("Order Date:", QLabel(str(order.order_date)))
        info_layout.addRow("Design Status:", QLabel(order.design_status or ""))
        info_layout.addRow("Design By:", QLabel(order.design_by or ""))
        info_layout.addRow("Design File:", QLabel(order.design_file or ""))
        
        layout.addWidget(info_frame)
        
        # Payment Section
        payment_frame = QFrame()
        payment_frame.setStyleSheet("QFrame { border: 2px solid #27ae60; border-radius: 8px; padding: 10px; background: #e8f5e8; }")
        payment_layout = QFormLayout(payment_frame)
        
        payment_layout.addRow("Client Advance:", QLabel(f"₹{order.client_advance:.2f}"))
        payment_layout.addRow("Client Final:", QLabel(f"₹{order.client_final:.2f}"))
        payment_layout.addRow("Vendor Advance:", QLabel(f"₹{order.vendor_advance:.2f}"))
        payment_layout.addRow("Vendor Final:", QLabel(f"₹{order.vendor_final:.2f}"))
        payment_layout.addRow("Printing Cost:", QLabel(f"₹{order.printing_cost:.2f}"))
        payment_layout.addRow("Total Profit:", QLabel(f"₹{order.profit:.2f}"))
        
        layout.addWidget(payment_frame)
        
        # Delivery Section
        delivery_frame = QFrame()
        delivery_frame.setStyleSheet("QFrame { border: 2px solid #e74c3c; border-radius: 8px; padding: 10px; background: #fdf2f2; }")
        delivery_layout = QFormLayout(delivery_frame)
        
        delivery_layout.addRow("Delivery Status:", QLabel(order.delivery_status or ""))
        delivery_layout.addRow("Delivery Date:", QLabel(str(order.delivery_date) if order.delivery_date else ""))
        delivery_layout.addRow("Notes:", QLabel(order.notes or ""))
        
        layout.addWidget(delivery_frame)
        
        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        
        main_layout = QVBoxLayout(dialog)
        main_layout.addWidget(scroll)
        
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("""
            QPushButton {
                background: #3498db;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #2980b9;
            }
        """)
        close_btn.clicked.connect(dialog.accept)
        main_layout.addWidget(close_btn)
        
        dialog.exec_() 

    def open_view_vendors_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("All Vendors")
        dialog.setMinimumWidth(600)
        layout = QVBoxLayout(dialog)
        table = QTableWidget()
        vendors = self.session.query(CardVendor).all()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["Name", "Contact", "Email", "Address"])
        table.setRowCount(len(vendors))
        for row, v in enumerate(vendors):
            table.setItem(row, 0, QTableWidgetItem(v.name or ""))
            table.setItem(row, 1, QTableWidgetItem(v.contact or ""))
            table.setItem(row, 2, QTableWidgetItem(v.email or ""))
            table.setItem(row, 3, QTableWidgetItem(v.address or ""))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(table)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec_() 

    def open_edit_order_dialog_for_id(self, order_id):
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        # Select the row in the table for visual feedback
        for row in range(self.order_table.rowCount()):
            if int(self.order_table.item(row, 0).text()) == order_id:
                self.order_table.selectRow(row)
                break
        self.open_edit_order_dialog()

    def open_view_order_dialog_for_id(self, order_id):
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        for row in range(self.order_table.rowCount()):
            if int(self.order_table.item(row, 0).text()) == order_id:
                self.order_table.selectRow(row)
                break
        self.open_view_order_dialog()

    def open_payment_dialog_for_id(self, order_id):
        order = self.session.query(CardOrder).get(order_id)
        if not order:
            QMessageBox.warning(self, "Not Found", "Order not found.")
            return
        for row in range(self.order_table.rowCount()):
            if int(self.order_table.item(row, 0).text()) == order_id:
                self.order_table.selectRow(row)
                break
        self.open_payment_dialog() 


