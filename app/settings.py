"""The settings, from the environment. The names are explained in .env.example (SPEC.md, S5 and S6)."""

import os
from pathlib import Path
from dataclasses import dataclass
from datetime import date

FRONTEND = Path(os.environ.get("FRONTEND_DIR") or Path(__file__).resolve().parents[2] / "water tanker planner #frontend")

NAMES = {
    "speech_key": "SARVAM_API_KEY",
    "ai_key": "WATER_TANKER_PLANNER_LLM_KEY",
    "database_url": "DATABASE_URL",
    "site_address": "SITE_ADDRESS",
    "owner_email": "OWNER_EMAIL",
    "whatsapp_key": "WHATSAPP_KEY",
    "whatsapp_key_ends": "WHATSAPP_KEY_ENDS",
    "whatsapp_phone_number_id": "WHATSAPP_PHONE_NUMBER_ID",
    "whatsapp_app_secret": "WHATSAPP_APP_SECRET",
    "whatsapp_verify_token": "WHATSAPP_VERIFY_TOKEN",
    "mail_server": "MAIL_SERVER",
    "mail_user": "MAIL_USER",
    "mail_password": "MAIL_PASSWORD",
    "mail_sender": "MAIL_SENDER",
}


@dataclass(frozen=True, repr=False)  # without repr, so that printing it never shows a secret
class Settings:
    """An empty setting switches that part off."""

    ai_key: str = ""
    speech_key: str = ""
    database_url: str = ""
    site_address: str = ""
    owner_email: str = ""
    whatsapp_key: str = ""
    whatsapp_key_ends: date | None = None
    whatsapp_phone_number_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_verify_token: str = ""
    mail_server: str = ""
    mail_user: str = ""
    mail_password: str = ""
    mail_sender: str = ""

    @property
    def website(self):
        """The address of the website, ready for a link."""
        return self.site_address if "://" in self.site_address else f"https://{self.site_address}"


def from_environment(environment):
    values = {field: environment.get(name, "").strip() for field, name in NAMES.items()}
    ends = values["whatsapp_key_ends"]
    values["whatsapp_key_ends"] = date.fromisoformat(ends) if ends else None
    return Settings(**values)
