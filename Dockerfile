FROM nginx:alpine
LABEL maintainer="ZipRide SA <dev@zipride.co.za>"
LABEL description="ZipRide SA E-Hailing App"

# Remove default nginx content
RUN rm -rf /usr/share/nginx/html/*

# Copy built app
COPY dist/ /usr/share/nginx/html/
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Health check
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://localhost/ || exit 1

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
