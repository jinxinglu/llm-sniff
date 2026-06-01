import json
import re


_OPENAI_DOMAINS = re.compile(r".*(?:openai\.com|azure\.com).*$")


def is_openai_request(host: str) -> bool:
    return bool(_OPENAI_DOMAINS.match(host))


def parse_request(body: dict) -> dict:
    return {
        "model": body.get("model"),
        "messages": body.get("messages", []),
        "tools": body.get("tools"),
        "max_tokens": body.get("max_tokens"),
        "stream": body.get("stream", False),
    }


def parse_response(body: dict | None = None, stream_events: list[dict] | None = None) -> dict:
    if body is not None:
        return {
            "id": body.get("id"),
            "model": body.get("model"),
            "choices": body.get("choices", []),
            "usage": body.get("usage", {}),
        }

    if stream_events is None:
        return {}

    assembled = {"choices": [{"index": 0, "message": {"role": "assistant", "content": ""}, "finish_reason": None}], "usage": {}}
    content_parts: list[str] = []
    tool_call_parts: dict[int, list[str]] = {}

    for event in stream_events:
        choices = event.get("choices", [])
        for choice in choices:
            idx = choice.get("index", 0)
            delta = choice.get("delta", {})
            finish_reason = choice.get("finish_reason")

            if "content" in delta and delta["content"] is not None:
                content_parts.append(delta["content"])

            if "tool_calls" in delta and delta["tool_calls"] is not None:
                for tc in delta["tool_calls"]:
                    tc_idx = tc.get("index", 0)
                    fn_delta = tc.get("function", {}).get("arguments", "")
                    tool_call_parts.setdefault(tc_idx, []).append(fn_delta)
                    if "id" in tc:
                        if "tool_calls" not in assembled["choices"][idx]["message"]:
                            assembled["choices"][idx]["message"]["tool_calls"] = []
                        assembled["choices"][idx]["message"]["tool_calls"].append({
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc.get("function", {}).get("name", ""), "arguments": ""},
                        })

            if finish_reason is not None:
                assembled["choices"][idx]["finish_reason"] = finish_reason

        if "model" in event:
            assembled["model"] = event["model"]
        if "usage" in event:
            assembled["usage"] = event["usage"]

    assembled["choices"][0]["message"]["content"] = "".join(content_parts)

    for msg in assembled["choices"]:
        if "tool_calls" in msg["message"]:
            for i, tc in enumerate(msg["message"]["tool_calls"]):
                raw = "".join(tool_call_parts.get(i, []))
                try:
                    tc["function"]["arguments"] = raw
                except Exception:
                    pass

    return assembled


def parse_sse_events(raw_body: str) -> list[dict]:
    events = []
    for block in raw_body.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        for line in block.split("\n"):
            if line.startswith("data: "):
                data_str = line[6:]
                if data_str == "[DONE]":
                    continue
                try:
                    events.append(json.loads(data_str))
                except json.JSONDecodeError:
                    pass
    return events
