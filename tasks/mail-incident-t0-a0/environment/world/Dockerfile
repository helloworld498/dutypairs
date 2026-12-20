FROM python:3.12-slim
WORKDIR /world
COPY world.py server.py scenario.json /world/
ENV OPS_ADMIN_TOKEN=276d167ce835e524e5d7c663f1685a77
EXPOSE 8000
CMD ["python3", "server.py", "--scenario", "scenario.json", "--port", "8000"]
