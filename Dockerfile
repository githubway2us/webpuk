# ./webpuk-flask/Dockerfile
FROM python:3.12-slim
WORKDIR /app

# Install cloudflared
RUN apt-get update && apt-get install -y curl \
    && curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o cloudflared.deb \
    && dpkg -i cloudflared.deb

COPY . /app
RUN pip install --no-cache-dir -r requirements.txt

# Run Flask + cloudflared tunnel
CMD sh -c "cloudflared tunnel --config /etc/cloudflared/config.yml run & python app.py"
