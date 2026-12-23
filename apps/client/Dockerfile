FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_APP_MODE=demo
ARG VITE_ENABLE_DEMO_MODE=true
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_APP_MODE=$VITE_APP_MODE \
    VITE_ENABLE_DEMO_MODE=$VITE_ENABLE_DEMO_MODE
RUN npm run build:h5

FROM nginx:1.27-alpine
COPY --from=build /app/dist/build/h5 /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
