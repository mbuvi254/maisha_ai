"""Compatibility entry point; the backend entry point is server/run.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "server"))
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=False, port=5001)
