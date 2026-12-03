"""Entry point: `flask run` / gunicorn `microblog:app`."""

from app import create_app

app = create_app()
