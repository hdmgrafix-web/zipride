# 🚗 ZipRide SA — Deployment Package

South Africa's fastest e-hailing app. Production-ready, self-contained, no backend required.

## Quick Deploy

| Platform | Command |
|----------|---------|
| **Netlify** (drag & drop) | Upload the `dist/` folder at app.netlify.com/drop |
| **Netlify CLI** | `npx netlify-cli deploy --prod --dir=dist` |
| **Vercel** | `npx vercel --prod` |
| **GitHub Pages** | Push repo → Settings → Pages → `/dist` |
| **Docker / VPS** | `docker-compose up -d` |
| **cPanel / FTP** | Upload `dist/` contents to `public_html/` |

## Package Contents

```
dist/           ← Upload THIS folder to your host
  index.html    ← Full app (self-contained, minified)
  styles.min.css
  app.min.js
  manifest.json ← PWA install support
  sw.js         ← Offline service worker
  _redirects    ← Netlify SPA routing
  .htaccess     ← Apache SPA routing
  robots.txt

netlify.toml    ← Netlify config + security headers
vercel.json     ← Vercel config
nginx.conf      ← nginx config snippet
Dockerfile      ← Docker image
docker-compose.yml
deploy.sh       ← One-command deploy script
build.py        ← Rebuild script (python3 build.py)
DEPLOY.md       ← Full deployment guide
```

See **DEPLOY.md** for full instructions including SA hosting providers (Afrihost, Hetzner, Web4Africa).
