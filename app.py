from flask import Flask
from dotenv import load_dotenv
import os

from config.config import Config
from routes.auth_routes import auth_bp
from routes.movie_routes import movie_bp
from routes.booking_routes import booking_bp
from routes.admin_routes import admin_bp
from utils.mail_utils import init_mail   

load_dotenv()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-later")

    init_mail(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(movie_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(admin_bp)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
