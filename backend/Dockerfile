FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/codepulse
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd --system --uid 10001 --no-create-home codepulse
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini .
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log","--no-proxy-headers"]
