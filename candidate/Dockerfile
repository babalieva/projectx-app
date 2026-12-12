FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
RUN useradd --system investment-app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app.py .
USER investment-app
EXPOSE 8080
ENV name=investment-app
CMD ["gunicorn", "--workers", "2", "--preload", "--bind", "0.0.0.0:8080", "app:app"]
