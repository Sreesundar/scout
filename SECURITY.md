# Security Policy & Hardening

## Threat Model & Controls
- **Zero-Trust Input Validation:** All uploaded screenshots are verified for MIME type (`image/png`, `image/jpeg`, `image/webp`), magic-byte headers, and maximum payload size (`<= 10 MB`) before PIL decoding (`Image.MAX_IMAGE_PIXELS` bounded against decompression bombs).
- **Path Traversal Prevention:** All file reads/writes resolve strictly inside designated workspace directories via `Path.resolve()` and `is_relative_to()`.
- **SSRF & Endpoint Allowlisting:** Outbound LLM requests strictly validate `OLLAMA_URL` against localhost/loopback (`127.0.0.1`, `localhost`) or explicitly allowlisted HTTPS hosts with strict timeouts.
- **No Hardcoded Secrets:** API keys and runtime endpoints are loaded exclusively via environment variables (`.env.example` provided; `.env` excluded via `.gitignore`).
- **Dependency Pinning:** All Python packages are pinned to exact, audited versions in `requirements.txt`.
