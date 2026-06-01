import json
import tempfile
from pathlib import Path

from llm_sniff.output.writer import JsonlWriter


def test_write_record_creates_jsonl_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.jsonl"
        writer = JsonlWriter(path)
        record = {"id": "abc", "api_provider": "anthropic", "method": "POST"}
        writer.write(record)
        writer.close()

        lines = path.read_text().strip().split("\n")
        assert len(lines) == 1
        assert json.loads(lines[0]) == record


def test_write_multiple_records():
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.jsonl"
        writer = JsonlWriter(path)
        writer.write({"id": "1", "value": "a"})
        writer.write({"id": "2", "value": "b"})
        writer.close()

        lines = path.read_text().strip().split("\n")
        assert len(lines) == 2
        assert json.loads(lines[0])["id"] == "1"
        assert json.loads(lines[1])["id"] == "2"


def test_generate_filename():
    name = JsonlWriter.generate_filename()
    assert name.startswith("capture_")
    assert name.endswith(".jsonl")
