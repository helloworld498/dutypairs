FROM python:3.12-slim
WORKDIR /world
COPY world.py server.py scenario.json /world/
ENV OPS_ADMIN_TOKEN=0a0eafaf1aaafd7ea34c75ad39d2819b
EXPOSE 8000
CMD ["python3", "server.py", "--scenario", "scenario.json", "--port", "8000"]
