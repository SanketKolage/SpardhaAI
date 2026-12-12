"""Compatibility for the existing Render build command; source is now checked in."""
from pathlib import Path
assert Path('app/main.py').is_file() and Path('static/index.html').is_file()
