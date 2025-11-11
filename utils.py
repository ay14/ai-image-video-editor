import os

def clean_path(p):
    """Utility to clean up file paths from user input."""
    return p.strip().strip('"').strip("'")