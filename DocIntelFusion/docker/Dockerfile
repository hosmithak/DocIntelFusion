FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY configs ./configs

RUN pip install --no-cache-dir -e ".[api]"

EXPOSE 8080
ENTRYPOINT ["docintel"]
CMD ["stages"]
