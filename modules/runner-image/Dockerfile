FROM ghcr.io/actions/actions-runner:2.338.2
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends jq rsync \
    && rm -r /var/lib/apt/lists/*
USER runner
