# --- CLI: python + tesseract, ready for encode/decode/scan ------------------
FROM python:3.12-slim AS cli

# tesseract-ocr: the scan command's OCR engine
# libgl1 + libglib2.0-0: runtime libs the opencv-python wheel links against
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY nakedmolerat ./nakedmolerat
RUN pip install --no-cache-dir .

# /work is where callers mount their files: -v "$PWD:/work"
WORKDIR /work
ENTRYPOINT ["nakedmolerat"]
CMD ["--help"]

# --- Web: build the Svelte app ----------------------------------------------
FROM node:24-alpine AS webbuild
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY web .
RUN npm run build

# --- Web: serve it statically ------------------------------------------------
FROM nginx:alpine AS web
COPY --from=webbuild /web/dist /usr/share/nginx/html
