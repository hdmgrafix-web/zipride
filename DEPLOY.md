# ZipRide — Deployment Guide

**Build:** `2026-06-10T19:04:27Z`  
**Version:** 2.0.0  
**Content hash:** `bbffd00d`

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
git remote add origin https://github.com/hdmgrafix-web/zipride.git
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
| `dist/index.html` | 66.5 KB | Main app (self-contained) |
| `dist/styles.min.css` | 20.8 KB | Extracted CSS |
| `dist/app.min.js` | 18.9 KB | Extracted JS |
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
