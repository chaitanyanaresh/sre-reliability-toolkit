FROM python:3.12-slim
WORKDIR /app
COPY release_lab /app/release_lab
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
ENTRYPOINT ["python", "-m", "release_lab.service", "--host", "0.0.0.0"]
