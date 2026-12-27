FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/services/api
COPY services/api/requirements.txt services/api/requirements.lock.txt ./
COPY deploy/production/ready.py /srv/ready.py
RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock.txt && pip check && mkdir -p /srv/data/uploads && chown -R 10001:10001 /srv/data
COPY services/api/app app
COPY services/api/migrations migrations
COPY services/api/alembic.ini .
COPY services/api/scripts/reco_migrate.py scripts/
COPY data/knowledge /srv/data/knowledge
USER 10001:10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1","--limit-concurrency","12","--no-access-log"]
