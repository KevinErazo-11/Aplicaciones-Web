FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG REQUIREMENTS=development
RUN groupadd --system app && useradd --system --gid app app
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/${REQUIREMENTS}.txt
COPY --chown=app:app . .
RUN mkdir -p staticfiles media logs && chown app:app staticfiles media logs
USER app
EXPOSE 8000
