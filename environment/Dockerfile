FROM python:3.11.15-slim
WORKDIR /service
COPY requirements.lock /service/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock
COPY app /service/app
COPY scripts/bootstrap.sh /usr/local/bin/bootstrap.sh
RUN chmod +x /usr/local/bin/bootstrap.sh
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 COMMERCE_SEED_COUNT=60000
EXPOSE 8000
CMD ["/usr/local/bin/bootstrap.sh"]
