FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y cron gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY Scraper.py /app/Scraper.py
COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r /app/requirements.txt

# Add cron job inline (runs every Sunday at 00:00)
RUN echo "0 0 * * 0 root python /app/Scraper.py >> /var/log/cron.log 2>&1" > /etc/cron.d/imdb-weekly-scraper \
    && chmod 0644 /etc/cron.d/imdb-weekly-scraper \
    && crontab /etc/cron.d/imdb-weekly-scraper

RUN touch /var/log/cron.log

CMD ["cron", "-f"]