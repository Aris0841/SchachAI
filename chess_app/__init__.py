import secrets

from flask import Flask, jsonify, request, session
from werkzeug.exceptions import HTTPException

from .database import init_db


class Problem(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status


def create_app(options=None):
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object("config")
    app.config.update(options or {})
    init_db(app)
    from .momo import Momo
    app.extensions["momo"] = Momo(app.config.get("MOMO_ROOT"))

    from .routes import api
    from .profiles import profiles
    app.register_blueprint(api)
    app.register_blueprint(profiles)

    @app.before_request
    def identify():
        if request.method in ("POST", "DELETE", "PATCH"):
            if request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/"):
                raise Problem("Fremde Herkunft der Anfrage.", 403)
        if "owner" not in session and not request.path.startswith("/static/"):
            session["owner"] = secrets.token_hex(24)
            session.permanent = True

    @app.after_request
    def no_cache(response):
        if request.path.startswith("/api/"):
            response.cache_control.no_store = True
        return response

    @app.errorhandler(Problem)
    def invalid(error):
        return jsonify(error=error.message), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        message = {400: "Ungültige Anfrage.", 404: "Nicht gefunden.",
                   405: "Methode nicht erlaubt.", 413: "Upload zu groß (maximal 2 MiB).",
                   415: "JSON erwartet.", 500: "Interner Serverfehler."}
        return jsonify(error=message.get(error.code, error.name)), error.code

    return app
