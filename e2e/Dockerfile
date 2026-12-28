FROM mcr.microsoft.com/playwright:v1.51.1-noble
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" PLAYWRIGHT_MODULE="/opt/e2e/node_modules/playwright"
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt
RUN npm install --prefix /opt/e2e --no-audit --no-fund playwright@1.51.1
COPY client/package.json client/package.json
RUN cd client && npm install --no-audit --no-fund
COPY client/src client/src
COPY client/public client/public
RUN cd client && npm run build
COPY server/main.py server/main.py
COPY server/tests/test_auth_preferences.py server/tests/test_auth_preferences.py
COPY e2e e2e
CMD ["sh", "e2e/run-all.sh"]
