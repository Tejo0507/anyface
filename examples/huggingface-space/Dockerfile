FROM python:3.13-slim

RUN pip install --no-cache-dir "anyface-py[api]"

# Spaces run the container as user 1000.
RUN useradd --create-home --uid 1000 user
WORKDIR /app
COPY --chown=user app.py .
USER user

# Spaces send traffic to port 7860. --token-env reads the ANYFACE_TOKEN secret when the Space starts.
CMD ["python", "app.py", "--web", "--api", "--host", "0.0.0.0", "--port", "7860", "--token-env"]
