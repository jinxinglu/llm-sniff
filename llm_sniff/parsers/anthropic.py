import json
import re


_ANTHROPIC_DOMAINS = re.compile(r".*\.anthropic\.com$")


def is_anthropic_request(host: str) -> bool:
    return bool(_ANTHROPIC_DOMAINS.match(host))


def mask_api_key(key: str) -> str:
    if key.startswith("sk-ant-"):
        return "sk-ant-***"
    return "***"


def parse_request(body: dict) -> dict:
    return {
        "model": body.get("model"),
        "max_tokens": body.get("max_tokens"),
        "system": body.get("system"),
        "messages": body.get("messages", []),
        "tools": body.get("tools"),
        "stream": body.get("stream", False),
    }


def parse_response(body: dict | None = None, stream_events: list[dict] | None = None) -> dict:
    if body is not None:
        return {
            "id": body.get("id"),
            "model": body.get("model"),
            "content": body.get("content", []),
            "stop_reason": body.get("stop_reason"),
            "usage": body.get("usage", {}),
        }

    if stream_events is None:
        return {}

    assembled = {"content": [], "usage": {}}
    text_parts: dict[int, list[str]] = {}
    tool_use_parts: dict[int, list[str]] = {}

    for event in stream_events:
        data = event.get("data", {})
        event_type = event.get("event", "")

        if event_type == "message_start":
            msg = data.get("message", {})
            assembled["id"] = msg.get("id")
            assembled["model"] = msg.get("model")
            assembled["usage"]["input_tokens"] = msg.get("usage", {}).get("input_tokens", 0)

        elif event_type == "content_block_start":
            idx = data.get("index", 0)
            cb = data.get("content_block", {})
            if cb.get("type") == "tool_use":
                tool_use_parts[idx] = []
                assembled["content"].append({
                    "type": "tool_use",
                    "id": cb.get("id"),
                    "name": cb.get("name"),
                    "_index": idx,
                    "_partial_json": True,
                })
            else:
                text_parts[idx] = []

        elif event_type == "content_block_delta":
            idx = data.get("index", 0)
            delta = data.get("delta", {})
            if delta.get("type") == "text_delta":
                text_parts.setdefault(idx, []).append(delta.get("text", ""))
            elif delta.get("type") == "input_json_delta":
                tool_use_parts.setdefault(idx, []).append(delta.get("partial_json", ""))

        elif event_type == "message_delta":
            delta = data.get("delta", {})
            assembled["stop_reason"] = delta.get("stop_reason")
            usage = data.get("usage", {})
            for key in (
                "input_tokens",
                "output_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
            ):
                if key in usage:
                    assembled["usage"][key] = usage[key]

    for idx, parts in sorted(text_parts.items()):
        assembled["content"].insert(idx, {"type": "text", "text": "".join(parts)})

    for block in assembled["content"]:
        if block.get("_partial_json"):
            idx = block.pop("_index")
            block.pop("_partial_json")
            raw = "".join(tool_use_parts.get(idx, []))
            try:
                block["input"] = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                block["input"] = {}

    return assembled


def parse_sse_events(raw_body: str) -> list[dict]:
    events = []
    for block in raw_body.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        event_type = ""
        data_str = ""
        for line in block.split("\n"):
            if line.startswith("event: "):
                event_type = line[7:]
            elif line.startswith("data: "):
                data_str = line[6:]
        if data_str:
            try:
                data = json.loads(data_str)
            except json.JSONDecodeError:
                data = {"raw": data_str}
            events.append({"event": event_type, "data": data})
    return events
