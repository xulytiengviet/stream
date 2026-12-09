FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY vistream ./vistream
RUN pip install --no-cache-dir . && useradd -m -u 10001 vistream
USER vistream
EXPOSE 8000
CMD ["vistream","serve","--host","0.0.0.0"]
