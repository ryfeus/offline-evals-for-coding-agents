FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends bash curl git nodejs npm patch \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir requests==2.32.5 pytest==8.4.2 beautifulsoup4==4.14.2
WORKDIR /app
COPY repo/ /app/
COPY skills/ /skills/
# Project discovery also works when the ACP bridge bypasses normal agent.run().
COPY skills/ /app/.claude/skills/
COPY skills/ /app/.agents/skills/
RUN git init -q && git config user.email demo@example.invalid && git config user.name Demo \
    && git add . && git commit -qm baseline
