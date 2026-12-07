#!/bin/bash
# ZipRide — Deploy Script
# Usage: ./deploy.sh [netlify|vercel|docker|ftp]

set -e
TARGET=${1:-netlify}
echo "🚗 ZipRide Deploy → $TARGET"

case $TARGET in
  netlify)
    echo "Deploying to Netlify..."
    npx netlify-cli deploy --prod --dir=dist
    ;;
  vercel)
    echo "Deploying to Vercel..."
    npx vercel --prod
    ;;
  docker)
    echo "Building Docker image..."
    docker build -t zipride-app:latest .
    docker-compose up -d
    echo "Running at http://localhost"
    ;;
  ftp)
    echo "FTP deploy — set FTP_HOST, FTP_USER, FTP_PASS env vars"
    lftp -c "open -u $FTP_USER,$FTP_PASS $FTP_HOST; mirror -R dist/ /public_html/"
    ;;
  *)
    echo "Unknown target: $TARGET"
    echo "Options: netlify | vercel | docker | ftp"
    exit 1
    ;;
esac
echo "✅ Deploy complete!"
