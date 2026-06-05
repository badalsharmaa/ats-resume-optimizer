# Use an official lightweight Python runtime as a parent image
FROM python:3.11-slim

# Set environment variables
# Prevent Python from writing pyc files to disc
ENV PYTHONDONTWRITEBYTECODE=1
# Prevent Python from buffering stdout and stderr
ENV PYTHONUNBUFFERED=1
# Bind host inside container to 0.0.0.0 so Flask is accessible externally
ENV HOST=0.0.0.0
ENV PORT=5050
# Mark environment as running inside Docker to skip browser launch
ENV DOCKER_ENV=true

# Set working directory
WORKDIR /app

# Install system dependencies required for PyMuPDF (fitz), markitdown, and healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libglib2.0-0 \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

# Copy only the requirements file first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Create outputs directory and set permissions to run the container as a non-root user
RUN mkdir -p /app/outputs && \
    useradd -u 8888 appuser && \
    chown -R appuser:appuser /app

# Switch to the non-root user
USER appuser

# Expose the port the Flask app runs on
EXPOSE 5050

# Healthcheck to verify the Flask server is healthy and responding
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:5050/ || exit 1

# Start the Flask application
CMD ["python", "app_core.py"]
