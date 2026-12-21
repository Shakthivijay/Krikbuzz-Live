FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m cricket && mkdir /data && chown cricket /data
COPY server.py .
COPY web ./web
ENV DB=/data/live.db
VOLUME /data
USER cricket
EXPOSE 8080
CMD ["python","server.py"]
