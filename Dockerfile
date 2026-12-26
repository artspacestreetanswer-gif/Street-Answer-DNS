FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY . /app
RUN useradd --system --uid 10001 saa && mkdir -p /var/lib/saa-domain && chown -R saa:saa /app /var/lib/saa-domain
USER saa
EXPOSE 8080
CMD ["python", "-m", "saa_domain"]
