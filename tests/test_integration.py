import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

from llm_sniff.addon import LLMSniffAddon


def _make_flow(host: str, request_body: dict, response_body: str, content_type: str = "application/json"):
    flow = MagicMock()
    flow.id = "test-flow-id"
    flow.request = MagicMock()
    flow.request.pretty_host = host
    flow.request.pretty_url = f"https://{host}/v1/messages"
    flow.request.method = "POST"
    flow.request.path = "/v1/messages"
    flow.request.content = json.dumps(request_body).encode()
    flow.request.headers = {"content-type": "application/json", "x-api-key": "sk-ant-secret123"}
    flow.request.timestamp_start = 1000.0
    flow.response = MagicMock()
    flow.response.status_code = 200
    flow.response.content = response_body.encode()
    flow.response.headers = {"content-type": content_type}
    flow.response.timestamp_end = 1003.5
    return flow


def test_anthropic_non_streaming():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir)

        req_body = {
            "model": "claude-sonnet-4-6-20250514",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False,
        }
        resp_body = json.dumps({
            "id": "msg_test",
            "model": "claude-sonnet-4-6-20250514",
            "content": [{"type": "text", "text": "Hello!"}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 10, "output_tokens": 5},
        })

        flow = _make_flow("api.anthropic.com", req_body, resp_body)
        addon.request(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        assert len(files) == 1
        record = json.loads(files[0].read_text().strip())
        assert record["api_provider"] == "anthropic"
        assert record["status_code"] == 200
        assert record["request"]["headers"]["x-api-key"] == "sk-ant-***"
        assert record["response"]["body"]["content"][0]["text"] == "Hello!"
        assert record["metadata"]["input_tokens"] == 10
        assert record["duration_ms"] == 3500


def test_openai_non_streaming():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir)

        req_body = {
            "model": "gpt-4o",
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False,
        }
        resp_body = json.dumps({
            "id": "chatcmpl-test",
            "model": "gpt-4o",
            "choices": [{"message": {"role": "assistant", "content": "Hello!"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11},
        })

        flow = _make_flow("api.openai.com", req_body, resp_body)
        flow.request.path = "/v1/chat/completions"
        addon.request(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        assert len(files) == 1
        record = json.loads(files[0].read_text().strip())
        assert record["api_provider"] == "openai"
        assert record["response"]["body"]["choices"][0]["message"]["content"] == "Hello!"


def test_anthropic_sse_streaming():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir)

        req_body = {
            "model": "claude-sonnet-4-6-20250514",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": True,
        }
        sse_body = (
            "event: message_start\n"
            'data: {"type":"message_start","message":{"id":"msg_sse","model":"claude-sonnet-4-6-20250514","usage":{"input_tokens":10}}}\n\n'
            "event: content_block_start\n"
            'data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}\n\n'
            "event: content_block_delta\n"
            'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello!"}}\n\n'
            "event: content_block_stop\n"
            'data: {"type":"content_block_stop","index":0}\n\n'
            "event: message_delta\n"
            'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":5}}\n\n'
            "event: message_stop\n"
            'data: {"type":"message_stop"}\n\n'
        )

        flow = _make_flow("api.anthropic.com", req_body, sse_body, content_type="text/event-stream")
        addon.request(flow)
        addon.responseheaders(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        record = json.loads(files[0].read_text().strip())
        assert record["response"]["body"]["content"][0]["text"] == "Hello!"
        assert record["response"]["body"]["stop_reason"] == "end_turn"
        assert record["response"]["stream_events"] is None


def test_anthropic_sse_streaming_with_events():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir, save_stream_events=True)

        req_body = {
            "model": "claude-sonnet-4-6-20250514",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": True,
        }
        sse_body = (
            "event: message_start\n"
            'data: {"type":"message_start","message":{"id":"msg_sse","model":"claude-sonnet-4-6-20250514","usage":{"input_tokens":10}}}\n\n'
            "event: content_block_start\n"
            'data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}\n\n'
            "event: content_block_delta\n"
            'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello!"}}\n\n'
            "event: content_block_stop\n"
            'data: {"type":"content_block_stop","index":0}\n\n'
            "event: message_delta\n"
            'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":5}}\n\n'
            "event: message_stop\n"
            'data: {"type":"message_stop"}\n\n'
        )

        flow = _make_flow("api.anthropic.com", req_body, sse_body, content_type="text/event-stream")
        addon.request(flow)
        addon.responseheaders(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        record = json.loads(files[0].read_text().strip())
        assert record["response"]["body"]["content"][0]["text"] == "Hello!"
        assert record["response"]["body"]["stop_reason"] == "end_turn"
        assert len(record["response"]["stream_events"]) == 6


def test_third_party_openai_compatible():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir)

        req_body = {
            "model": "MiniMax-Text-01",
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False,
        }
        resp_body = json.dumps({
            "id": "cmpl-test",
            "model": "MiniMax-Text-01",
            "choices": [{"message": {"role": "assistant", "content": "Hello!"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11},
        })

        flow = _make_flow("api.minimaxi.com", req_body, resp_body)
        flow.request.path = "/v1/chat/completions"
        addon.request(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        record = json.loads(files[0].read_text().strip())
        assert record["api_provider"] == "openai"
        assert record["response"]["body"]["choices"][0]["message"]["content"] == "Hello!"


def test_non_llm_traffic_ignored():
    with tempfile.TemporaryDirectory() as tmpdir:
        addon = LLMSniffAddon(output_dir=tmpdir)

        flow = _make_flow("example.com", {}, "{}")
        flow.request.path = "/api/data"
        flow.request.pretty_url = "https://example.com/api/data"
        addon.request(flow)
        addon.response(flow)
        addon.done()

        files = list(Path(tmpdir).glob("capture_*.jsonl"))
        assert all(f.stat().st_size == 0 for f in files)
