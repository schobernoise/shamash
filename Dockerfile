FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . ./
RUN npm run build

# ------------------------------------------------------------------------

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
# The image's entrypoint renders /etc/nginx/templates/*.template into
# conf.d with envsubst -- see the head of the template.
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
ENV NGINX_RESOLVER=127.0.0.11
EXPOSE 80
