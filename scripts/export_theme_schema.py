"""Export the shared Bio theme JSON Schema.

``app/themes.py`` is the single definition of a theme. The web editor
validates against the same document, so the schema is exported rather than
hand-copied. Run ``uv run poe theme-schema`` after changing a preset or a
token; ``tests/test_bio_themes.py`` fails when the committed file is stale.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.themes import theme_json_schema

TARGET = Path(__file__).resolve().parents[1] / "schemas/bio-theme.schema.json"


def main() -> None:
    TARGET.write_text(
        json.dumps(theme_json_schema(), indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
