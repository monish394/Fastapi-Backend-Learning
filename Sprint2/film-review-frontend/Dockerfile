# ==========================================
# Stage 1: Install dependencies
# ==========================================
FROM node:20-alpine AS deps
WORKDIR /app

# Copy dependency files
COPY package.json package-lock.json ./

# Clean install dependencies
RUN npm ci

# ==========================================
# Stage 2: Build Next.js application
# ==========================================
FROM node:20-alpine AS builder
WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY . .

# Build-time configuration. The prebuild script validates all three values.
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_API_UI_URL
ARG BACKEND_HEALTHCHECK_URL
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_UI_URL=$NEXT_PUBLIC_API_UI_URL
ENV BACKEND_HEALTHCHECK_URL=$BACKEND_HEALTHCHECK_URL
ENV NEXT_TELEMETRY_DISABLED=1

# npm runs prebuild before build, enforcing environment checks, API connectivity,
# and tests before Next.js creates the production bundle.
RUN npm run build

# ==========================================
# Stage 3: Production runner
# ==========================================
FROM node:20-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000

# Copy application files and build artifacts
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/next.config.js ./next.config.js

EXPOSE 3000

CMD ["npm", "start"]
