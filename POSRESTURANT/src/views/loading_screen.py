import os
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar,QApplication
from PyQt5.QtGui import QPixmap, QIcon, QFont
from PyQt5.QtCore import Qt, QTimer

class LoadingScreen(QWidget):
    def __init__(self, message_or_callback="Loading...", timeout=3000, logo_path=os.path.join(os.path.dirname(__file__), 'pics', 'loading_image.jpg')):
        """
        Initialize the Loading Screen.

        :param message_or_callback: Either a message string to display or a callback function to open the next window.
        :param timeout: Time (in milliseconds) to display the screen.
        :param logo_path: Path to the logo image file.
        """
        super().__init__()
        
        # Check if the message_or_callback is a string or callable
        if callable(message_or_callback):
            self.next_window_callback = message_or_callback
            self.message = "Loading..."
        else:
            self.next_window_callback = None
            self.message = message_or_callback
        
        self.timeout = timeout
        self.logo_path = logo_path
        self.init_ui()

    def init_ui(self):
        """Setup UI for the loading screen."""
        self.setWindowTitle("UR Furniture POS")
        self.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), 'pics', 'ur.png')))
        self.setMinimumSize(600, 400)
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setStyleSheet("""
            QWidget {
                background-color: #1976D2;
            }
            QLabel {
                color: white;
                font-family: 'Segoe UI';
            }
        """)

        layout = QVBoxLayout()
        layout.setContentsMargins(30, 30, 30, 30)
        self.setLayout(layout)

        # Display the logo
        logo_label = QLabel()
        if os.path.exists(self.logo_path):
            pixmap = QPixmap(self.logo_path)  # Load the logo image
            pixmap = pixmap.scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)  # Adjust size
            logo_label.setPixmap(pixmap)
        else:
            # Fallback if logo not found
            logo_label.setText("UR Furniture ")
            logo_label.setFont(QFont("Segoe UI", 24, QFont.Bold))
        
        logo_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(logo_label)
        
        # Add message label
        self.message_label = QLabel(self.message)
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setFont(QFont("Segoe UI", 14))
        layout.addWidget(self.message_label)
        
        # Add progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: rgba(255, 255, 255, 0.2);
                height: 6px;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: white;
                border-radius: 3px;
            }
        """)
        layout.addWidget(self.progress_bar)
        
        # Animate progress bar
        self.progress_timer = QTimer(self)
        self.progress_timer.timeout.connect(self.update_progress)
        self.progress_timer.start(30)  # Update every 30ms
        
        # Center the window on the screen
        self.center_on_screen()
        
        # Only start the transition timer if we have a callback
        if self.next_window_callback is not None:
            QTimer.singleShot(self.timeout, self.load_next_window)

    def update_progress(self):
        """Update the progress bar animation."""
        current = self.progress_bar.value()
        if current < 100:
            self.progress_bar.setValue(current + 1)
        else:
            self.progress_timer.stop()
            
            # If no explicit callback was provided, close the screen when progress reaches 100%
            if self.next_window_callback is None:
                self.close()

    def load_next_window(self):
        """Call the callback to load the next window."""
        if self.next_window_callback:
            self.close()
            self.next_window_callback()

    def update_message(self, message):
        """Update the loading message."""
        self.message = message
        self.message_label.setText(message)
        
    def center_on_screen(self):
        """Center the window on the screen."""
        screen_geometry = QApplication.desktop().screenGeometry()
        window_geometry = self.geometry()
        x = (screen_geometry.width() - window_geometry.width()) // 2
        y = (screen_geometry.height() - window_geometry.height()) // 2
        self.move(x, y)

# Example usage
if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication

    def open_main_window():
        print("Main Window Loaded")  # Replace with actual main window loading logic

    app = QApplication(sys.argv)
    
    # Example with callback
    loading_screen = LoadingScreen(open_main_window)
    loading_screen.show()
    
    # Example with just a message
    # loading_screen = LoadingScreen("Processing data...")
    # loading_screen.show()
    
    sys.exit(app.exec_())


