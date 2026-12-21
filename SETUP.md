# Manual setup steps (accounts only a human can create)

The site itself is fully automated: `python3 tools/build_site.py` → `rsync -a --delete site/ docs/` → commit → push → GitHub Pages builds.

These three steps need the owner's accounts and cannot be automated:

## 1. Google Search Console (search.google.com/search-console)

1. Open https://search.google.com/search-console (logged in as the site owner).
2. Click **Add a website** (URL-prefix property).
3. Paste: `https://williamsisaacmann.github.io/psychology-library/` → **Continue**.
4. Choose **HTML file** verification → download the `google<code>.html` file.
5. Drop that file into `docs/` (so it is served at the site root), commit and push.
6. Click **Verify**. Then submit `sitemap.xml` under Sitemaps.

## 2. Analytics (GoatCounter - free, cookie-free)

1. Sign up at https://www.goatcounter.com/signup (email + a site code).
2. Tell the agent the site code (or edit `GOATCOUNTER_CODE` in `tools/build_site.py` yourself).
3. Rebuild and push - the count script appears on every page.

## 3. Custom domain (only when one is bought)

1. Buy a domain (e.g. Cloudflare Registrar, Namecheap - ~$10/year for a .com).
2. Write the bare domain into `docs/CNAME` (e.g. `conceptlibrary.com`).
3. In the registrar's DNS: `CNAME` record for `www` → `williamsisaacmann.github.io`; `A`/`ALIAS` for the apex → GitHub Pages IPs (or use the registrar's redirect).
4. Repo settings → Pages → confirm the custom domain, enable HTTPS.

Never commit a `CNAME` file before the domain exists - Pages would stop serving the site.
