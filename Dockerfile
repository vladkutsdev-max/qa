FROM mcr.microsoft.com/playwright:v1.56.0-noble

WORKDIR /workspace

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY . /workspace

RUN python3 -m pip install --no-cache-dir --break-system-packages ".[full]"

CMD ["qa-doctor", "--target", "/workspace"]
