FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data && useradd -u 10001 -m incident
COPY . .
USER incident
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0"]
COPY --from=docker:cli /usr/local/bin/docker /usr/local/bin/docker
