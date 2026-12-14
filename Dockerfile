# Runs on any host that accepts a Dockerfile. Set GROQ_API_KEY and ADMIN_TOKEN in the host's settings.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8000
# Hosts put a proxy in front of the container. This lets the bot tell visitors apart for its message limit.
ENV FORWARDED_ALLOW_IPS=*
# Small hosts give a container a fraction of a processor. One search thread is fastest there.
ENV SEARCH_THREADS=1

COPY requirements.txt .
# Streamlit is only for streamlit_app.py, which this image does not run.
RUN grep -v '^streamlit' requirements.txt > /tmp/requirements.txt && pip install --no-cache-dir -r /tmp/requirements.txt

RUN useradd --create-home --uid 1000 app && chown app /app
USER app
COPY --chown=app . .

# Download the search models and index the documents now, so the container starts quickly every time.
RUN python -c "from faqbot.search import Index, build_index; build_index(); Index().search('warm up')"

EXPOSE 8000
CMD ["python", "-m", "faqbot.server"]
