"""Entry point: `python run.py` starts the development server on http://127.0.0.1:5000."""
from src.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=app.config.get("DEBUG", False))
