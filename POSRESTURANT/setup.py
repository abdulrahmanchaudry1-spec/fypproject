from PyInstaller.__main__ import run
import os
from PyInstaller.utils.hooks import collect_data_files

# Define the project directory and subdirectories
# IMPORTANT: use the directory where this setup.py lives (not the shell's CWD),
# otherwise PyInstaller can accidentally bundle a different copy of the project.
project_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(project_dir, "src")

# Hidden imports to handle missing modules 
hidden_imports = [
    # General Libraries and Submodules
    'Flask',  # Flask framework
    'flask.sessions',
    'Flask-SQLAlchemy',  # Flask-SQLAlchemy extension
    'Flask-Login',  # Flask-Login extension
    'Flask-SocketIO',  # Flask-SocketIO extension
    'Flask-WTF', 
    'soketio',  # Socket.IO library
    'engineio',  # Engine.IO library
    'Werkzeug',  # Werkzeug library
    'Jinja2',  # Jinja2 templating engine
    'Flask-CORS',  # Flask-CORS extension
    'Flask-Migrate',  # Flask-Migrate extension
    'flask_login',  # Flask-Login module
    'passlib.handlers.bcrypt',  # For bcrypt password handling
    'encodings.idna',  # Encoding module
    'idna.idnadata',  # IDNA data module
    'pymysql',  # PyMySQL module
    'pymysql.converters',  # PyMySQL converters
    'pymysql.err',  # PyMySQL error handling
    'pymysql.constants.ER',  # PyMySQL constants
    'pymysql.constants.FLAG',  # PyMySQL constants
    'pymysql.constants.FIELD_TYPE',  # PyMySQL field types
    'sqlalchemy.dialects.mysql',  # SQLAlchemy MySQL dialect
    'googletrans',
    # PyQt5 Submodules
    'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtPrintSupport', 'PyQt5.QtSvg',

    # ReportLab Submodules
    'reportlab', 'reportlab.lib', 'reportlab.lib.pagesizes', 'reportlab.lib.colors',
    'reportlab.pdfgen', 'reportlab.pdfbase', 'reportlab.pdfbase.ttfonts', 'reportlab.pdfbase.cidfonts',
    'reportlab.pdfbase.ttfonts', 'reportlab.rl_config',  # Handle all core ReportLab modules

    # Other required libraries
    'pandas', 'numpy', 'Levenshtein', 'RapidFuzz', 'pycparser', 'cryptography',
    # Socket.IO / Engine.IO (used by Flask-SocketIO)
    'flask_socketio', 'socketio', 'socketio.client', 'socketio.server', 'socketio.asyncio_client', 'socketio.asyncio_server',
    'engineio', 'engineio.async_drivers',
    'python-Levenshtein', 'python-barcode', 'pdfminer.six', 'pdfplumber', 'pyqtgraph',
    'python-dateutil', 'tzdata', 'six', 'pytz', 'barcode', 'setuptools',
    'cffi', 'greenlet', 'pymysql', 'PyMySQL', 'sqlalchemy', 'typing_extensions',

    # Email.mime to ensure it's bundled
    'email.mime', 'email.mime.multipart', 'email.mime.text',

    # Internal modules and views
    'src.views', 'src.views.main_window', 'src.views.register_view', 'src.views.category_view','src.views.sync_inventory_to_web',
    'src.views.customer_view', 'src.views.dashboard', 'src.views.barcode_generator_view', 
    'src.views.login_form', 'src.views.sales_view', 'src.views.supplier_view', 'src.views.stock_management_view',
    'src.controllers', 'src.controllers.customer_controller', 'src.controllers.vendor_controller',    'src.views.styles',  # Ensure styles module is recognized

    'src.controllers.sales_controller', 'src.controllers.purchase_controller', 'src.controllers.report_controller',
    'src.controllers.dashboard_controller', 'src.controllers.expense_controller',
    'src.models', 'src.models.session_manager', 'src.models.user_model', 'src.utils', 'src.utils.logger',
    'src.utils.helpers', 'src.utils.signals', 'src.utils.constants', 'src.utils.exceptions',
    'src.utils.chart_generator', 'src.utils.database', 'src.utils.validators',
    'altgraph',
    'appdirs',
    'argcomplete',
    'attrs',
    'barcode',
    'bcrypt',
    'beautifulsoup4',
    'blinker',
    'bottle',
    'certifi',
    'cffi',
    'chardet',
    'charset_normalizer',
    'cryptography',
    'cycler',
    'Cython',
    'docutils',
    'greenlet',
    'idna',
    'imgkit',
    'itsdangerous',
    'Jinja2',
    'kiwisolver',
    'Levenshtein',
    'matplotlib',
    'numpy',
    'opencv-python',
    'openpyxl',
    'pandas',
    'passlib',
    'pdfminer.six',
    'pdfplumber',
    'pillow',
    'pymysql',
    'pypdfium2',
    'PyQt5',
    'pyqtgraph',
    'qrcode',
    'reportlab',
    'sqlalchemy',
    'typing_extensions',
    'PyQt5.QtWidgets',
    'PyQt5.QtCore',
    'PyQt5.QtGui',
    'PyQt5.QtPrintSupport',  # Include missing module explicitly
    'PyQt5.QtSql',
    'passlib.handlers.bcrypt'
]

# Collect data files from 'escpos' package (if you're using escpos for printing)
escpos_datas = collect_data_files('escpos')

# Function to collect data files recursively (assets only)
def recursive_datas(src, dest):
    data = []
    for root, dirs, files in os.walk(src):
        # Skip Python cache folders
        if "__pycache__" in root:
            continue
        for file in files:
            # Never bundle python bytecode/source as "data" (avoids old code overriding)
            low = (file or "").lower()
            if low.endswith((".py", ".pyc", ".pyo")):
                continue
            filepath = os.path.join(root, file)
            relative_path = os.path.relpath(filepath, src)
            data.append((filepath, os.path.join(dest, os.path.dirname(relative_path))))
    return data

# Initialize the datas list
datas = []

# Explicitly include 'styles.py' as a data file to be bundled with the executable
 # Ensure it is included as a module

# Include all resource files from specific directories
datas += recursive_datas(os.path.join(src_dir, 'resources'), 'resources')
datas += recursive_datas(os.path.join(src_dir, 'views', 'pics'), 'views/pics')
datas += recursive_datas(os.path.join(src_dir, 'views', 'icons'), 'views/icons')

# Include entire 'backups', 'barcodes', 'receipts', and 'reports' directories
datas += recursive_datas(os.path.join(project_dir, 'backups'), 'backups')
datas += recursive_datas(os.path.join(project_dir, 'barcodes'), 'barcodes')
datas += recursive_datas(os.path.join(project_dir, 'receipts'), 'receipts')
datas += recursive_datas(os.path.join(project_dir, 'reports'), 'reports')

# Add escpos data files
datas += escpos_datas

# Ensure the icon file is included
icon_file = os.path.join(src_dir, 'views', 'pics', 'ur.ico')
datas.append((icon_file, 'views/pics'))

# NOTE:
# Do NOT add `src/controllers`, `src/models`, `src/utils`, `src/views` as datas.
# Those are Python modules and PyInstaller will collect them as code automatically.
# Adding them as data can cause the EXE to load an older copy (especially from __pycache__).

# Build arguments for PyInstaller
args = [
    '--onefile',  # Single executable
    '--name=POS_System',  # Name of the executable
    '--icon={}'.format(icon_file),  # Icon for the executable
    '--windowed',  # Ensures the app runs without a console window (ideal for GUI apps)
    '--clean',  # Clean PyInstaller cache/build for consistent rebuilds
    f'--paths={src_dir}',  # Ensure imports like `from views...` resolve to `src/`
]

# Add all collected data files
for src, dest in datas:
    args.append(f'--add-data={src};{dest}')  # Windows path separator

# Add hidden imports and other paths
for hidden in hidden_imports:
    args.append('--hidden-import={}'.format(hidden))

# Ensure we're passing the entry point script, e.g., 'src/main.py'
args.append('src/main.py')

# Run PyInstaller with the arguments
run(args)
