# =========================
# Builder
# =========================
FROM node:20-alpine AS builder

RUN apk add --no-cache python3 make g++ libc6-compat

WORKDIR /app

# Copy package files first for better layer caching
COPY packages/shared-types/package*.json ./packages/shared-types/
COPY backend/package*.json ./backend/

# Install dependencies (cached if package.json unchanged)
# Use npm install in builder to allow devDependencies (needed for build)
WORKDIR /app/packages/shared-types
RUN npm install --prefer-offline --no-audit

WORKDIR /app/backend
RUN npm install --prefer-offline --no-audit

# Copy source code (separate layer for better caching)
WORKDIR /app
COPY packages/shared-types/src ./packages/shared-types/src
COPY packages/shared-types/tsconfig.json ./packages/shared-types/
COPY backend ./backend

# Build shared-types first
WORKDIR /app/packages/shared-types
RUN npm run build

# Verify build output exists
RUN test -f dist/index.js && test -f dist/index.d.ts || (echo "shared-types build failed" && exit 1)

# Copy built shared-types directly into backend's node_modules (chắc chắn TypeScript sẽ tìm thấy)
# Xóa symlink cũ (nếu có) và copy trực tiếp package.json + dist
WORKDIR /app/backend
RUN test -d node_modules || (echo "node_modules not found, npm install may have failed" && exit 1) && \
    rm -rf node_modules/@gsnake/shared-types && \
    mkdir -p node_modules/@gsnake && \
    mkdir -p node_modules/@gsnake/shared-types && \
    cp ../packages/shared-types/package.json node_modules/@gsnake/shared-types/ && \
    cp -r ../packages/shared-types/dist node_modules/@gsnake/shared-types/ && \
    test -f node_modules/@gsnake/shared-types/package.json && \
    test -f node_modules/@gsnake/shared-types/dist/index.js && \
    test -f node_modules/@gsnake/shared-types/dist/index.d.ts || (echo "shared-types copy failed" && exit 1)

# Now build backend
RUN npm run build

# =========================
# Production
# =========================
FROM node:20-alpine

WORKDIR /app

ENV NODE_ENV=production

# Copy package.json first for dependency caching
COPY backend/package*.json ./

# Copy built shared-types (only dist + package.json, no source)
COPY --from=builder /app/packages/shared-types/package.json ./packages/shared-types/
COPY --from=builder /app/packages/shared-types/dist ./packages/shared-types/dist

# Install production dependencies only
RUN npm ci --omit=dev --prefer-offline --no-audit && \
    npm cache clean --force

# Link shared-types into node_modules (required for require() to work)
# Remove existing symlink/file if exists, then copy
RUN mkdir -p node_modules/@gsnake && \
    rm -rf node_modules/@gsnake/shared-types && \
    cp -r packages/shared-types node_modules/@gsnake/shared-types

# Copy built application
COPY --from=builder /app/backend/dist ./dist

# ---- Runtime files ----
COPY backend/migrations ./migrations
COPY backend/scripts ./scripts
COPY backend/migrate-config.js ./
COPY backend/docker-entrypoint.sh ./docker-entrypoint.sh

RUN chmod +x docker-entrypoint.sh \
 && mkdir -p uploads \
 && chown -R node:node /app

USER node

EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD node -e "require('http').get('http://localhost:3001/health', r => process.exit(r.statusCode === 200 ? 0 : 1))"

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["node", "dist/main.js"]
