# Website, delivery and discovery

The promotional site is a static website in the repository root (`index.html`,
`site-assets/`, `cdn/`, and `downloads/`). It uses the project's own WOFF2
fonts and requires no backend, third-party analytics, tracking scripts, Vercel,
or build step at request time. The live type tester uses local JavaScript; its
text input still works without JavaScript. The default CSS font face is served
from the site's own `cdn/` directory. Image sizes are kept modest, and the
font stylesheet uses Unicode-range subsets.

## GitHub Pages

Pages is configured for **main / root**. The production URL is
`https://zelvior.github.io/gridline-font/`. Changes in a PR branch or local
preview do **not** become the public site until merged into `main` and Pages has
completed its deployment. `.nojekyll` ensures the committed assets are served
as files without Jekyll rewriting. Paths are relative, so the site also works
under the project subpath. The static family ZIP in `downloads/` deliberately
contains only the currently built, experimental styles, ZLUL-1.0 license and existing-rights notices.

To update all tracked delivery files after changing font source or `VERSION`:

```sh
python scripts/sync_cdn.py
python -m unittest discover -s tests -v
```

Commit the resulting `cdn/` and `downloads/` changes. Tests compare the ZIP and
web assets to fresh deterministic builds. The manual release workflow also
checks both before it publishes a prerelease. For a local preview, run
`python -m http.server 8000` at the repository root. When using a remote
workspace, open its forwarded port rather than localhost.

## Delivery options

- **jsDelivr:** `https://cdn.jsdelivr.net/gh/zelvior/gridline-font@COMMIT_OR_TAG/cdn/gridline.css`
- **githack production CDN:** `https://rawcdn.githack.com/zelvior/gridline-font/COMMIT_OR_TAG/cdn/gridline.css`
- **GitHub Pages:** `https://zelvior.github.io/gridline-font/cdn/gridline.css` after the site is deployed.
- **Self-host:** build and extract `GridLine-Webfonts.zip`; keep its CSS and
  WOFF2 files together and enable CORS if they will be loaded cross-origin.

The CDN is a delivery mechanism, not permission for commercial use, modification,
redistribution, or sublicensing. See [licensing](licensing.md). Earlier GPL
grants and third-party terms remain applicable as described there.

Use a published full commit SHA or release tag for the first two; the literal
placeholder is not a usable URL. A Pages URL follows `main`, so it changes on
subsequent deployments and cannot be pinned to a commit. Choose a single
provider stylesheet. The website's copyable snippets use an immutable
**development** commit, not a stable release. After updating assets or the
license, first commit the regenerated files, then update the commit SHA in
`site-assets/site.js` to that asset commit and commit that change. Push both
commits together. CDN smoke checks compare both the current and example URLs
against the tracked files, including license and third-party notices.

The CDN workflow checks jsDelivr and githack at the pushed commit: exact bytes,
WOFF2 MIME and cross-origin headers. It also checks the exact commit used in the website snippets. A separate
`Verify deployed GitHub Pages` workflow checks site, download, stylesheet and
WOFF2 bytes, MIME and CORS on Pages builds (or manual dispatch). This cannot
run against the new site before this branch is merged and deployed; verify its
result after deployment. Availability and caching are controlled by each
provider, not guaranteed by this project.

## Search and AI discovery

The page has descriptive titles, a canonical URL, accessible headings, a real
FAQ, Open Graph/Twitter cards, a share image, `CreativeWork`/`WebSite`/`FAQPage`
structured data, and a sitemap at
`https://zelvior.github.io/gridline-font/sitemap.xml`. `llms.txt` is a concise,
optional machine-readable project summary; its adoption is not a standard or a
ranking guarantee. Claims and structured data match the visible page, including
the experimental status and ZLUL-1.0 terms. Search engines choose whether to
index content or show rich results; no metadata can guarantee ranking, traffic,
AI citations, or virality.

Once the site is live, the owner can verify it with their preferred search
engine tools and submit the sitemap. GitHub Pages project sites live beneath
`/gridline-font/`; a `robots.txt` at that path does **not** control crawling for
`zelvior.github.io`, whose robots file would need to live at the domain root.
Do not use the project-path robots file as a substitute for that setting.
Keep the canonical URL, schema, social image, and sitemap in sync if the domain
changes, and only add truthful search phrases relevant to the content.

### Suggested GitHub repository metadata

If the connected GitHub integration cannot edit repository settings, an owner
can add the following under the repository's **About** settings after the site
is live:

- Website: `https://zelvior.github.io/gridline-font/`
- Description: `Experimental futuristic geometric display font, designed and built solely by Zelvior in Pakistan.`
- Relevant topics: `font`, `typeface`, `typography`, `display-font`,
  `variable-font`, `futuristic-font`, `geometric-font`,
  `webfont`, `opentype`, `fonttools`, `github-pages`, `font-design`,
  `zelvior`, `pakistan`.

These are descriptive metadata, not a promise of increased ranking or virality.
