# src/utils/logger.py

import logging
import os

def setup_logging():
    """
    Configures the logging system with both file and console handlers.
    Creates a log directory if it doesn't exist.
    """
    log_directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'logs')
    os.makedirs(log_directory, exist_ok=True)
    log_file = os.path.join(log_directory, 'app.log')

    # Configure the root logger
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.FileHandler(log_file),  # File handler
            logging.StreamHandler()        # Console handler
        ]
    )

    # Add an extra handler for critical errors to only log to the console
    console = logging.StreamHandler()
    console.setLevel(logging.ERROR)
    formatter = logging.Formatter('%(levelname)s - %(message)s')
    console.setFormatter(formatter)
    logging.getLogger('').addHandler(console)

def get_logger(name: str) -> logging.Logger:
    """
    Returns a configured logger with the given name.
    
    :param name: The name of the logger, typically `__name__`.
    :return: A configured logger instance.
    """
    return logging.getLogger(name)


