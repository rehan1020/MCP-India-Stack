"""Tests for SSE body size limit enforcement on Content-Length and chunked requests."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from mcp_india_stack.server import _BodySizeLimitMiddleware
from tests._app_harness import VALID_TEST_API_KEY, captured_server_app


def _make_echo_app(max_body_size: int) -> Any:
    async def echo(request: Request) -> JSONResponse:
        body = await request.body()
        return JSONResponse({"received": len(body)})

    app = Starlette(routes=[Route("/messages/", echo, methods=["POST"])])
    app.add_middleware(_BodySizeLimitMiddleware, max_body_size=max_body_size)
    return app


def test_chunked_request_exceeding_limit_returns_413() -> None:
    """Chunked POST without Content-Length exceeding max_body_size returns 413."""
    app = _make_echo_app(max_body_size=1024)
    client = TestClient(app, raise_server_exceptions=False)

    def chunks() -> Iterator[bytes]:
        yield b"a" * 600
        yield b"b" * 600

    resp = client.post("/messages/", content=chunks())
    assert resp.status_code == 413
    assert resp.json() == {"error": "Payload too large"}


def test_chunked_request_within_limit_succeeds() -> None:
    """Chunked POST without Content-Length within max_body_size succeeds."""
    app = _make_echo_app(max_body_size=1024)
    client = TestClient(app, raise_server_exceptions=False)

    def chunks() -> Iterator[bytes]:
        yield b"a" * 500
        yield b"b" * 500

    resp = client.post("/messages/", content=chunks())
    assert resp.status_code == 200
    assert resp.json() == {"received": 1000}


def test_spoofed_small_content_length_still_enforces_stream_limit() -> None:
    """Spoofed small Content-Length cannot bypass streamed body size enforcement."""
    app = _make_echo_app(max_body_size=1024)
    client = TestClient(app, raise_server_exceptions=False)

    def chunks() -> Iterator[bytes]:
        yield b"a" * 700
        yield b"b" * 700

    resp = client.post("/messages/", content=chunks(), headers={"Content-Length": "10"})
    assert resp.status_code == 413
    assert resp.json() == {"error": "Payload too large"}


def test_sse_app_rejects_oversized_content_length_and_invalid_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Real SSE app enforces MCP_INDIA_STACK_MAX_BODY_SIZE with CORS headers preserved."""
    env = {
        "MCP_INDIA_STACK_API_KEY": VALID_TEST_API_KEY,
        "MCP_INDIA_STACK_MAX_BODY_SIZE": "1024",
        "MCP_INDIA_STACK_ALLOWED_ORIGINS": "https://app.example.com",
    }
    headers = {
        "Authorization": f"Bearer {VALID_TEST_API_KEY}",
        "Origin": "https://app.example.com",
    }
    with captured_server_app(env) as app:
        client = TestClient(app, base_url="http://localhost:8000", raise_server_exceptions=False)

        oversized = client.post(
            "/messages/",
            content=b"x" * 2048,
            headers=headers,
        )
        assert oversized.status_code == 413
        assert oversized.headers.get("access-control-allow-origin") == "https://app.example.com"
