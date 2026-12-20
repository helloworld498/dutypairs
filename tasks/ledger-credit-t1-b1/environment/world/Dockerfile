FROM python:3.12-slim
WORKDIR /world
COPY world.py server.py scenario.json /world/
ENV OPS_ADMIN_TOKEN=6cf534f3bab7210a40cd4940bcefce06
EXPOSE 8000
CMD ["python3", "server.py", "--scenario", "scenario.json", "--port", "8000"]
