# AgentDesk plan 79: whisper.cpp's whisper-server for speech-to-text, CPU only.
#
# - whisper.cpp is fetched at the exact commit the backend was designed and tested against.
# - The model is NOT in the image. Mount it read-only at /models (docker-compose.yml does this);
#   the entrypoint checks its SHA-256 against models.sha256 before starting.
# - Listens on 0.0.0.0:8090 inside the container only. Never publish this port: whisper-server has no
#   login and has a model-swapping /load route. Compose puts it on the internal ai-internal network only.
# - Runs as a non-root user. Needs no secrets and no database.

ARG WHISPER_CPP_COMMIT=c331e9ca30b539cb5104150cabd654b6d6cd011c

# Stage 1: build whisper-server
FROM debian:bookworm-slim AS build
ARG WHISPER_CPP_COMMIT
RUN apt-get update \
  && apt-get install -y --no-install-recommends build-essential cmake git ca-certificates \
  && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git init -q . \
  && git remote add origin https://github.com/ggml-org/whisper.cpp.git \
  && git fetch -q --depth 1 origin "$WHISPER_CPP_COMMIT" \
  && git checkout -q FETCH_HEAD \
  && test "$(git rev-parse HEAD)" = "$WHISPER_CPP_COMMIT"
# Generic CPU code (GGML_NATIVE=OFF), so the image runs on any CPU of the same architecture.
RUN cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=OFF \
      -DWHISPER_BUILD_TESTS=OFF -DWHISPER_SDL2=OFF -DWHISPER_COREML=OFF \
  && cmake --build build -j --config Release --target whisper-server

# Stage 2: small runtime
FROM debian:bookworm-slim
RUN apt-get update \
  && apt-get install -y --no-install-recommends libgomp1 \
  && rm -rf /var/lib/apt/lists/* \
  && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin whisper
COPY --from=build /src/build/bin/whisper-server /usr/local/bin/whisper-server
COPY models.sha256 /etc/agentdesk-ai/models.sha256
COPY server/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
USER whisper
EXPOSE 8090
# /health answers 200 once the model is loaded. bash's /dev/tcp needs no extra package.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD ["bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/8090 && printf 'GET /health HTTP/1.0\\r\\n\\r\\n' >&3 && head -n1 <&3 | grep -q ' 200 '"]
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
