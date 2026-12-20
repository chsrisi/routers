# syntax=docker/dockerfile:1

# The console image (as order-checker's frontend/admin): the Vue console (frontend/console) at
# the root, behind nginx, which also proxies the API and the console's WebSocket.

# Stage 1: build the console. Its source comes from the named build context "console" (compose:
# additional_contexts; plain docker: --build-context console=../console).
FROM node:24-alpine AS console
WORKDIR /console
COPY --from=console package.json package-lock.json ./
RUN npm ci
COPY --from=console . .
RUN npm run build

# Stage 2: serve with nginx
FROM nginx:alpine AS runner

RUN rm -rf /usr/share/nginx/html/*
COPY --from=console /console/dist /usr/share/nginx/html

# Processed by the official image's envsubst step at start
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

# Default web hosting port and proxy destination
ENV WEB_PORT=80 \
    BACKEND_HOST=server \
    BACKEND_PORT=8000

EXPOSE 80

# nosemgrep: dockerfile.security.missing-user.missing-user -- nginx master runs as root to bind port 80, workers drop to the nginx user; an unprivileged image is a separate change (TODO.md backlog)
CMD ["nginx", "-g", "daemon off;"]
