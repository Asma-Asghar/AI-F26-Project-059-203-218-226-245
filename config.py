"""Application configuration and local data locations."""

from pathlib import Path

APP_NAME = "FindMate"
ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
IMAGE_DIR = DATA_DIR / "images"
LOST_FILE = DATA_DIR / "lost_reports.csv"
FOUND_FILE = DATA_DIR / "found_reports.csv"
MATCH_FILE = DATA_DIR / "match_history.csv"
SETTINGS_FILE = DATA_DIR / "settings.json"

REPORT_FIELDS = (
    "id",
    "name",
    "category",
    "description",
    "color",
    "location",
    "date",
    "contact",
    "image",
    "status",
    "created_at",
    "updated_at",
)
MATCH_FIELDS = (
    "id",
    "lost_id",
    "found_id",
    "score",
    "factors",
    "status",
    "created_at",
    "updated_at",
)

DEFAULT_SETTINGS = {
    "theme": "light",
    "threshold": 45,
    "sample_data_seeded": False,
}

SCORE_WEIGHTS = {
    "name": 0.25,
    "description": 0.25,
    "category": 0.20,
    "location": 0.15,
    "color": 0.10,
    "date": 0.05,
}

CATEGORIES = [
    "Accessories",
    "Bags",
    "Books & Stationery",
    "Clothing",
    "Electronics",
    "ID & Cards",
    "Keys",
    "Other",
    "Water Bottles",
    "Wallets",
]
