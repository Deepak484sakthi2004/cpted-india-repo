#!/bin/bash
# deploy/setup.sh
# =====================================
# Full server setup script for Ubuntu 22.04 LTS
# Run as root: bash deploy/setup.sh
# =====================================
set -euo pipefail

APP_USER="elearn"
APP_DIR="/opt/elearn"
DOMAIN="${DOMAIN:-yourdomain.com}"
DB_NAME="elearn_db"
DB_USER="elearn_user"
DB_PASS="${DB_PASS:-$(openssl rand -hex 16)}"

echo "================================================"
echo " E-Learning Platform — Production Setup"
echo "================================================"

# 1. System packages
echo "[1/8] Installing system packages..."
apt-get update -qq
apt-get install -y -qq \
    python3.11 python3.11-venv python3-pip \
    postgresql postgresql-contrib \
    nginx certbot python3-certbot-nginx \
    git curl htop ufw

# 2. Create app user (non-root)
echo "[2/8] Creating app user..."
id -u $APP_USER &>/dev/null || useradd -r -s /bin/bash -m -d $APP_DIR $APP_USER

# 3. PostgreSQL setup
echo "[3/8] Configuring PostgreSQL..."
systemctl enable postgresql --now

sudo -u postgres psql <<SQL
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$DB_USER') THEN
        CREATE USER $DB_USER WITH PASSWORD '$DB_PASS';
    END IF;
END
\$\$;
CREATE DATABASE IF NOT EXISTS $DB_NAME OWNER $DB_USER;
GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;
SQL

echo "  DB Password: $DB_PASS  (save this!)"

# 4. Deploy application
echo "[4/8] Deploying application..."
mkdir -p $APP_DIR
cp -r . $APP_DIR/
chown -R $APP_USER:$APP_USER $APP_DIR

# Create virtualenv and install deps
sudo -u $APP_USER bash -c "
    cd $APP_DIR
    python3.11 -m venv venv
    venv/bin/pip install --upgrade pip -q
    venv/bin/pip install -r requirements.txt -q
"

# 5. Environment file
echo "[5/8] Creating .env..."
if [ ! -f "$APP_DIR/.env" ]; then
    JWT_ACCESS=$(openssl rand -hex 32)
    JWT_REFRESH=$(openssl rand -hex 32)

    cat > "$APP_DIR/.env" << EOF
APP_ENV=production
DEBUG=false
DATABASE_URL=postgresql+asyncpg://$DB_USER:$DB_PASS@localhost:5432/$DB_NAME
JWT_ACCESS_SECRET=$JWT_ACCESS
JWT_REFRESH_SECRET=$JWT_REFRESH
JWT_ACCESS_EXPIRE_MINUTES=60
JWT_REFRESH_EXPIRE_DAYS=30
PAYMENT_PROVIDER=razorpay
PAYMENT_KEY_ID=CHANGE_ME
PAYMENT_KEY_SECRET=CHANGE_ME
PAYMENT_WEBHOOK_SECRET=CHANGE_ME
CORS_ORIGINS=["https://$DOMAIN"]
ALLOWED_HOSTS=["$DOMAIN","www.$DOMAIN"]
LOG_LEVEL=INFO
LOG_FORMAT=json
EOF
    chmod 600 "$APP_DIR/.env"
    chown $APP_USER:$APP_USER "$APP_DIR/.env"
fi

# 6. Run migrations
echo "[6/8] Running database migrations..."
sudo -u $APP_USER bash -c "
    cd $APP_DIR
    source .env
    export $(grep -v '^#' .env | xargs)
    venv/bin/alembic upgrade head
"

# 7. Systemd service
echo "[7/8] Installing systemd service..."
cp deploy/systemd/elearn.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable elearn
systemctl start elearn
systemctl status elearn --no-pager

# 8. Nginx + SSL
echo "[8/8] Configuring Nginx..."
mkdir -p /var/log/elearn
chown $APP_USER:$APP_USER /var/log/elearn

# Add rate limiting to nginx.conf http block
if ! grep -q "limit_req_zone.*api" /etc/nginx/nginx.conf; then
    sed -i '/http {/a \    limit_req_zone $binary_remote_addr zone=api:10m rate=30r/s;\n    limit_req_zone $binary_remote_addr zone=auth:10m rate=5r/s;' /etc/nginx/nginx.conf
fi

# Install site config
sed "s/yourdomain.com/$DOMAIN/g" deploy/nginx/elearn.conf \
    > /etc/nginx/sites-available/elearn
ln -sf /etc/nginx/sites-available/elearn /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

nginx -t
systemctl reload nginx

# SSL certificate
echo "Obtaining SSL certificate for $DOMAIN..."
certbot --nginx -d "$DOMAIN" -d "www.$DOMAIN" \
    --non-interactive --agree-tos --email "admin@$DOMAIN" \
    --redirect || echo "SSL setup failed — run certbot manually"

# Firewall
ufw allow 'Nginx Full'
ufw allow ssh
ufw --force enable

echo ""
echo "================================================"
echo " Setup complete!"
echo " App: https://$DOMAIN"
echo " Health: https://$DOMAIN/health"
echo " Logs: journalctl -u elearn -f"
echo " DB Password saved to: $APP_DIR/.env"
echo "================================================"