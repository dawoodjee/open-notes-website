### Open Notes Website

The website for [Notes](https://github.com/dawoodjee/notes): a
local-first, end-to-end encrypted notes app. Four pages (`/open-notes`,
`/apple`, `/privacy`, `/terms`), built in [Frappe Builder](https://github.com/frappe/builder)
and shipped with this app.

### Requirements

- Frappe **v16**
- Frappe Builder **v1.34.0**, pinned. Builder v1.35.0 (released 2026-09-30)
  imports `@framework/ui/telemetry`, a module Frappe v16 doesn't have, so its
  frontend won't build on v16. Move off the pin once a Builder release builds
  against v16 again.

### Install

```bash
bench get-app --branch v1.34.0 https://github.com/frappe/builder
bench get-app https://github.com/dawoodjee/open-notes-website
bench --site <site> install-app open_notes_website
```

Installing pulls in Builder if the site doesn't have it (`required_apps`), and
Builder's own install hook imports the pages from `builder_files/`, with their
colour tokens and data scripts.

**Restart the bench processes after installing** (`bench restart` in
production, or stop and re-run `bench start` in development). Processes started
before the app existed can't import it; the scheduler crashes on its first run
and, under `bench start`, takes every other process down with it.

**Make it the home page** (optional, and deliberately not automatic, so it can't
take over an existing site's home page): Builder Settings → Home Page →
`open-notes`.

### Settings

Desk → **Open Notes Website Settings**. Both links stay hidden until set, so the
page never ships a dead link, and the cards in the hero change with
them:

- **Web App URL**: wherever the hosted web app lives (e.g. `https://web.notes.casa`).
- **Android Download URL**: `https://github.com/dawoodjee/notes/releases/latest`
  once a release with the APK attached exists.
- **Google Analytics Measurement ID** and **Microsoft Clarity Project ID**:
  website analytics. Both empty (the default) means no analytics script, no
  consent banner and no location lookup. Saving checks each ID's format,
  because they're written into a script on every page.

#### The numbers page

`/numbers` (System Managers only) answers one question: is Notes working? It
reads one table, **Notes Daily Total**: a day, what was counted, how many.

- **Visits and clicks** come from our own counter (`numbers/count.py`). It sets
  no cookie and saves nothing about a visitor. Builder's own charts (Settings →
  Analytics) read the same visits. Builder's fingerprinting script is kept off
  by `website_context` in `hooks.py`: leave that there.
- **Downloads** come from GitHub's public counts, every six hours.
- **Accounts** come from the sync server's `product-totals` function, as counts
  only. Set its address and secret in the site's config, or leave them out and
  the page says it has heard nothing:

  ```bash
  bench --site <site> set-config notes_totals_url https://<project>.supabase.co/functions/v1/product-totals
  bench --site <site> set-config notes_totals_secret <the function's NUMBERS_SECRET>
  ```

- **Weekly counts** come from the app, from people who said yes
  (`numbers/app.py`, worked out in `numbers/app_story.py`). A message has no ID.
  It is split into separate totals on arrival, dated to that week's Monday, and
  rows carry no real time, so nothing shows which parts came together. The web
  server takes the sender's address off first: `location = /count` in
  `deploy/web-app.nginx.conf`. Both halves are needed for the promise on
  `/privacy`.

To add to the weekly message, change what people are told before what is sent:
the privacy page, then `Message` in the notes repo's `lib/counts/diary.ts`, then
`FIELDS` and `parts()` in `numbers/app.py`. Publish the website before the app: a
message with a field this site doesn't know is thrown away. A new feature name is
gentler. Until `FEATURES` has it, only that word is dropped.

To count something new, call `totals.add(day, "what", "detail")`. To share a
link you can measure, make it on the page, under **Share Notes**. The places
offered are `SHARE` in `www/numbers.py`.

**The same numbers in three places**, all private to System Managers:

| Where | For |
|---|---|
| `/numbers` | A ten-second look, on a phone |
| Desk → Notes Numbers | The full story, with trends |
| Insights → Is Notes working? | Your own questions |

`numbers/story.py` works the sums out for the first two. `numbers/desk.py` hands
them to Desk's cards and charts. Insights reads `Notes Daily Total` itself, and a
test checks that it agrees with the page.

To add a number: save it with `totals.put()`, add it to `story()`, then show it in
`www/numbers.html` and `FIGURES` in `numbers/desk.py`, with a Number Card.

Insights is optional. The site works without it, but the Insights links in Desk
lead nowhere until it is installed. Its dashboard is a file here
(`insights_workbook/`), loaded on migrate, so change it on a developer site: a
change made on the live site is refused. "Last 29 days, including the current
one" is on purpose: Insights' "last 30 days" leaves today out.

Installing or updating Insights on the live server: build its screens on a Mac
(Node 24, about 1.5 GB of memory) and copy them over. The build writes to two
places and git ignores both, so copy both: `insights/public/{dist,frontend}` and
`insights/www/_insights.html`. Without the second, `/insights` is a 404 and
nothing is logged. Pack with `COPYFILE_DISABLE=1 tar`, or macOS adds a `._` file
beside every real one. Add the app's files and restart the site's processes
before `install-app`: a running process can't load an app it hasn't seen.

#### How analytics consent works

`public/js/analytics.js` loads Google Analytics and Clarity and shows the banner.
The top of that file says who is asked first, and what loads before they answer.
`templates/includes/on_analytics.html` puts it on these pages when an ID is set.
The privacy page describes the same rules, so change them together.

Test it, with every outside address faked:

```bash
node web_tests/analytics.mjs <folder that has node_modules/playwright>
```

**The other sites on the bench** (adam.dawoodjee.com with Road Rager, and
mii.bantoo.app) use the same file. `deploy/other_sites/put.py` puts the tag and a
privacy page on them, and `--undo` takes both off. This is temporary: it moves to
the shared analytics app when that exists.

### Hosting the web app beside the site

The web app isn't served by Frappe: it's a static folder (the notes repo's
`npm run build:web` output) on its own subdomain, with a standalone nginx server
block in `deploy/web-app.nginx.conf`. Fill in its five placeholders and put it
in `/etc/nginx/conf.d/`. Bench never writes that file, so `bench setup nginx`
leaves it alone.

### Editing the page

Edit it in Builder (`/builder`). On a bench with `developer_mode` on, every save
re-exports the page into this app's `builder_files/`: commit that, and
`bench migrate` or `install-app` carries it to other sites. Edits made on a
production site stay in that site's database only.

Colours are Builder Tokens (`on-bg`, `on-text`, `on-muted`, `on-accent`, …),
each with a light and a dark value, so dark mode follows the visitor's system.

The page's head HTML holds the only CSS blocks can't express: the system font
stack (Builder treats a block's font as a Google Font to download), and
the code blocks on `/apple`.

### Known Builder behaviour

- Builder renders paragraph blocks as `<div>` (it does this on purpose, because
  a `<p>` inside a `<p>` is invalid HTML). Headings stay real `h1`–`h3`.
- Builder's page template always adds `preconnect` hints to
  `fonts.googleapis.com` and `fonts.gstatic.com`. This page loads nothing from
  them, but a browser may still open a connection.

### License

MIT
