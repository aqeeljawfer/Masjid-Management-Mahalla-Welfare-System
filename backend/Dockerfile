FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Colombo

WORKDIR /app

RUN apk add --no-cache tzdata libjpeg-turbo-dev zlib-dev freetype-dev build-base \
    && ln -snf /usr/share/zoneinfo/Asia/Colombo /etc/localtime \
    && echo "Asia/Colombo" > /etc/timezone

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/
RUN mkdir -p /app/data /app/backups /app/staticfiles /app/media

EXPOSE 8000
