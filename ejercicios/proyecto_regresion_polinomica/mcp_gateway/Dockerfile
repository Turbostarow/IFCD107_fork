FROM python:3.11-slim
WORKDIR /app
COPY mcp_gateway/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home gateway
COPY mcp_gateway/server.py .
COPY mcp_gateway/authentication.py .
COPY app.py ./api_routes.py
USER gateway
EXPOSE 8000
CMD ["python", "server.py", "--transport", "streamable-http"]
