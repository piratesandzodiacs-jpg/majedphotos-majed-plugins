# Moosa Mohsin TRD Garage — Claude plugins

Claude plugins customized for **Moosa Mohsin TRD Garage** (Al Maabilah Industrial, Muscat, Oman).

## `majed-video/` — Arabic video editing, garage edition

Based on [majed-video](https://github.com/majedphotos/video-ad-editor) v6.8.1 by Majed Alzaabi (MIT). What the garage edition adds:

| | |
|---|---|
| **Garage identity** | `video-ad-editor/references/garage-brand.md`: name, services, contact, Omani tone, OMR pricing rules. Every skill reads it first, so Claude never asks "what are your colors?" and never opens the setup page |
| **End card** | WhatsApp 98880043 · `@repair_painting_cars` · the garage's services as chips. It replaces the plugin's own ad, which otherwise shows at the end of every video |
| **Licence plates** | New `scripts/45_plate_cover.py` (`grid` / `cover` / `check`) covers plates with the garage's plate design, either fixed, keyframed or tracked. No video is delivered while a plate is readable |
| **Garage video types** | Before/after montage, chassis-straightening explainers, work reels with voiceover, and ready-made hook ideas |
| **Style from a reel** | New `style-from-reel` skill + `scripts/47_reel_style.py`: send a reel you like, it reads its look (colour grade, cut pace, blur transitions, watermark, end card), saves it to `video-ad-editor/reel-styles/` by name, and applies it to the garage's footage with the garage handle and WhatsApp. First saved style: `golden-desert` |
| **Updates** | Claude no longer offers to auto-update from upstream, because that would wipe the garage edition. New upstream versions get merged here instead |

### Still needed (ask once, then saved on the device)
- ~~Garage logo~~ ✅ bundled in `video-ad-editor/brand/` (square `logo.png` for the engine, `logo-wide.png` for covers); colors extracted from it
- ~~Plate-cover design~~ ✅ `video-ad-editor/brand/plate-cover.png`
- Confirm the colors taken from the plate design and logo (black `#0B0B0C`, gold `#F2C331`, white `#F5F5F5`, crimson `#A8261F`)

### Install
Zip the `majed-video/` folder and upload it in claude.ai → Settings → Plugins (replacing the current *majed-video* upload). Or add this repo as a marketplace in Claude Code.

## `garage-montage/` — the garage's fixed editing system

The owner's rules plus the tools that apply them: plate cover, lettering, car logo from behind the roof, and the fog ending. Start at `skills/garage-montage/SKILL.md`.

## Everything else in this repository

Merged from the owner's other repositories and branches in December 2026.

| Folder | What it is |
|---|---|
| `exports/` | Older reels, posters and stickers, with the scripts that made them (from `video-ad-editor`) |
| `garage/` | First version of the garage kit: end card, titles, plate tracker (from `video-ad-editor`, kept for reference) |
| `sticker/`, `trd-logo/`, `logo-cuts/`, `logo-reveals/` | 3D stickers, TRD logo spins and car logo reveals |
| `benz-scene/`, `bmw-scene/`, `gtr-scene/`, `lexus-nx350-story/`, `garage-reel/`, `dot-film/` | Scenes and reels |
| `tct-reel/` | Top Colours Trading reel and Instagram posts |
| `.claude/skills/` | Skills Claude loads when it works in this repository |

**B Studio** is not copied here: its licence forbids putting it inside another project. Install it from its own page: https://github.com/bassam-pt95/edit-studio

## `site-security/` — website security audit and hardening

One skill, 27 checks, with an Arabic report ranked by severity. Say "افحص أمان موقعي", "مراجعة أمنية كاملة", or a check number ("سوّ الفحص 12").

| | |
|---|---|
| **Code** | Login & sessions & 2FA, secrets in code, database access rules (RLS), password hashing, server-side form validation, XSS, admin authorization, security event log & alerts, SQL injection, public vs secret env vars, rate limiting, CSRF, password reset, file uploads, server-side prices & payment webhooks, debug mode, vulnerable and unused dependencies |
| **Live site** | HTTPS redirect & HSTS, security headers, cookie flags, CORS, exposed files (`.env`, `.git`, backups), admin pages without login, error-page leaks, login rate limit |
| **Git history** | Every secret ever committed on every branch, even if deleted later, and how to rotate each one |
| **Safe pen-test** | Owner's site only, test accounts only, no deletes, no real payments, at most 10 requests per endpoint |

Scripts (Python 3, standard library only, read-only):
- `skills/site-security/scripts/scan-secrets.py <dir> [--history] [--json]`: prints only the first 4 characters of any secret.
- `skills/site-security/scripts/probe-site.py https://your-domain [--admin-paths "..."] [--rate <login-url> --email <test-account>]`

### Install
In Claude Code: `/plugin marketplace add piratesandzodiacs-jpg/majedphotos-majed-plugins`, then `/plugin install site-security@trd-garage-plugins`. On claude.ai: zip the `site-security/` folder and upload it in Settings → Plugins.
