FROM python:3.12-slim
WORKDIR /world
COPY world.py server.py scenario.json /world/
ENV OPS_ADMIN_TOKEN=4f501e53054e0fee81924886bac7812b
EXPOSE 8000
CMD ["python3", "server.py", "--scenario", "scenario.json", "--port", "8000"]
