# utils/helpers.py
import re


def format_currency(value: float) -> str:
    """
    Formats a float value into a currency string.

    :param value: The numeric value to format.
    :return: Formatted currency string.
    """
    return f"RS {value:,.2f}"

def sanitize_filename(filename):
    """
    Sanitize the filename by removing invalid characters.

    :param filename: The original filename.
    :return: A sanitized filename safe for use.
    """
    return re.sub(r'[^a-zA-Z0-9_\-\.]', '_', filename)


