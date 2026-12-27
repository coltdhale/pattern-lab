FROM python:3.12-slim
WORKDIR /viewer
COPY index.html app.css app.js play.js shared.html shared.js server.py ./
USER 10001:10001
CMD ["python","-B","server.py"]
