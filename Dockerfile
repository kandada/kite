FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -e .
CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "8520"]
