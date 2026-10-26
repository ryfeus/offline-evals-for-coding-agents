FROM python:3.12-slim
RUN pip install --no-cache-dir flask==3.1.2
WORKDIR /service
COPY server.py fixtures.json ./
CMD ["python", "server.py"]
