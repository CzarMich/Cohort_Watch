FROM nginx:alpine

# Copy built UI (HTML single file bundle)
COPY ui/dist /usr/share/nginx/html

# Nginx configuration with proxy and health/robots
COPY deploy/ui/nginx.conf /etc/nginx/conf.d/default.conf

# Ensure readable on all platforms
RUN chmod -R 0755 /usr/share/nginx/html
