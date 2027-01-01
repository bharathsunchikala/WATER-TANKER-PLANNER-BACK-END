import json
from pathlib import Path

from app.main import app


def export():
    path = Path("docs/openapi.v1.json")
    path.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export()
