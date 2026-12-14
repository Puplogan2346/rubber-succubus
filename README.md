# Rubber Succubus

The website for [rubbersuccubus.com](https://rubbersuccubus.com) — a React + Vite static single-page app with the Obsidian Silk dark-luxury design. Pages: Home, Services, Portfolio, FAQ, Events, Connect, Checkout, behind an 18+ age gate.

## Launch status

Netlify serves [rubbersuccubus.com](https://rubbersuccubus.com). The Netlify subdomain is [rubbersuccubus.netlify.app](https://rubbersuccubus.netlify.app).

Services accept quote requests by email until payment links are configured. The portfolio shows published media and events appear when marked live. The newsletter appears once its signup integration is configured. Review the documents in `client/src/config/legal.ts` before marking them ready for publication.

## Development

Requires Node `>=22.12.0` (Node 22 LTS) and `pnpm` 10.

```bash
pnpm install    # install dependencies
pnpm dev        # dev server at http://localhost:5173
pnpm typecheck  # TypeScript check
pnpm test       # unit tests (Vitest)
pnpm build      # production build → dist/public
pnpm verify     # typecheck + test + build
pnpm preview    # serve the production build locally
```

## Editing your content

**Everything you'd want to change lives in one file: [`client/src/config/site-content.json`](client/src/config/site-content.json).**

| What | Where in `site-content.json` |
|---|---|
| Name, tagline, email, social handle | `brand` |
| Services, descriptions, **prices** | `services` |
| FAQ questions and answers | `faqItems` |
| Upcoming events | `upcomingEvents` |
| Gallery photos/videos | `galleryItems` |
| Social media links (set `live: true` + real URL to activate a tile) | `socialLinks` |
| Announcement/countdown banner (set `message`, optional `targetDate`) | `announcement` |
| Fan/client testimonials on Home (section hidden while empty) | `testimonials` |
| Commissions status chip in the nav (`open` / `waitlist` / `closed`) | `commissions` |
| "The Vault" teaser on Home (unlocked to OnlyFans; clear `url` to hide) | `vault` |
| Welcome gift email unlock on Home and Connect | `welcomeGift` |
| Themed content days on Events ("Rubber Friday") | `themedDays` |
| Marquee ticker words on Home | `tickerWords` |
| Payment links / Formspree / Newsletter / Google Calendar / GA4 / Plausible | `integrations` |

Pages contain layout only — you shouldn't need to touch them for content updates.

### Adding your photos

1. **Strip EXIF/XMP metadata first** (GPS location, camera serial number, capture timestamps) before committing any photo to this public repository — e.g. `exiftool -all= photo.jpg`, ImageOptim, or exporting without metadata in Squoosh/Photoshop.
2. Drop cleaned image files into `client/public/gallery/` (WebP or JPEG, ideally ≤ 500 KB each).
3. In `site-content.json`, give a `galleryItems` entry a `src` and `alt`:
   ```json
   { "id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/gallery/latex-01.webp", "alt": "Black latex catsuit, studio shot", "caption": "Studio session" }
   ```
4. Commit and push — the site redeploys automatically.

Tiles without a `src` stay hidden. For video, `src` is a thumbnail image and `href` links out to wherever the clip is hosted.

## Activating integrations

Each integration is off until you replace its `YOUR_...` placeholder (or empty value) in the `integrations` section of `site-content.json`. Until then, forms fall back to opening the visitor's email app addressed to you, and an unconfigured calendar stays hidden.

- **Payment links (`stripePaymentLinks`)** — **Adult-content warning:** Stripe and PayPal prohibit adult content and can freeze funds or terminate creator accounts. The `stripePaymentLinks` JSON key is preserved for backwards compatibility and accepts any hosted checkout or invoice URL from an adult-friendly processor or creator platform (e.g., OnlyFans / JustFor.Fans custom tips, CCBill, Segpay, Epoch, Paxum, Cosmo Payment, or Throne for gifts).
- **Contact form (Formspree)** — create a form at [formspree.io](https://formspree.io) and paste the form ID (looks like `xabcdefg`) into `formspreeFormId`.
- **Newsletter (`mailchimpActionUrl`)** — **Adult-content warning:** Mailchimp's Acceptable Use Policy prohibits sexually explicit content and suspends adult lists. Consider an adult-friendly email provider (e.g., Buttondown or EmailOctopus — verify their current AUP and keep emails SFW) or platform-native broadcast channels (Telegram / OnlyFans mass DMs). If you configure a non-Mailchimp form action origin in `mailchimpActionUrl`, add that domain to `connect-src` and `form-action` in `netlify.toml`.
- **Events calendar** — Google Calendar → Settings → Integrate calendar; copy the embed `src` URL into `googleCalendarEmbedSrc`.
- **Analytics — Google Analytics (GA4)** — set `integrations.gaMeasurementId` (e.g. `"G-XXXXXXXXXX"`) in `client/src/config/site-content.json`. `Analytics.tsx` loads GA4 automatically in a CSP-safe way **only after** a visitor confirms the 18+ age gate — do not paste inline scripts into `client/index.html`.
- **Analytics — Plausible (optional, cookieless)** — set `integrations.plausibleDomain` (e.g. `"rubbersuccubus.com"`, bare hostname with no `https://` or path) in `client/src/config/site-content.json`. `Analytics.tsx` injects `https://plausible.io/js/script.js` with `data-domain` in a CSP-safe way (`https://plausible.io` is already allowlisted in `netlify.toml`) **only after** 18+ confirmation. Note: Plausible Cloud's newer onboarding flow shows per-site `pa-*.js` snippets by default, while `script.js` + `data-domain` remains supported for standard SPA tracking.

## Deployment

### Netlify (production)

Netlify is the primary production host. `netlify.toml` pins Node 22, runs `pnpm install --frozen-lockfile && pnpm run build`, publishes `dist/public`, configures SPA redirects and cache headers, and serves strict privacy and security headers (`Referrer-Policy: no-referrer`, `Permissions-Policy`, and `Content-Security-Policy`). Import the repo at [netlify.com](https://netlify.com) and it works as-is.

### CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs `pnpm install --frozen-lockfile`, `pnpm typecheck`, `pnpm test`, `pnpm build`, and `pnpm audit --audit-level=high` automatically on pushes to `main` and pull requests. High and critical dependency advisories fail CI; the security audit runs after the application checks so an advisory does not hide their results.

### GitHub Pages (manual fallback)

[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) is configured for manual `workflow_dispatch` runs only (triggered from the GitHub Actions tab; runs `pnpm typecheck`, `pnpm test`, and `pnpm build` before deploying) so pushes to `main` stay green while Netlify serves production.

One-time setup if switching to GitHub Pages: repo **Settings → Pages → Source → "GitHub Actions"**. The custom domain is set by `client/public/CNAME` (`rubbersuccubus.com`); point your registrar's DNS at GitHub Pages per the [docs](https://docs.github.com/pages/configuring-a-custom-domain-for-your-github-pages-site). The workflow copies `index.html` to `404.html` so deep links (e.g. `/services`) load the app.

## Notes

- This is a client-rendered SPA: per-page titles, descriptions, canonical links, and social tags are updated in the browser, while crawlers that don't run JavaScript see the static tags in `client/index.html`. If SEO becomes a priority, prerendering is the next step.
- The age-gate choice is stored in `localStorage` (`rs-age-verified`), so visitors confirm once. `/privacy`, `/terms`, and `/2257` remain directly accessible without blocking behind the age gate for compliance review.
- Planning and research notes live in [`docs/`](docs/).

### Ideas for later

Already built and ready to populate in `site-content.json`: testimonials/fan-wall section, announcement/countdown banner, real gallery pipeline (drop EXIF-stripped images in `client/public/gallery/` and list them in `site-content.json`), and themed days. Future ideas from the research notes: merch teaser, gear/lifestyle journal, and fan polls.
