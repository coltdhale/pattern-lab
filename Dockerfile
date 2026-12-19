FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app && mkdir /data && chown 10001:10001 /data
WORKDIR /app
COPY pyproject.toml README.md ./
COPY pattern_lab ./pattern_lab
COPY labs ./labs
COPY examples ./examples
COPY tests ./tests
RUN pip install --no-cache-dir .
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "pattern_lab.api:app", "--host", "0.0.0.0", "--port", "8000"]
