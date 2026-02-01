# Multi-stage build for optimization
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Final stage
FROM python:3.11-slim

WORKDIR /app

# Install curl for healthcheck
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local

# Copy application code
COPY src/ ./src/
COPY static/ ./static/
COPY .env.example .env.example
COPY start_production.sh /app/start_production.sh

# Verify static files are copied and set working directory explicitly
RUN ls -la /app/static/ && echo "✅ Static files verified" || echo "⚠️ Static directory check failed"
RUN ls -la /app/static/math_tutor.html && echo "✅ Math tutor file found" || echo "⚠️ Math tutor file missing"
RUN chmod +x /app/start_production.sh

# Make sure scripts in .local are usable
ENV PATH=/root/.local/bin:$PATH

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
# Use PORT environment variable if set (for Railway), otherwise default to 8000
CMD ["/app/start_production.sh"]

