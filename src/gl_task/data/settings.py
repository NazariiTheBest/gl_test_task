import json
import os

FILE = "storage/settings.json"

DEFAULT = {
    "user_name": "",
    "user_info": "",
    "bot_name": "Stepan",
    "bot_role": "Personal Assistant",
    "instructions": "Be friendly and helpful.",
}


def load_settings():
    if not os.path.exists(FILE):
        return dict(DEFAULT)
    with open(FILE, encoding="utf-8") as f:
        # DEFAULT goes first, so a missing setting still has a value
        return {**DEFAULT, **json.load(f)}


def save_settings(settings):
    os.makedirs("storage", exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
