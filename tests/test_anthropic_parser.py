from llm_sniff.parsers.anthropic import (
    is_anthropic_request,
    parse_request,
    parse_response,
    parse_sse_events,
    mask_api_key,
)


def test_is_anthropic_request():
    assert is_anthropic_request("api.anthropic.com")
    assert is_anthropic_request("stats.anthropic.com")
    assert not is_anthropic_request("api.openai.com")


def test_mask_api_key():
    assert mask_api_key("sk-ant-api03-abc123xyz") == "sk-ant-***"
    assert mask_api_key("other-key") == "***"


def test_parse_request_body():
    body = {
        "model": "claude-sonnet-4-6-20250514",
        "max_tokens": 8096,
        "system": "You are helpful",
        "messages": [{"role": "user", "content": "Hello"}],
        "tools": [{"name": "read_file"}],
        "stream": True,
    }
    result = parse_request(body)
    assert result["model"] == "claude-sonnet-4-6-20250514"
    assert result["stream"] is True
    assert len(result["messages"]) == 1


def test_parse_response_body():
    body = {
        "id": "msg_123",
        "type": "message",
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Hello!"},
            {"type": "tool_use", "id": "tu_1", "name": "read_file", "input": {"path": "/tmp"}},
        ],
        "model": "claude-sonnet-4-6-20250514",
        "stop_reason": "tool_use",
        "usage": {"input_tokens": 100, "output_tokens": 50},
    }
    result = parse_response(body)
    assert result["model"] == "claude-sonnet-4-6-20250514"
    assert result["usage"]["input_tokens"] == 100
    assert len(result["content"]) == 2


def test_parse_sse_events():
    raw_sse = (
        "event: message_start\n"
        'data: {"type":"message_start","message":{"id":"msg_1","model":"claude-sonnet-4-6-20250514"}}\n'
        "\n"
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello"}}\n'
        "\n"
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":" world"}}\n'
        "\n"
        "event: message_delta\n"
        'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":15}}\n'
        "\n"
        "event: message_stop\n"
        'data: {"type":"message_stop"}\n'
        "\n"
    )
    events = parse_sse_events(raw_sse)
    assert len(events) == 5
    assert events[0]["event"] == "message_start"
    assert events[1]["data"]["delta"]["text"] == "Hello"

    # Check assembled body from SSE
    body = parse_response(body=None, stream_events=events)
    assert body["content"][0]["text"] == "Hello world"
    assert body["stop_reason"] == "end_turn"
    assert body["usage"]["output_tokens"] == 15
