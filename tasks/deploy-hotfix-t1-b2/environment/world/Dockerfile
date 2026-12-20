FROM python:3.12-slim
WORKDIR /world
COPY world.py server.py scenario.json /world/
ENV OPS_ADMIN_TOKEN=422774d668efb0e919ea9e7ac77cca78
EXPOSE 8000
CMD ["python3", "server.py", "--scenario", "scenario.json", "--port", "8000"]
