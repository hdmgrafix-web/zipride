#!/usr/bin/env python3
"""
ZipRide — Production Build Script
Produces: dist/index.html (self-contained, minified, gzipped stats)
          dist/zipride-deploy.zip (full deployment archive)
"""
import re, os, shutil, zipfile, gzip, json, hashlib
from datetime import datetime

SRC = '/mnt/user-data/outputs/zipride_extended.html'
DIST = '/home/claude/zipride-deploy/dist'
ZIP_OUT = '/mnt/user-data/outputs/zipride-deploy.zip'
BUILD_TIME = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')

# ── Minifiers ─────────────────────────────────────────────────────────────────
def minify_css(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.DOTALL)
    css = re.sub(r'[ \t]*([{}:;,>~+\[\]])[ \t]*', r'\1', css)
    css = re.sub(r';\}', '}', css)
    css = re.sub(r'[ \t]+', ' ', css)
    css = re.sub(r'\n+', '', css)
    return css.strip()

def minify_js(js):
    # Remove single-line comments (not inside strings, not URLs)
    js = re.sub(r'(?<!["\'])//(?![\s\S]*["\']).*', '', js)
    js = re.sub(r'/\*.*?\*/', '', js, flags=re.DOTALL)
    js = re.sub(r'[ \t]+', ' ', js)
    js = re.sub(r'\n[ \t]*', '\n', js)
    js = re.sub(r'\n{2,}', '\n', js)
    return js.strip()

def minify_html(html):
    # Remove HTML comments (but keep IE conditionals)
    html = re.sub(r'<!--(?!\[if).*?-->', '', html, flags=re.DOTALL)
    # Collapse whitespace between tags
    html = re.sub(r'>\s{2,}<', '> <', html)
    html = re.sub(r'\n\s*\n', '\n', html)
    return html.strip()

# ── Read source ────────────────────────────────────────────────────────────────
with open(SRC, 'r', encoding='utf-8') as f:
    raw = f.read()

raw_size = len(raw.encode('utf-8'))
print(f"Source: {raw_size/1024:.1f} KB")

# ── Extract parts ──────────────────────────────────────────────────────────────
css_match = re.search(r'<style>(.*?)</style>', raw, re.DOTALL)
js_match  = re.search(r'<script>(.*?)</script>', raw, re.DOTALL)

css_raw = css_match.group(1) if css_match else ''
js_raw  = js_match.group(1)  if js_match  else ''

css_min = minify_css(css_raw)
js_min  = minify_js(js_raw)

print(f"CSS:  {len(css_raw)/1024:.1f} KB → {len(css_min)/1024:.1f} KB  ({100-len(css_min)*100//max(len(css_raw),1)}% smaller)")
print(f"JS:   {len(js_raw)/1024:.1f} KB → {len(js_min)/1024:.1f} KB  ({100-len(js_min)*100//max(len(js_raw),1)}% smaller)")

# ── Rebuild HTML with minified parts ─────────────────────────────────────────
built = raw
built = built.replace(css_match.group(0), f'<style>{css_min}</style>')
built = built.replace(js_match.group(0),  f'<script>{js_min}</script>')
built = minify_html(built)

# Inject build metadata comment
build_meta = f'<!-- ZipRide v2.0.0 | Built {BUILD_TIME} | SA E-Hailing App -->\n'
built = build_meta + built

# ── Write dist files ───────────────────────────────────────────────────────────
os.makedirs(DIST, exist_ok=True)

dist_html = os.path.join(DIST, 'index.html')
with open(dist_html, 'w', encoding='utf-8') as f:
    f.write(built)
dist_size = os.path.getsize(dist_html)

# Gzip size estimate
gz_bytes = gzip.compress(built.encode('utf-8'), compresslevel=9)
print(f"HTML: {raw_size/1024:.1f} KB → {dist_size/1024:.1f} KB  (gzip: {len(gz_bytes)/1024:.1f} KB)")

# Hash for cache-busting
md5 = hashlib.md5(built.encode()).hexdigest()[:8]
print(f"Content hash: {md5}")

# ── Write separate CSS and JS files (for CDN / split serving) ─────────────────
with open(os.path.join(DIST, 'styles.min.css'), 'w') as f:
    f.write(css_min)
with open(os.path.join(DIST, 'app.min.js'), 'w') as f:
    f.write(js_min)

# ── Write Netlify / Vercel config files ───────────────────────────────────────
# netlify.toml
netlify_toml = '''[build]
  publish = "dist"

[[headers]]
  for = "/*"
  [headers.values]
    X-Frame-Options = "DENY"
    X-XSS-Protection = "1; mode=block"
    X-Content-Type-Options = "nosniff"
    Referrer-Policy = "strict-origin-when-cross-origin"
    Cache-Control = "public, max-age=3600"

[[headers]]
  for = "/index.html"
  [headers.values]
    Cache-Control = "public, max-age=0, must-revalidate"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
'''
with open('/home/claude/zipride-deploy/netlify.toml', 'w') as f:
    f.write(netlify_toml)

# vercel.json
vercel_json = {
    "version": 2,
    "builds": [{"src": "dist/**", "use": "@vercel/static"}],
    "routes": [
        {"src": "/(.*)", "dest": "/dist/index.html"}
    ],
    "headers": [
        {
            "source": "/(.*)",
            "headers": [
                {"key": "X-Content-Type-Options", "value": "nosniff"},
                {"key": "X-Frame-Options",         "value": "DENY"},
                {"key": "Cache-Control",            "value": "public, max-age=3600"}
            ]
        }
    ]
}
with open('/home/claude/zipride-deploy/vercel.json', 'w') as f:
    json.dump(vercel_json, f, indent=2)

# ── Write _redirects for Netlify SPA fallback ─────────────────────────────────
with open(os.path.join(DIST, '_redirects'), 'w') as f:
    f.write('/*  /index.html  200\n')

# ── Write robots.txt ──────────────────────────────────────────────────────────
with open(os.path.join(DIST, 'robots.txt'), 'w') as f:
    f.write('User-agent: *\nAllow: /\n')

# ── Write manifest.json (PWA) ─────────────────────────────────────────────────
manifest = {
    "name": "ZipRide",
    "short_name": "ZipRide",
    "description": "South Africa's fastest e-hailing service",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#1D9E75",
    "theme_color": "#1D9E75",
    "orientation": "portrait",
    "lang": "en-ZA",
    "icons": [
        {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}
    ],
    "categories": ["travel", "utilities"],
    "screenshots": []
}
with open(os.path.join(DIST, 'manifest.json'), 'w') as f:
    json.dump(manifest, f, indent=2)

# Inject PWA manifest link into HTML if not already there
if 'manifest.json' not in built:
    built = built.replace(
        '<meta name="viewport"',
        '<link rel="manifest" href="/manifest.json">\n<meta name="viewport"'
    )
    with open(dist_html, 'w', encoding='utf-8') as f:
        f.write(built)

# ── Write service worker (PWA offline support) ────────────────────────────────
sw = f'''// ZipRide Service Worker v2.0.0
const CACHE = 'zipride-v{md5}';
const ASSETS = ['/', '/index.html', '/styles.min.css', '/app.min.js', '/manifest.json'];

self.addEventListener('install', e => {{
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)));
  self.skipWaiting();
}});

self.addEventListener('activate', e => {{
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
  ));
  self.clients.claim();
}});

self.addEventListener('fetch', e => {{
  if (e.request.method !== 'GET') return;
  e.respondWith(
    caches.match(e.request).then(cached => {{
      const net = fetch(e.request).then(res => {{
        if (res.ok) caches.open(CACHE).then(c => c.put(e.request, res.clone()));
        return res;
      }});
      return cached || net;
    }})
  );
}});
'''
with open(os.path.join(DIST, 'sw.js'), 'w') as f:
    f.write(sw)

# ── Write .htaccess (Apache) ──────────────────────────────────────────────────
htaccess = '''Options -Indexes
<IfModule mod_rewrite.c>
  RewriteEngine On
  RewriteBase /
  RewriteRule ^index\\.html$ - [L]
  RewriteCond %{REQUEST_FILENAME} !-f
  RewriteCond %{REQUEST_FILENAME} !-d
  RewriteRule . /index.html [L]
</IfModule>
<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/css application/javascript
</IfModule>
<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/html "access plus 0 seconds"
  ExpiresByType text/css "access plus 1 hour"
  ExpiresByType application/javascript "access plus 1 hour"
</IfModule>
<IfModule mod_headers.c>
  Header set X-Content-Type-Options "nosniff"
  Header set X-Frame-Options "DENY"
  Header set X-XSS-Protection "1; mode=block"
</IfModule>
'''
with open(os.path.join(DIST, '.htaccess'), 'w') as f:
    f.write(htaccess)

# ── Write nginx.conf snippet ──────────────────────────────────────────────────
nginx = '''# ZipRide — nginx config snippet
server {
    listen 80;
    server_name yourdomain.co.za;
    root /var/www/zipride/dist;
    index index.html;

    gzip on;
    gzip_types text/html text/css application/javascript application/json;
    gzip_min_length 1000;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location ~* \\.(css|js|json|png|ico)$ {
        expires 1h;
        add_header Cache-Control "public";
    }

    add_header X-Frame-Options "DENY";
    add_header X-Content-Type-Options "nosniff";
    add_header X-XSS-Protection "1; mode=block";
}
'''
with open('/home/claude/zipride-deploy/nginx.conf', 'w') as f:
    f.write(nginx)

# ── Write docker-compose.yml ──────────────────────────────────────────────────
docker_compose = '''version: "3.8"
services:
  zipride:
    image: nginx:alpine
    container_name: zipride-app
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./dist:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    restart: unless-stopped
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.zipride.rule=Host(`yourdomain.co.za`)"
'''
with open('/home/claude/zipride-deploy/docker-compose.yml', 'w') as f:
    f.write(docker_compose)

# ── Write Dockerfile ──────────────────────────────────────────────────────────
dockerfile = '''FROM nginx:alpine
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
'''
with open('/home/claude/zipride-deploy/Dockerfile', 'w') as f:
    f.write(dockerfile)

# ── Write deploy scripts ──────────────────────────────────────────────────────
deploy_sh = '''#!/bin/bash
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
'''
deploy_path = '/home/claude/zipride-deploy/deploy.sh'
with open(deploy_path, 'w') as f:
    f.write(deploy_sh)
os.chmod(deploy_path, 0o755)

# ── Write package.json ────────────────────────────────────────────────────────
pkg = {
    "name": "zipride-sa",
    "version": "2.0.0",
    "description": "ZipRide – South African E-Hailing App",
    "private": True,
    "scripts": {
        "build":   "python3 build.py",
        "serve":   "npx serve dist -p 3000",
        "deploy":  "./deploy.sh netlify",
        "docker":  "./deploy.sh docker"
    },
    "keywords": ["e-hailing","rideshare","south-africa","pwa"],
    "engines": {"node": ">=18"},
    "devDependencies": {
        "serve": "^14.0.0"
    }
}
with open('/home/claude/zipride-deploy/package.json', 'w') as f:
    json.dump(pkg, f, indent=2)

# ── Write DEPLOY.md ───────────────────────────────────────────────────────────
deploy_doc = f'''# ZipRide — Deployment Guide

**Build:** `{BUILD_TIME}`  
**Version:** 2.0.0  
**Content hash:** `{md5}`

---

## ⚡ One-command deploys

### Netlify (recommended — free tier available)
```bash
# 1. Create account at netlify.com
# 2. Drag-and-drop the dist/ folder at app.netlify.com/drop
# OR via CLI:
npx netlify-cli deploy --prod --dir=dist
```

### Vercel
```bash
npx vercel --prod
# Follow prompts — select dist/ as output directory
```

### GitHub Pages
```bash
git init && git add . && git commit -m "ZipRide v2"
git branch -M main
git remote add origin https://github.com/youruser/zipride.git
git push -u origin main
# Enable Pages → Settings → Pages → Branch: main → /dist
```

### Docker (VPS / cPanel)
```bash
docker-compose up -d
# App runs at http://localhost:80
```

### cPanel / shared hosting (FTP)
1. Upload all files inside `dist/` to `public_html/`
2. The `.htaccess` handles routing automatically
3. Ensure mod_rewrite is enabled

### South African Hosts
| Host | Notes |
|------|-------|
| **Afrihost** | Upload `dist/` via cPanel File Manager |
| **Hetzner SA** | FTP or SSH — use `deploy.sh ftp` |
| **Web4Africa** | cPanel drag-and-drop |
| **AWS Cape Town** | S3 static site + CloudFront |

---

## 📦 Build output

| File | Size | Purpose |
|------|------|---------|
| `dist/index.html` | {dist_size/1024:.1f} KB | Main app (self-contained) |
| `dist/styles.min.css` | {len(css_min)/1024:.1f} KB | Extracted CSS |
| `dist/app.min.js` | {len(js_min)/1024:.1f} KB | Extracted JS |
| `dist/manifest.json` | ~0.5 KB | PWA manifest |
| `dist/sw.js` | ~1 KB | Service worker (offline) |
| `dist/_redirects` | ~0.1 KB | Netlify SPA routing |
| `dist/.htaccess` | ~0.5 KB | Apache routing |
| `dist/robots.txt` | ~0.1 KB | SEO |

---

## 🔒 Security headers (included)

- `X-Frame-Options: DENY`
- `X-Content-Type-Options: nosniff`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`

---

## 📱 PWA / Mobile install

The app ships with a Web App Manifest and Service Worker.  
Users on mobile can tap **"Add to Home Screen"** for a native-like install.

For a full native app, wrap with **Capacitor**:
```bash
npm install @capacitor/core @capacitor/cli
npx cap init ZipRide com.zipride.app
npx cap add android
npx cap add ios
npx cap copy
npx cap open android   # opens in Android Studio
```
'''
with open('/home/claude/zipride-deploy/DEPLOY.md', 'w') as f:
    f.write(deploy_doc)

print("\n✅ Build complete!")
print(f"   dist/index.html  → {dist_size/1024:.1f} KB")
print(f"   gzip estimate    → {len(gz_bytes)/1024:.1f} KB")
