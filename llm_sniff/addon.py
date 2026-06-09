import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from mitmproxy import http

from llm_sniff.output.writer import JsonlWriter
from llm_sniff.parsers.anthropic import (
    is_anthropic_request,
    mask_api_key,
    parse_request as parse_anthropic_request,
    parse_response as parse_anthropic_response,
    parse_sse_events as parse_anthropic_sse,
)
from llm_sniff.parsers.openai import (
    is_openai_request,
    parse_request as parse_openai_request,
    parse_response as parse_openai_response,
    parse_sse_events as parse_openai_sse,
)

logger = logging.getLogger(__name__)

_SENSITIVE_HEADERS = {
    "authorization", "x-api-key", "api-key",
    "cookie", "set-cookie", "proxy-authorization",
}


class LLMSniffAddon:
    def __init__(self, output_dir: str = ".", save_stream_events: bool = False):
        self._save_stream_events = save_stream_events
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        filename = JsonlWriter.generate_filename()
        self._writer = JsonlWriter(self._output_dir / filename)
        self._pending: dict[str, dict] = {}
        logger.info("LLM Sniff started, writing to %s", self._output_dir / filename)

    def _mask_headers(self, headers: http.Headers) -> dict:
        masked = {}
        for k, v in headers.items():
            if k.lower() in _SENSITIVE_HEADERS:
                if k.lower() == "x-api-key":
                    masked[k] = mask_api_key(v)
                elif k.lower() == "authorization":
                    if v.lower().startswith("bearer "):
                        masked[k] = f"Bearer {mask_api_key(v[7:])}"
                    else:
                        masked[k] = "***"
                else:
                    masked[k] = "***"
            else:
                masked[k] = v
        return masked

    _LLM_PATHS = ("/v1/messages", "/v1/chat/completions")

    @staticmethod
    def _strip_query(path: str) -> str:
        return path.split("?", 1)[0]

    def _identify_provider(self, host: str, path: str) -> str | None:
        clean_path = self._strip_query(path)
        if is_anthropic_request(host):
            return "anthropic"
        if is_openai_request(host):
            return "openai"
        if clean_path.endswith("/chat/completions"):
            return "openai"
        if clean_path.endswith("/v1/messages"):
            return "anthropic"
        return None

    def request(self, flow: http.HTTPFlow) -> None:
        provider = self._identify_provider(flow.request.pretty_host, flow.request.path)
        if not provider:
            return

        content = flow.request.content
        body = {}
        if content:
            try:
                body = json.loads(content)
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                logger.warning("Failed to parse request body (%d bytes): %s", len(content), e)
                body = {"_raw_size": len(content), "_parse_error": str(e)}

        record = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "api_provider": provider,
            "method": flow.request.method,
            "url": flow.request.pretty_url,
            "request": {
                "headers": self._mask_headers(flow.request.headers),
                "body": body,
            },
            "metadata": {
                "stream": body.get("stream", False),
                "model": body.get("model"),
            },
        }
        self._pending[flow.id] = record

    def responseheaders(self, flow: http.HTTPFlow) -> None:
        provider = self._identify_provider(flow.request.pretty_host, flow.request.path)
        if not provider:
            return
        if flow.response.headers.get("content-type", "").startswith("text/event-stream"):
            flow.response.stream = False

    def response(self, flow: http.HTTPFlow) -> None:
        record = self._pending.pop(flow.id, None)
        if not record:
            return

        provider = record["api_provider"]
        is_sse = flow.response.headers.get("content-type", "").startswith("text/event-stream")

        raw_body = ""
        resp_content = flow.response.content
        if resp_content:
            try:
                raw_body = resp_content.decode("utf-8", errors="replace")
            except Exception as e:
                logger.warning("Failed to decode response body (%d bytes): %s", len(resp_content), e)
        else:
            logger.warning("Empty response body for %s %s", flow.request.method, flow.request.path)

        try:
            resp_body = json.loads(raw_body) if raw_body and not is_sse else None
        except json.JSONDecodeError:
            resp_body = None

        stream_events = []
        parsed_body = {}

        if is_sse and raw_body:
            if provider == "anthropic":
                stream_events = parse_anthropic_sse(raw_body)
                parsed_body = parse_anthropic_response(body=None, stream_events=stream_events)
            else:
                stream_events = parse_openai_sse(raw_body)
                parsed_body = parse_openai_response(body=None, stream_events=stream_events)
        elif resp_body is not None:
            if provider == "anthropic":
                parsed_body = parse_anthropic_response(resp_body)
            else:
                parsed_body = parse_openai_response(resp_body)

        record["status_code"] = flow.response.status_code
        record["response"] = {
            "headers": self._mask_headers(flow.response.headers),
            "body": parsed_body,
            "stream_events": stream_events if self._save_stream_events else None,
        }
        record["duration_ms"] = int(
            (flow.response.timestamp_end - flow.request.timestamp_start) * 1000
        ) if flow.response.timestamp_end and flow.request.timestamp_start else None

        usage = parsed_body.get("usage", {}) or {}
        input_tokens = usage.get("input_tokens")
        if input_tokens is None:
            input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("output_tokens")
        if output_tokens is None:
            output_tokens = usage.get("completion_tokens")
        record["metadata"]["input_tokens"] = input_tokens
        record["metadata"]["output_tokens"] = output_tokens
        record["metadata"]["cache_read_input_tokens"] = usage.get("cache_read_input_tokens")
        record["metadata"]["cache_creation_input_tokens"] = usage.get("cache_creation_input_tokens")
        record["metadata"]["model"] = parsed_body.get("model") or record["metadata"].get("model")

        self._writer.write(record)
        logger.info(
            "[%s] %s %s → %d (%s) in %dms",
            provider.upper(),
            record["method"],
            flow.request.path,
            flow.response.status_code,
            record["metadata"].get("model", "?"),
            record["duration_ms"] or 0,
        )

    def done(self) -> None:
        self._writer.close()
        logger.info("LLM Sniff stopped")
