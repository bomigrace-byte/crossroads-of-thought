FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY crossroads ./crossroads
COPY static ./static
# 기록(SQLite)은 /data에 둔다. 호스팅에서 영구 디스크를 /data에 붙이면 재시작해도 남는다.
ENV CROSSROADS_DB=/data/crossroads.db CROSSROADS_PROVIDER=gemini
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh", "-c", "uvicorn crossroads.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
