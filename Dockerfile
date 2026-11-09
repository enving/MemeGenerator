# Use an official Python runtime as a parent image
FROM python:3.12-slim

# Set the working directory in the container
WORKDIR /app
ENV PYTHONUNBUFFERED=1

# Copy the current directory contents into the container at /app
COPY . /app
RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev --extra ai

# Make port 8501 available to the world outside this container
EXPOSE 8501

# Use the same dependency source as the local website.
CMD [".venv/bin/streamlit", "run", "run_ui.py", "--server.address", "0.0.0.0"]
