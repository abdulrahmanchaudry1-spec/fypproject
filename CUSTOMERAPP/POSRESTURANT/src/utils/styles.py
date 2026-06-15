# utils/styles.py

def load_stylesheet(filepath: str):
    """
    Loads a stylesheet from the given file path.

    :param filepath: Path to the .qss stylesheet file.
    :return: Stylesheet as a string.
    """
    try:
        with open(filepath, "r") as f:
            return f.read()
    except FileNotFoundError:
        print(f"Stylesheet file '{filepath}' not found.")
        return ""


