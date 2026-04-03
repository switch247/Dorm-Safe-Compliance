FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /data/keys /data/attachments /data/backups

EXPOSE 5000

ENTRYPOINT ["python", "entrypoint.py"]
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "backend.wsgi:app"]
