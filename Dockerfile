# syntax=docker/dockerfile:1
# Multi-stage Docker build for S3-Hive distributed node (`s3-fly-node`)
# Uses native architecture (linux/arm64 on Apple Silicon, linux/amd64 on x86_64)
FROM rust:1-bookworm AS builder

WORKDIR /app

# Copy workspace manifests & crates (s3-fly-desktop is excluded from server build)
COPY Cargo.toml Cargo.lock ./
COPY crates ./crates

# Build only the headless distributed node binary in release mode with BuildKit caches
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/app/target \
    cargo build --release --locked -p s3-fly-server --bin s3-fly-node \
    && cp /app/target/release/s3-fly-node /usr/local/bin/s3-fly-node

FROM debian:bookworm-slim AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/bin/s3-fly-node /usr/local/bin/s3-fly-node

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 9000

ENTRYPOINT ["/usr/local/bin/s3-fly-node"]
