import json

from llm_sniff.parsers.openai import (
    is_openai_request,
    parse_request,
    parse_response,
    parse_sse_events,
)


def test_is_openai_request():
    assert is_openai_request("api.openai.com")
    assert is_openai_request("oai.azure.com")
    assert not is_openai_request("api.anthropic.com")


def test_parse_request_body():
    body = {
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": "Hello"}],
        "tools": [{"type": "function", "function": {"name": "read_file"}}],
        "max_tokens": 4096,
        "stream": True,
    }
    result = parse_request(body)
    assert result["model"] == "gpt-4o"
    assert result["stream"] is True
    assert len(result["messages"]) == 1


def test_parse_response_body():
    body = {
        "id": "chatcmpl-123",
        "model": "gpt-4o",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello!"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    result = parse_response(body)
    assert result["model"] == "gpt-4o"
    assert result["choices"][0]["message"]["content"] == "Hello!"
    assert result["usage"]["total_tokens"] == 15


def test_parse_sse_events():
    chunks = [
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"content": " world"}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
    ]
    raw_sse = ""
    for chunk in chunks:
        raw_sse += f"data: {json.dumps(chunk)}\n\n"
    raw_sse += "data: [DONE]\n\n"

    events = parse_sse_events(raw_sse)
    assert len(events) == 4  # excludes [DONE]

    body = parse_response(body=None, stream_events=events)
    assert body["choices"][0]["message"]["content"] == "Hello world"
    assert body["choices"][0]["finish_reason"] == "stop"
