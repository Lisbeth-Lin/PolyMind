FROM python:3.12-slim
WORKDIR /app
COPY requirements-r1-preview.txt requirements-r1-postgres.txt ./
RUN pip install --no-cache-dir -r requirements-r1-postgres.txt
COPY packages ./packages
COPY services ./services
COPY apps/web/r1.html ./apps/web/r1.html
COPY infra/migrations ./infra/migrations
COPY infra/alembic-r1.ini ./infra/alembic-r1.ini
ENV PYTHONUNBUFFERED=1
