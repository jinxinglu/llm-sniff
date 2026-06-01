import json
from datetime import datetime, timezone
from pathlib import Path


class JsonlWriter:
    def __init__(self, path: Path):
        self._path = path
        self._file = open(path, "a", encoding="utf-8")

    def write(self, record: dict) -> None:
        self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()

    @staticmethod
    def generate_filename() -> str:
        now = datetime.now(timezone.utc)
        return f"capture_{now.strftime('%Y%m%d_%H%M%S')}.jsonl"
