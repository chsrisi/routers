# syntax=docker/dockerfile:1
# The console behind nginx, which also proxies /api (HTTP and WebSocket) to the backend.
FROM node:24-alpine AS build
WORKDIR /console
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /console/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
ENV WEB_PORT=80 BACKEND_HOST=server BACKEND_PORT=8000
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
