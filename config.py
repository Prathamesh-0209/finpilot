import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "development-only-secret")
    BREVO_API_KEY = os.environ.get("BREVO_API_KEY")
    MAIL_SENDER_EMAIL = os.environ.get("MAIL_SENDER_EMAIL")
    MAIL_SENDER_NAME = os.environ.get("MAIL_SENDER_NAME", "FinPilot")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/finance_time_manager"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
