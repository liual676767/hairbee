FROM node:22-alpine AS build
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ .
RUN npm run typecheck && VITE_USE_MOCK=false VITE_API_MODE=remote VITE_API_BASE_URL=/api/v1 npm run build
FROM nginx:stable-alpine
COPY --from=build /web/dist/ /usr/share/nginx/html/
COPY deploy/production/site.conf /etc/nginx/templates/default.conf.template
