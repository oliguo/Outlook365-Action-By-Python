FROM python:3.13-slim

ENV TZ=Asia/Hong_Kong
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends cron tzdata \
    && ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime \
    && find /var/lib/apt/lists -type f -delete

WORKDIR /app
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/check_outlook_storage.py app/delete_all_mails.py ./
COPY --chmod=0644 docker/outlook.cron /etc/cron.d/outlook

CMD ["sh", "-ec", "mkdir -p /app/logs && exec cron -f"]
