FROM python:3.12-slim
WORKDIR /viewer
COPY neural-globe.html neural.js studio.js index.html app.css app.js agents.css agents.js globe.js play.js shared.html shared.js returns.html returns.js returns.json equations.html equations.css equations.js server.py ./
USER 10001:10001
CMD ["python","-B","server.py"]
