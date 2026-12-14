import os
import sys
from pathlib import Path

# Permite executar tanto via `python backend/app.py` quanto `python -m backend.app`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, send_from_directory, jsonify, redirect
from flask_cors import CORS
from backend.config import Config
from backend.database import init_db
from backend.routes.public_routes import public_bp
from backend.routes.admin_routes import admin_bp
from backend.services.scheduler import start_scheduler


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["SECRET_KEY"] = Config.SECRET_KEY

    CORS(app, resources={r"/api/*": {"origins": "*"}})

    init_db()

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    # Site público (Home)
    @app.get("/")
    def serve_index():
        return send_from_directory(PROJECT_ROOT, "index.html")

    # Rotas limpas do Backoffice (isoladas da vitrine das clientes)
    @app.get("/admin")
    @app.get("/admin/")
    def serve_admin():
        return send_from_directory(PROJECT_ROOT / "pages", "admin.html")

    @app.get("/admin/login")
    @app.get("/admin/login/")
    def serve_admin_login():
        return send_from_directory(PROJECT_ROOT / "pages", "login.html")

    # Canonicaliza acessos antigos /pages/admin.html e /pages/login.html
    @app.get("/pages/admin.html")
    def redirect_legacy_admin():
        return redirect("/admin", code=302)

    @app.get("/pages/login.html")
    def redirect_legacy_login():
        return redirect("/admin/login", code=302)

    # Serve os demais arquivos estáticos do front-end
    @app.get("/<path:filename>")
    def serve_static_files(filename: str):
        blocked_prefixes = ("backend/", ".env", "requirements.txt", "Dockerfile")
        if filename.startswith(blocked_prefixes) or ".." in filename:
            return jsonify({"erro": "Acesso negado."}), 403
        target = PROJECT_ROOT / filename
        if target.is_file():
            return send_from_directory(PROJECT_ROOT, filename)
        return jsonify({"erro": "Arquivo não encontrado."}), 404

    # Inicia scheduler evitando duplicidade no reloader do Flask em modo debug
    if Config.ENABLE_SCHEDULER:
        if not Config.FLASK_DEBUG or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
            start_scheduler()

    return app


app = create_app()

if __name__ == "__main__":
    print(f"🚀 Alu Beauty rodando em {Config.BASE_URL}")
    print(f"🔐 Painel Admin: {Config.BASE_URL}/admin")
    print(f"🔑 Login Admin:  {Config.BASE_URL}/admin/login")
    print(f"📧 Provedor de e-mail ativo: {Config.EMAIL_PROVIDER}")
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.FLASK_DEBUG)
