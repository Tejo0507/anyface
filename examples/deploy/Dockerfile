FROM python:3.13-slim

RUN pip install --no-cache-dir "anyface-py[api]"

# The app runs as a user without root rights.
RUN useradd --system app
WORKDIR /app
COPY app.py .
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# --token-env reads the token from ANYFACE_TOKEN when the container starts, so it is never part of the image.
CMD ["python", "app.py", "--web", "--api", "--host", "0.0.0.0", "--port", "8000", "--token-env"]
