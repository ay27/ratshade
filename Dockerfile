FROM alpine:3.21 AS fetch

ARG VERSION=v1.1.0
ARG REPO=ay27/ratshade

RUN apk add --no-cache curl \
    && curl -fsSL "https://github.com/${REPO}/releases/download/${VERSION}/SHA256SUMS.txt" -o /tmp/SHA256SUMS.txt \
    && curl -fsSL "https://github.com/${REPO}/releases/download/${VERSION}/ratshade-linux-x86_64" -o /tmp/ratshade-linux-x86_64 \
    && (cd /tmp && sha256sum -c SHA256SUMS.txt) \
    && chmod 0755 /tmp/ratshade-linux-x86_64 \
    && mv /tmp/ratshade-linux-x86_64 /ratshade

FROM scratch

LABEL org.opencontainers.image.source="https://github.com/ay27/ratshade" \
      org.opencontainers.image.description="Zero-dependency, formally verified headless 3D diagnostic mesh renderer & Shader DSL" \
      org.opencontainers.image.licenses="MIT"

COPY --from=fetch /ratshade /ratshade

WORKDIR /work
ENTRYPOINT ["/ratshade"]
