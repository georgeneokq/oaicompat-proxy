# OAICompat-Proxy: OpenAI-compatible proxy

FastAPI server that acts as a proxy for OpenAI-compatible LLM traffic.

Purpose:
- Server-side solution to observe logs to avoid introducing print statements into client program
- Preprocess / Postprocess request body if needed (e.g. remove thinking output)

## Installation

```bash
uv sync
cp .env.example .env
```

### Environment variables

- Set the actual URL of the OpenAI-compatible server (e.g. Ollama, vLLM) in .env `BASE_URL` variable

## Run

```bash
uv run uvicorn src.main:app --host 0.0.0.0 --port 11000
```

## Future improvements

- Reuse same function for /v1/completions and /v1/chat/completions as they have common logic
- Design preprocessing/postprocessing as reusable modules (e.g. activate logging or thinking tags removal through config file)
- Possible dockerization, but may make networking more complicated
