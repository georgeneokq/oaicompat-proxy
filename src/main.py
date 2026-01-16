import os
import json
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, Response

API_BASE = os.getenv("API_BASE", "http://localhost:11434")

app = FastAPI()

@app.post("/v1/chat/completions")
async def proxy_chat_completions(request: Request):
    body_bytes = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    # Parse JSON body to check for "stream"
    try:
        body_json = json.loads(body_bytes)
        stream_enabled = body_json.get("stream", False)
    except json.JSONDecodeError:
        stream_enabled = False

    # Streaming version (SSE)
    if stream_enabled:
        data_prefix_len = len("data: ")

        async def stream():
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "POST",
                    f"{API_BASE}/v1/chat/completions",
                    headers=headers,
                    content=body_bytes,
                ) as resp:

                    async for line in resp.aiter_lines():
                        # Keep empty lines (SSE uses them as message boundaries)
                        if line.strip() == "":
                            yield "\n"
                            continue

                        # SSE end-of-stream
                        if line.strip() == "data: [DONE]":
                            yield "data: [DONE]\n\n"
                            continue

                        # Handle actual data
                        if line.startswith("data: "):
                            try:
                                payload = json.loads(line[data_prefix_len:])

                                for choice in payload.get("choices", []):
                                    delta: dict = choice.get("delta", {})
                                    if delta.get("reasoning"):
                                        print(delta.get("reasoning"), end="")
                                    elif delta.get("content"):
                                        print(delta.get("content"), end="")
                                    else:
                                        print("")
                                        print(payload)
                                    
                                yield f"data: {json.dumps(payload)}\n\n"
                            except json.JSONDecodeError:
                                yield line + "\n\n"
                        else:
                            yield line + "\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    # Non-streaming version
    else:
        async with httpx.AsyncClient(timeout=None) as client:
            resp = await client.post(
                f"{API_BASE}/v1/chat/completions",
                headers=headers,
                content=body_bytes,
            )

        # Remove reasoning field from full JSON if present
        try:
            payload = resp.json()
            for choice in payload.get("choices", []):
                delta: dict = choice.get("delta", {})
                if delta.get("reasoning"):
                    print(delta.get("reasoning"), end="")
                elif delta.get("content"):
                    print(delta.get("content"), end="")
                else:
                    print("")
                    print(payload)

            cleaned = json.dumps(payload)
        except Exception:
            cleaned = resp.content

        response_headers = dict(resp.headers)
        response_headers["content-length"] = str(len(cleaned))

        return Response(
            content=cleaned,
            status_code=resp.status_code,
            headers=response_headers,
            media_type=resp.headers.get("content-type"),
        )

@app.post("/v1/completions")
async def proxy_completions(request: Request):
    body_bytes = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    # Parse JSON body to check for "stream"
    try:
        body_json = json.loads(body_bytes)
        stream_enabled = body_json.get("stream", False)
    except json.JSONDecodeError:
        stream_enabled = False

    # Streaming version (SSE)
    if stream_enabled:
        data_prefix_len = len("data: ")

        async def stream():
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "POST",
                    f"{API_BASE}/v1/completions",
                    headers=headers,
                    content=body_bytes,
                ) as resp:

                    async for line in resp.aiter_lines():
                        # Preserve empty lines (SSE framing)
                        if line.strip() == "":
                            yield "\n"
                            continue

                        # End-of-stream sentinel
                        if line.strip() == "data: [DONE]":
                            yield "data: [DONE]\n\n"
                            continue

                        if line.startswith("data: "):
                            try:
                                payload = json.loads(line[data_prefix_len:])

                                for choice in payload.get("choices", []):
                                    text = choice.get("text")
                                    if text:
                                        print(text, end="")
                                    else:
                                        print("")
                                        print(payload)

                                yield f"data: {json.dumps(payload)}\n\n"
                            except json.JSONDecodeError:
                                yield line + "\n\n"
                        else:
                            yield line + "\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    # Non-streaming version
    else:
        async with httpx.AsyncClient(timeout=None) as client:
            resp = await client.post(
                f"{API_BASE}/v1/completions",
                headers=headers,
                content=body_bytes,
            )

        try:
            payload = resp.json()

            for choice in payload.get("choices", []):
                text = choice.get("text")
                if text:
                    print(text, end="")
                else:
                    print("")
                    print(payload)

            cleaned = json.dumps(payload)
        except Exception:
            cleaned = resp.content

        response_headers = dict(resp.headers)
        response_headers["content-length"] = str(len(cleaned))

        return Response(
            content=cleaned,
            status_code=resp.status_code,
            headers=response_headers,
            media_type=resp.headers.get("content-type"),
        )


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_all(full_path: str, request: Request):
    """
    Catch-all proxy for non-streaming endpoints
    """
    method = request.method
    body = await request.body()
    headers = dict(request.headers)
    headers.pop("host", None)

    url = f"{API_BASE}/{full_path}"
    if request.url.query:
        url += f"?{request.url.query}"

    async with httpx.AsyncClient(timeout=None) as client:
        resp = await client.request(
            method,
            url,
            headers=headers,
            content=body
        )

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=dict(resp.headers),
        media_type=resp.headers.get("content-type"),
    )
