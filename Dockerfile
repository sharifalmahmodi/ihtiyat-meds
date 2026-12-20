FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .
RUN mkdir -p /data
EXPOSE 8765
CMD ["ihtiyat", "serve", "--db", "/data/ihtiyat.db", "--host", "0.0.0.0", "--port", "8765"]
