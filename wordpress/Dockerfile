FROM php:8.2-fpm-alpine

# Install system deps and PHP extensions needed by WordPress
RUN apk add --no-cache \
    nginx \
    supervisor \
    curl \
    libpng-dev \
    libzip-dev \
    imagemagick-dev \
    && docker-php-ext-install \
    mysqli \
    pdo_mysql \
    gd \
    opcache \
    zip \
    && docker-php-ext-enable opcache

# Copy optimized PHP config
COPY php.ini /usr/local/etc/php/conf.d/wp.ini
COPY opcache.ini /usr/local/etc/php/conf.d/opcache.ini

# WordPress
ENV WORDPRESS_VERSION 6.5
ENV WORDPRESS_SHA1 abc123placeholder

RUN set -ex; \
    curl -o wordpress.tar.gz -fSL "https://wordpress.org/wordpress-${WORDPRESS_VERSION}.tar.gz"; \
    tar -xzf wordpress.tar.gz -C /usr/src/; \
    rm wordpress.tar.gz; \
    chown -R www-data:www-data /usr/src/wordpress

# Nginx config
COPY nginx.conf /etc/nginx/nginx.conf
COPY wp-site.conf /etc/nginx/conf.d/default.conf

# Supervisor to run both php-fpm and nginx
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Health check endpoint
COPY wp-health.php /usr/src/wordpress/wp-health.php

WORKDIR /usr/src/wordpress

EXPOSE 80

CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
