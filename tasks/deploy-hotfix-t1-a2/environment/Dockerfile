FROM python:3.12-slim
WORKDIR /app
COPY ops /usr/local/bin/ops
RUN chmod +x /usr/local/bin/ops
ENV OPS_URL=http://world:8000
