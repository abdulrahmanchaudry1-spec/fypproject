# utils/validators.py

def is_valid_email(email: str) -> bool:
    """
    Validates if the provided string is a valid email address.

    :param email: The email address to validate.
    :return: True if valid, False otherwise.
    """
    import re
    regex = r'^\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    return re.match(regex, email) is not None


