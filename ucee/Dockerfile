FROM python:3.12-slim
WORKDIR /lab
RUN mkdir /store && chown 10001:10001 /store
COPY *.py ./
COPY scenarios/catalog.csv scenarios/fixtures.tsv ./scenarios/
ENV PYTHONHASHSEED=0 UCEE_STORE=/store
USER 10001:10001
CMD ["python","-Bu","supervise.py"]
