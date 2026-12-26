# ---- Stage 1: Build optimized production bundle ----
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .

ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build

# ---- Stage 2: Serve static assets with Nginx & reverse proxy /api ----
FROM nginx:1.27-alpine AS production

ENV BACKEND_URL=http://backend:8000 \
    NGINX_PORT=80 \
    NGINX_ENVSUBST_FILTER="^(BACKEND_URL|NGINX_PORT)$"

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1:${NGINX_PORT}/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
