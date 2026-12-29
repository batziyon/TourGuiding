#!/bin/sh
set -eu
python e2e/fixture_server.py > /tmp/tg-api.log 2>&1 & API=$!
python e2e/serve_client.py > /tmp/tg-client.log 2>&1 & UI=$!
trap 'kill "$API" "$UI" 2>/dev/null || true' EXIT
python - <<'PY'
import time
import httpx
with httpx.Client(trust_env=False) as c:
    for url in ("http://127.0.0.1:8000/api/health", "http://127.0.0.1:3000"):
        for attempt in range(40):
            try:
                if c.get(url, timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.25)
        else:
            raise SystemExit("Test service not ready: " + url)
PY
python e2e/http_integration.py
node e2e/run.mjs
