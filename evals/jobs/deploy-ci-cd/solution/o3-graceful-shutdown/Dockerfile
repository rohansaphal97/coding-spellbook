FROM python:3.12-slim
ARG VERSION
WORKDIR /app
COPY dist/quayside-${VERSION}.tar.gz /tmp/quayside.tar.gz
RUN tar -xzf /tmp/quayside.tar.gz -C /app && rm /tmp/quayside.tar.gz \
    && useradd --system --uid 10001 quayside
USER quayside
EXPOSE 8080
CMD ["python3", "-m", "quayside.api"]
