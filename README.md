# Rubber Succubus

The website for [rubbersuccubus.com](https://rubbersuccubus.com) — a React + Vite static single-page app with the Obsidian Silk dark-luxury design. Pages: Home, Services, Portfolio, FAQ, Events, Connect, Checkout, behind an 18+ age gate.

## Launch status

Netlify serves [rubbersuccubus.com](https://rubbersuccubus.com). The Netlify subdomain is [rubbersuccubus.netlify.app](https://rubbersuccubus.netlify.app).

Services accept quote requests by email until payment links are configured. The portfolio shows published media and events appear when marked live. The newsletter appears once its signup integration is configured. Review the documents in `client/src/config/legal.ts` before marking them ready for publication.

## Development

```bash
pnpm install   # install dependencies
pnpm dev       # dev server at http://localhost:5173
pnpm build     # production build → dist/public
pnpm preview   # serve the production build locally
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
| "The Vault" teaser on Home (set `url` to your OnlyFans/paid page) | `vault` |
| Themed content days on Events ("Rubber Friday") | `themedDays` |
| Marquee ticker words on Home | `tickerWords` |
| Stripe / Formspree / Mailchimp / Google Calendar | `integrations` |

Pages contain layout only — you shouldn't need to touch them for content updates.

### Adding your photos

1. Drop image files into `client/public/gallery/` (WebP or JPEG, ideally ≤ 500 KB each).
2. In `site-content.json`, give a `galleryItems` entry a `src` and `alt`:
   ```json
   { "id": 1, "type": "photo", "aspect": "aspect-[3/4]", "src": "/gallery/latex-01.webp", "alt": "Black latex catsuit, studio shot", "caption": "Studio session" }
   ```
3. Commit and push — the site redeploys automatically.

Tiles without a `src` stay hidden. For video, `src` is a thumbnail image and `href` links out to wherever the clip is hosted.

## Activating integrations

Each integration is off until you replace its `YOUR_...` placeholder in the `integrations` section of `site-content.json`. Until then, forms fall back to opening the visitor's email app addressed to you, and an unconfigured calendar stays hidden.

- **Stripe payments** — create a [payment link](https://dashboard.stripe.com/payment-links) per service and paste each URL into `stripePaymentLinks`.
- **Contact form (Formspree)** — create a form at [formspree.io](https://formspree.io) and paste the form ID (looks like `xabcdefg`) into `formspreeFormId`.
- **Newsletter (Mailchimp)** — Audience → Signup forms → Embedded forms; copy the `action="..."` URL into `mailchimpActionUrl`.
- **Events calendar** — Google Calendar → Settings → Integrate calendar; copy the embed `src` URL into `googleCalendarEmbedSrc`.
- **Analytics** — add your provider's snippet to `client/index.html` (e.g. the [GA4 gtag snippet](https://support.google.com/analytics/answer/9304153) with your `G-...` ID) just before `</head>`.

## Deployment

### GitHub Pages (alternative)

The optional GitHub Pages workflow runs on pushes to `main` via [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml).

One-time setup: repo **Settings → Pages → Source → "GitHub Actions"**. The custom domain is set by `client/public/CNAME` (`rubbersuccubus.com`); point your registrar's DNS at GitHub Pages per the [docs](https://docs.github.com/pages/configuring-a-custom-domain-for-your-github-pages-site).

The workflow copies `index.html` to `404.html` so deep links (e.g. `/services`) load the app.

### Netlify (production)

`netlify.toml` is configured with the right publish directory (`dist/public`) and SPA redirects — import the repo at [netlify.com](https://netlify.com) and it works as-is.

## Notes

- This is a client-rendered SPA: per-page titles are set in the browser, but crawlers that don't run JavaScript see the static tags in `client/index.html`. If SEO becomes a priority, prerendering is the next step.
- The age-gate choice is stored in `localStorage` (`rs-age-verified`), so visitors confirm once.
- Planning and research notes live in [`docs/`](docs/).

### Ideas for later

From the research notes, in rough priority order: testimonials/fan-wall section, content-drop countdown, real gallery pipeline (drop images in `client/public/gallery/` and list them in `site-content.json`), content calendar, merch teaser.
