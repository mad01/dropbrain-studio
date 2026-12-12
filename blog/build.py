#!/usr/bin/env python3
"""
Blog build script for dropbrain.io
Converts markdown posts in _posts/ to static HTML in the shared site layout
(/assets/site.css) and writes the latest-posts block of the home page.
Only dependency: markdown (auto-installed if missing).
"""

import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from pathlib import Path

try:
    import markdown
except ImportError:
    import subprocess
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--user', 'markdown'])
    except subprocess.CalledProcessError:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install',
                               '--break-system-packages', 'markdown'])
    import markdown

BLOG_DIR = Path(__file__).resolve().parent
POSTS_DIR = BLOG_DIR / '_posts'
SITE_ROOT = BLOG_DIR.parent
SITE_URL = 'https://dropbrain.io'

HOME_PAGE = SITE_ROOT / 'index.html'
HOME_START_MARKER = '<!-- latest-posts:start'
HOME_END_MARKER = '<!-- latest-posts:end -->'
HOME_LATEST_COUNT = 5

WORDS_PER_MINUTE = 220
MIN_TAG_POSTS = 2      # tags used by fewer posts stay out of the filter menu
ROW_TAGS_SHOWN = 2

# ── Shared page parts ───────────────────────────────────────────────────────
# Reset, header, nav, footer and the two-column shell come from
# /assets/site.css; the palette comes from /assets/theme.css.

SHARED_CSS = """\
[hidden] { display: none !important; }

.mono-label {
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 400;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-muted);
}
"""

SITE_HEADER = """\
        <header class="site-header">
            <a href="/" class="wordmark">dropbrain<span>.studio</span></a>
            <nav class="site-nav">
                <a href="/">Apps</a>
                <a href="/blog/" aria-current="page">Blog</a>
                <a href="/support.html">Support</a>
            </nav>
        </header>"""

SITE_FOOTER = """\
        <footer class="site-footer">
            <p>&copy; 2026 dropbrain</p>
            <div>
                <p>All apps: zero tracking, zero ads, your data stays yours.</p>
                <p><a href="/support.html">Support</a></p>
            </div>
        </footer>"""

# ── Post page ───────────────────────────────────────────────────────────────
# Top: title, lead and meta line in the right column. Below: a sticky
# sidebar (h2 headings, read progress, reading time) and the article.

POST_CSS = """\
/* ── Top block ── */
.post-head { padding: 72px 0 48px; }
.back { padding-top: 6px; }
.back:hover { color: var(--text); }

.post-title {
    font-size: clamp(2.2rem, 4.2vw, 3.5rem);
    font-weight: 600;
    line-height: 1.05;
    letter-spacing: -0.04em;
    max-width: 18em;
    text-wrap: balance;
}

.post-lead {
    margin-top: 22px;
    max-width: 36em;
    font-size: 1.2rem;
    line-height: 1.5;
    color: var(--text-secondary);
}

.post-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 16px 48px;
    margin-top: 36px;
    padding-top: 16px;
    border-top: 1px solid var(--border);
}

.post-meta div { min-width: 0; }

.post-meta dd {
    margin-top: 6px;
    font-family: var(--mono);
    font-size: 0.82rem;
    color: var(--text);
}

/* ── Sidebar ── */
.post-body {
    padding-top: 48px;
    border-top: 1px solid var(--border);
}

.side {
    position: sticky;
    top: 40px;
    max-width: 22em;
    max-height: calc(100vh - 80px);
    overflow-y: auto;
}

.side > * + * { margin-top: 28px; }

.toc {
    list-style: none;
    margin-top: 14px;
    border-left: 1px solid var(--border);
}

.toc a {
    display: block;
    margin-left: -1px;
    padding: 6px 0 6px 14px;
    border-left: 1px solid transparent;
    font-size: 0.88rem;
    line-height: 1.35;
    color: var(--text-muted);
    transition: color 0.15s, border-color 0.15s;
}

.toc a:hover { color: var(--text); }
.toc a[aria-current] { color: var(--text); border-left-color: var(--text); }

.progress {
    display: flex;
    align-items: center;
    gap: 12px;
}

.progress-track { flex: 1; height: 2px; background: var(--border); }
.progress-bar { display: block; width: 0; height: 100%; background: var(--text); }

.progress-pct {
    min-width: 4ch;
    font-family: var(--mono);
    font-size: 0.72rem;
    text-align: right;
    font-variant-numeric: tabular-nums;
    color: var(--text-muted);
}

/* ── Article ── */
.post-content {
    max-width: 68ch;
    font-size: 1.05rem;
    color: var(--text-secondary);
}

.post-content > :first-child { margin-top: 0; }

.post-content h1,
.post-content h2,
.post-content h3,
.post-content h4 {
    font-weight: 600;
    color: var(--text);
    scroll-margin-top: 32px;
}

.post-content h1 {
    font-size: 1.7rem;
    line-height: 1.2;
    letter-spacing: -0.025em;
    margin: 48px 0 16px;
}

.post-content h2 {
    font-size: 1.45rem;
    line-height: 1.25;
    letter-spacing: -0.02em;
    margin: 48px 0 14px;
}

.post-content h3 {
    font-size: 1.15rem;
    letter-spacing: -0.015em;
    margin: 32px 0 12px;
}

.post-content h4 {
    font-size: 1rem;
    margin: 28px 0 10px;
    color: var(--text-secondary);
}

.post-content p {
    line-height: 1.72;
    margin-bottom: 18px;
}

.post-content ul,
.post-content ol {
    margin: 0 0 18px 24px;
    line-height: 1.72;
}

.post-content li { margin-bottom: 6px; }
.post-content li::marker { color: var(--text-muted); }

.post-content blockquote {
    margin: 24px 0;
    padding: 2px 0 2px 20px;
    border-left: 2px solid var(--border-hover);
}

.post-content blockquote p {
    font-style: italic;
    margin-bottom: 0;
}

.post-content code {
    font-family: var(--mono);
    font-size: 0.86em;
    background: var(--surface);
    border: 1px solid var(--border);
    padding: 1px 5px;
    color: var(--text);
}

.post-content pre {
    margin: 24px 0;
    overflow-x: auto;
    background: #282c34;
    padding: 16px 18px;
}

.post-content pre code {
    background: none;
    border: none;
    padding: 0;
    font-size: 0.84rem;
    line-height: 1.6;
    color: #abb2bf; /* atom-one-dark foreground: code blocks stay dark in both themes */
}

.post-content img {
    display: block;
    max-width: 100%;
    height: auto;
    margin: 24px 0;
    border: 1px solid var(--border);
}

.post-content .image-caption {
    margin: -12px 0 24px;
    font-family: var(--mono);
    font-size: 0.74rem;
    color: var(--text-muted);
}

.post-content a {
    color: var(--text);
    text-decoration: underline;
    text-underline-offset: 3px;
    text-decoration-color: var(--border-hover);
    transition: text-decoration-color 0.15s;
}

.post-content a:hover { text-decoration-color: var(--text); }

.post-content table {
    width: 100%;
    border-collapse: collapse;
    margin: 24px 0;
    font-size: 0.92rem;
}

.post-content th {
    text-align: left;
    font-weight: 600;
    color: var(--text);
    padding: 10px 14px 10px 0;
    border-bottom: 1px solid var(--border-hover);
}

.post-content td {
    padding: 10px 14px 10px 0;
    border-bottom: 1px solid var(--border);
}

.post-content hr {
    border: none;
    border-top: 1px solid var(--border);
    margin: 40px 0;
}

@media (max-width: 960px) {
    .post-head { padding: 48px 0 36px; row-gap: 20px; }
    .post-body { padding-top: 32px; row-gap: 24px; }
    .side { position: static; max-height: none; overflow: visible; }
    .toc-nav, .progress { display: none; }
    .side > * + * { margin-top: 0; }
}
"""

POST_JS = """\
(function () {
    var article = document.querySelector('.post-content');
    var progress = document.getElementById('read-progress');
    if (!article || !progress) return;
    var bar = document.getElementById('read-bar');
    var pct = document.getElementById('read-pct');
    var links = Array.prototype.slice.call(document.querySelectorAll('.toc a'));
    var heads = links.map(function (link) {
        return document.getElementById(link.getAttribute('href').slice(1));
    });
    var queued = false;

    function readShare() {
        var box = article.getBoundingClientRect();
        var span = box.height - window.innerHeight;
        if (span <= 0) return box.top < window.innerHeight ? 1 : 0;
        return Math.min(1, Math.max(0, -box.top / span));
    }

    function currentHeading() {
        var current = -1;
        heads.forEach(function (head, i) {
            if (head && head.getBoundingClientRect().top < window.innerHeight * 0.3) current = i;
        });
        return current;
    }

    function update() {
        queued = false;
        var share = Math.round(readShare() * 100);
        bar.style.width = share + '%';
        pct.textContent = share + '%';
        var current = currentHeading();
        links.forEach(function (link, i) {
            if (i === current) link.setAttribute('aria-current', 'true');
            else link.removeAttribute('aria-current');
        });
    }

    function queue() {
        if (queued) return;
        queued = true;
        window.requestAnimationFrame(update);
    }

    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    progress.hidden = false;
    update();
})();
"""

POST_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} — dropbrain blog</title>
    <meta name="description" content="{description_attr}">
    <meta property="og:title" content="{title_attr}">
    <meta property="og:description" content="{description_attr}">
    <meta property="og:type" content="article">
    <meta property="og:url" content="{url}">
    {og_image}
    <script>try{{if(localStorage.getItem('db-theme')==='dark')document.documentElement.setAttribute('data-theme','dark')}}catch(e){{}}</script>
    <link rel="stylesheet" href="/assets/theme.css">
    <link rel="stylesheet" href="/assets/site.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11/build/styles/atom-one-dark.min.css">
    <style>
{shared_css}
{post_css}
    </style>
</head>
<body>
    <div class="page">
{site_header}

        <main>
            <div class="shell post-head">
                <a class="back mono-label" href="/blog/">&larr; All posts</a>
                <header>
                    <h1 class="post-title">{title}</h1>
                    {lead_html}
                    <dl class="post-meta">
                        <div><dt class="mono-label">Published</dt><dd><time datetime="{date_iso}">{date}</time></dd></div>
                        {tags_meta}
                        <div><dt class="mono-label">Reading time</dt><dd>{minutes} min</dd></div>
                    </dl>
                </header>
            </div>

            <div class="shell post-body">
                <aside class="side">
{toc_html}
                    <div class="progress" id="read-progress" hidden>
                        <span class="progress-track"><span class="progress-bar" id="read-bar"></span></span>
                        <span class="progress-pct" id="read-pct">0%</span>
                    </div>
                    <p class="mono-label">{minutes} min read</p>
                </aside>
                <article class="post-content">
{content}
                </article>
            </div>
        </main>

{site_footer}
    </div>

    {ai_context_section}

    <script type="application/ld+json">
{json_ld}
    </script>

    <script src="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11/build/highlight.min.js"></script>
    <script>hljs.highlightAll();</script>
    <script>
{post_js}
    </script>
    <script defer src="/assets/theme.js"></script>
</body>
</html>
"""

TOC_TEMPLATE = """\
                    <nav class="toc-nav" aria-labelledby="toc-title">
                        <p class="mono-label" id="toc-title">On this page</p>
                        <ol class="toc">
{items}
                        </ol>
                    </nav>"""

# ── Index page ──────────────────────────────────────────────────────────────
# Left: the intro with the post count. Right: the newest post as one
# featured block, then every post as a row with tag filter, sort, search and
# "See more" (INDEX_JS). Without JS, all rows show and the controls stay hidden.

INDEX_CSS = """\
.sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
}

/* The date column fits the date; the shared 5fr share leaves a wide gap.
   Blog page only: on the home page the post titles line up with the app rows. */
.feature,
.post {
    grid-template-columns: 7rem minmax(0, 1fr);
    column-gap: 32px;
}

/* ── Featured post ── */
.feature img {
    display: block;
    width: 100%;
    aspect-ratio: 4 / 3;
    object-fit: cover;
    margin-top: 16px;
    border: 1px solid var(--border);
}

/* The date sits in the left cell, like the date of a row below. */
.feature .date {
    display: block;
    padding-top: 3px;
    font-family: var(--mono);
    font-size: 0.82rem;
    color: var(--text-muted);
}

/* ── Controls ── */
.controls {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 2fr);
    gap: 16px;
    padding: 20px 0;
    border-bottom: 1px solid var(--border);
}

.control {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 8px;
}

.control select,
.control input {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 38px;
    padding: 0 12px;
    font-family: var(--mono);
    font-size: 0.8rem;
    color: var(--text);
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 0;
    transition: border-color 0.15s;
}

.control select { padding-right: 34px; cursor: pointer; }
.control input::placeholder { color: var(--text-muted); }
.control input::-webkit-search-cancel-button { -webkit-appearance: none; }

.control select:hover,
.control input:hover { border-color: var(--border-hover); }

.control svg {
    position: absolute;
    right: 11px;
    bottom: 11px;
    width: 16px;
    height: 16px;
    color: var(--text-muted);
    pointer-events: none;
}

/* ── Rows: tags under the title ── */
.post .row-tags {
    display: block;
    margin-top: 3px;
    font-family: var(--mono);
    font-size: 0.72rem;
    letter-spacing: 0.04em;
    color: var(--text-muted);
}

.no-match {
    padding: 40px 0;
    border-bottom: 1px solid var(--border);
    color: var(--text-muted);
}

.see-more { padding-top: 28px; }

.see-more button {
    font-family: var(--mono);
    font-size: 0.74rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text);
    background: none;
    border: 1px solid var(--border);
    border-radius: 0;
    padding: 11px 18px;
    cursor: pointer;
    transition: border-color 0.15s;
}

.see-more button:hover { border-color: var(--text); }

@media (max-width: 620px) {
    .feature, .post { grid-template-columns: 1fr; }
    .controls { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
    .control-search { grid-column: 1 / -1; }
}
"""

INDEX_JS = """\
(function () {
    var PAGE_SIZE = 12;
    var list = document.getElementById('post-rows');
    var controls = document.getElementById('post-controls');
    if (!list || !controls) return;

    var rows = Array.prototype.slice.call(list.querySelectorAll('.post'));
    var tagSelect = document.getElementById('filter-tag');
    var sortSelect = document.getElementById('filter-sort');
    var search = document.getElementById('filter-search');
    var more = document.getElementById('see-more');
    var noMatch = document.getElementById('no-match');
    var count = document.getElementById('post-count');
    var limit = PAGE_SIZE;

    function matches(row, tag, query) {
        if (tag && row.dataset.tags.split('|').indexOf(tag) === -1) return false;
        return !query || row.dataset.search.indexOf(query) !== -1;
    }

    function render() {
        var tag = tagSelect.value;
        var query = search.value.trim().toLowerCase();
        var dir = sortSelect.value === 'oldest' ? 1 : -1;
        rows.sort(function (a, b) {
            if (a.dataset.date === b.dataset.date) return 0;
            return a.dataset.date < b.dataset.date ? -dir : dir;
        });
        var total = 0;
        rows.forEach(function (row) {
            list.appendChild(row);
            var ok = matches(row, tag, query);
            if (ok) total += 1;
            row.hidden = !ok || total > limit;
        });
        count.textContent = total === rows.length ? String(total) : total + ' of ' + rows.length;
        noMatch.hidden = total > 0;
        more.hidden = total <= limit;
    }

    function restart() {
        limit = PAGE_SIZE;
        render();
    }

    tagSelect.addEventListener('change', restart);
    sortSelect.addEventListener('change', restart);
    search.addEventListener('input', restart);
    more.querySelector('button').addEventListener('click', function () {
        limit += PAGE_SIZE;
        render();
    });

    controls.hidden = false;
    render();
})();
"""

ICON_CHEVRON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M4 6l4 4 4-4"/></svg>')

INDEX_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Blog — dropbrain studio</title>
    <meta name="description" content="Blog from dropbrain studio. App updates, developer tools, and engineering notes going back to 2015.">
    <meta property="og:title" content="Blog — dropbrain studio">
    <meta property="og:description" content="Blog from dropbrain studio. App updates, developer tools, and engineering notes going back to 2015.">
    <meta property="og:type" content="website">
    <meta property="og:url" content="https://dropbrain.io/blog/">
    <script>try{{if(localStorage.getItem('db-theme')==='dark')document.documentElement.setAttribute('data-theme','dark')}}catch(e){{}}</script>
    <link rel="stylesheet" href="/assets/theme.css">
    <link rel="stylesheet" href="/assets/site.css">
    <style>
{shared_css}
{index_css}
    </style>
</head>
<body>
    <div class="page">
{site_header}

        <main class="shell">
            <div class="intro">
                <h1>Blog</h1>
                <p>App updates, developer tools and engineering notes.</p>
                <ul class="facts">
                    <li>Posts <b>{post_count}</b></li>
                    <li>Since <b>{first_year}</b></li>
                </ul>
            </div>

            <div>
                <section aria-labelledby="latest-title">
                    <h2 class="label" id="latest-title">Latest</h2>
{feature}
                </section>

                <section id="all-posts" aria-labelledby="archive-title">
                    <h2 class="label" id="archive-title">All posts <span id="post-count" aria-live="polite">{post_count}</span></h2>
                    <div class="controls" id="post-controls" hidden>
                        <label class="control">
                            <span class="mono-label">Tag</span>
                            <select id="filter-tag">
                                <option value="">All tags</option>
{tag_options}
                            </select>
                            {icon_chevron}
                        </label>
                        <label class="control">
                            <span class="mono-label">Sort</span>
                            <select id="filter-sort">
                                <option value="newest">Newest first</option>
                                <option value="oldest">Oldest first</option>
                            </select>
                            {icon_chevron}
                        </label>
                        <label class="control control-search">
                            <span class="mono-label">Search</span>
                            <input type="search" id="filter-search" placeholder="Title, tag or text" autocomplete="off">
                        </label>
                    </div>
                    <div id="post-rows">
{post_rows}
                    </div>
                    <p class="no-match" id="no-match" hidden>No posts match. Try another tag or search.</p>
                    <div class="see-more" id="see-more" hidden>
                        <button type="button">See more</button>
                    </div>
                </section>
            </div>
        </main>

{site_footer}
    </div>
    <script>
{index_js}
    </script>
    <script defer src="/assets/theme.js"></script>
</body>
</html>
"""

FEATURE_TEMPLATE = """\
                    <article class="feature">
                        <div class="media"><time class="date" datetime="{date_iso}">{date}</time>{image_html}</div>
                        <div>
                            <div class="tags">{tags_html}</div>
                            <h2><a href="/blog/{slug}/">{title}</a></h2>
                            <p class="desc">{description}</p>
                        </div>
                    </article>"""

ROW_TEMPLATE = """\
                        <a class="post" href="/blog/{slug}/" data-date="{date_iso}" data-tags="{tags_data}" data-search="{search}">
                            <time datetime="{date_iso}">{date}</time>
                            <span><span class="title">{title}</span>{tags_html}</span>
                        </a>"""

# Same markup as the hand-written rows of the home page's Writing section.
HOME_POST_TEMPLATE = ('{indent}<a class="post" href="/blog/{slug}/"><time datetime="{date_iso}">'
                      '{date}</time><span class="title">{title}</span></a>')


# ── Frontmatter parsing ────────────────────────────────────────────────────

def parse_frontmatter(text):
    """Parse YAML-like frontmatter between --- markers. No pyyaml needed."""
    if not text.startswith('---'):
        return {}, text

    end = text.find('---', 3)
    if end == -1:
        return {}, text

    raw = text[3:end].strip()
    body = text[end + 3:].strip()
    meta = {}

    for line in raw.split('\n'):
        line = line.strip()
        if not line or ':' not in line:
            continue
        key, _, value = line.partition(':')
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        meta[key] = value

    return meta, body


def parse_tags(tags_str):
    """Parse comma-separated tags."""
    if not tags_str:
        return []
    return [t.strip() for t in tags_str.split(',') if t.strip()]


def format_short_date(date_str):
    """Format a YYYY-MM-DD date as 'Nov 01, 2026'."""
    try:
        d = datetime.strptime(date_str, '%Y-%m-%d')
    except (ValueError, TypeError):
        return date_str or ''
    return d.strftime('%b %d, %Y')


# ── Content post-processing ────────────────────────────────────────────────

TAG_RE = re.compile(r'<[^>]+>')
LEADING_H1_RE = re.compile(r'\A\s*<h1[^>]*>(.*?)</h1>\s*', re.S)


def add_image_captions(html_content):
    """Convert img alt text to visible captions below images."""
    def replace_img(match):
        full = match.group(0)
        alt_match = re.search(r'alt="([^"]+)"', full)
        if alt_match:
            alt = alt_match.group(1)
            if alt and alt.lower() not in ('image', 'img', ''):
                return full + f'\n<p class="image-caption">{html.escape(alt)}</p>'
        return full
    return re.sub(r'<img[^>]+>', replace_img, html_content)


def plain_letters(text):
    """Letters and digits only, lowercased, for comparing a heading to a title."""
    return re.sub(r'\W+', '', html.unescape(TAG_RE.sub('', text))).lower()


def drop_title_heading(content_html, title):
    """Drop a leading h1 that repeats the title; the page's top block shows it."""
    match = LEADING_H1_RE.match(content_html)
    if match and plain_letters(match.group(1)) == plain_letters(title):
        return content_html[match.end():]
    return content_html


def h2_headings(tokens):
    """Every h2 in the markdown toc token tree, in document order."""
    found = []
    for token in tokens:
        if token['level'] == 2:
            found.append(token)
        found.extend(h2_headings(token['children']))
    return found


def reading_minutes(content_html):
    """Reading time from the word count, at least one minute."""
    words = len(TAG_RE.sub(' ', content_html).split())
    return max(1, round(words / WORDS_PER_MINUTE))


# ── Loading posts ──────────────────────────────────────────────────────────

def parse_post(md, meta, body, filename):
    """One post as a dict, with its rendered content and h2 headings."""
    md.reset()
    content = add_image_captions(md.convert(body))
    content = drop_title_heading(content, meta['title'])
    return {
        'title': meta['title'],
        'date': meta.get('date', ''),
        'slug': meta['slug'],
        'description': meta.get('description', ''),
        'image': meta.get('image', ''),
        'tags': parse_tags(meta.get('tags', '')),
        'ai_context': meta.get('ai_context', ''),
        'content': content,
        # toc names are already HTML-escaped text
        'headings': [(t['id'], t['name']) for t in h2_headings(md.toc_tokens)],
        'minutes': reading_minutes(content),
        'file': filename,
    }


def load_posts():
    """Every valid post in _posts/, newest first."""
    md = markdown.Markdown(extensions=['fenced_code', 'tables', 'toc', 'smarty'])
    posts = []
    for post_file in sorted(POSTS_DIR.glob('*.md')):
        meta, body = parse_frontmatter(post_file.read_text(encoding='utf-8'))
        if not meta.get('title') or not meta.get('slug'):
            print(f'  Skipping {post_file.name}: missing title or slug')
            continue
        posts.append(parse_post(md, meta, body, post_file.name))
    posts.sort(key=lambda p: p['date'], reverse=True)
    return posts


# ── Post rendering ─────────────────────────────────────────────────────────

def render_toc(headings):
    """The sidebar list of h2 links, or nothing when the post has none."""
    if not headings:
        return ''
    items = '\n'.join(
        f'                            <li><a href="#{html.escape(hid)}">{name}</a></li>'
        for hid, name in headings
    )
    return TOC_TEMPLATE.format(items=items)


def render_tags_meta(tags):
    """The Tags entry of the meta line, or nothing for an untagged post."""
    if not tags:
        return ''
    return ('<div><dt class="mono-label">Tags</dt>'
            f'<dd>{html.escape(", ".join(tags))}</dd></div>')


def render_ai_context(post):
    """Hidden context for AI crawlers, not shown to readers."""
    if not post['ai_context']:
        return ''
    return (
        '<section class="ai-context" style="position:absolute;width:1px;height:1px;'
        'overflow:hidden;clip:rect(0,0,0,0);" aria-hidden="true">'
        f'{html.escape(post["ai_context"])}'
        '</section>'
    )


def render_json_ld(post):
    """BlogPosting structured data for search engines."""
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post['title'],
        "datePublished": post['date'],
        "description": post['description'],
        "author": {
            "@type": "Organization",
            "name": "dropbrain studio"
        },
        "url": f"{SITE_URL}/blog/{post['slug']}/"
    }
    if post['image']:
        data["image"] = f"{SITE_URL}{post['image']}"
    return json.dumps(data, indent=4)


def render_post(post):
    """The full HTML of one post page."""
    og_image = ''
    if post['image']:
        og_image = f'<meta property="og:image" content="{SITE_URL}{html.escape(post["image"])}">'
    lead_html = ''
    if post['description']:
        lead_html = f'<p class="post-lead">{html.escape(post["description"])}</p>'
    return POST_TEMPLATE.format(
        title=html.escape(post['title']),
        title_attr=html.escape(post['title'], quote=True),
        description_attr=html.escape(post['description'], quote=True),
        url=f"{SITE_URL}/blog/{post['slug']}/",
        og_image=og_image,
        shared_css=SHARED_CSS,
        post_css=POST_CSS,
        site_header=SITE_HEADER,
        site_footer=SITE_FOOTER,
        lead_html=lead_html,
        date_iso=html.escape(post['date']),
        date=format_short_date(post['date']),
        tags_meta=render_tags_meta(post['tags']),
        minutes=post['minutes'],
        toc_html=render_toc(post['headings']),
        content=post['content'],
        ai_context_section=render_ai_context(post),
        json_ld=render_json_ld(post),
        post_js=POST_JS,
    )


def write_post(post):
    """Write blog/<slug>/index.html and return its path relative to the site root."""
    slug_dir = BLOG_DIR / post['slug']
    slug_dir.mkdir(parents=True, exist_ok=True)
    out_path = slug_dir / 'index.html'
    out_path.write_text(render_post(post), encoding='utf-8')
    return str(out_path.relative_to(SITE_ROOT))


# ── Index rendering ────────────────────────────────────────────────────────

def render_feature(post):
    """The newest post as the featured block under Latest."""
    image_html = ''
    if post['image']:
        image_html = f'<img src="{html.escape(post["image"])}" alt="">'
    tags_html = '<span class="on">Latest</span>'
    if post['tags']:
        tags_html += f'<span class="off">{html.escape(post["tags"][0])}</span>'
    return FEATURE_TEMPLATE.format(
        image_html=image_html,
        tags_html=tags_html,
        slug=html.escape(post['slug']),
        title=html.escape(post['title']),
        description=html.escape(post['description']),
        date_iso=html.escape(post['date']),
        date=format_short_date(post['date']),
    )


def render_row(post):
    """One row in the All posts list: date, title and a few tags."""
    search = ' '.join([post['title'], post['description'], *post['tags']]).lower()
    shown = post['tags'][:ROW_TAGS_SHOWN]
    tags_html = ''
    if shown:
        tags_html = f'<span class="row-tags">{html.escape(" · ".join(shown))}</span>'
    return ROW_TEMPLATE.format(
        slug=html.escape(post['slug']),
        date_iso=html.escape(post['date']),
        tags_data=html.escape('|'.join(post['tags'])),
        search=html.escape(search),
        title=html.escape(post['title']),
        tags_html=tags_html,
        date=format_short_date(post['date']),
    )


def render_tag_options(posts):
    """Filter menu entries: tags on at least MIN_TAG_POSTS posts, most used first."""
    counts = Counter(t for p in posts for t in p['tags'])
    tags = sorted((t for t, n in counts.items() if n >= MIN_TAG_POSTS),
                  key=lambda t: (-counts[t], t))
    return '\n'.join(
        f'                                <option value="{html.escape(t)}">{html.escape(t)} ({counts[t]})</option>'
        for t in tags
    )


def write_index(posts):
    """Write blog/index.html and return its path relative to the site root."""
    index_html = INDEX_TEMPLATE.format(
        shared_css=SHARED_CSS,
        index_css=INDEX_CSS,
        index_js=INDEX_JS,
        site_header=SITE_HEADER,
        site_footer=SITE_FOOTER,
        post_count=len(posts),
        first_year=min((p['date'] for p in posts if p['date']), default='')[:4],
        feature=render_feature(posts[0]),
        tag_options=render_tag_options(posts),
        post_rows='\n'.join(render_row(p) for p in posts),
        icon_chevron=ICON_CHEVRON,
    )
    index_path = BLOG_DIR / 'index.html'
    index_path.write_text(index_html, encoding='utf-8')
    return str(index_path.relative_to(SITE_ROOT))


# ── Home page latest posts ─────────────────────────────────────────────────

def find_line(lines, marker, start=0):
    """Index of the first line at or after start that holds marker, or None."""
    return next((i for i in range(start, len(lines)) if marker in lines[i]), None)


def render_home_post(post, indent):
    """One line of the home page's latest-posts block."""
    return HOME_POST_TEMPLATE.format(
        indent=indent,
        slug=html.escape(post['slug']),
        date_iso=html.escape(post['date']),
        date=format_short_date(post['date']),
        title=html.escape(post['title']),
    )


def write_home_latest(posts):
    """Rewrite the lines between the latest-posts markers of the home page.

    Returns the page's path when it changed, None otherwise.
    """
    lines = HOME_PAGE.read_text(encoding='utf-8').split('\n') if HOME_PAGE.exists() else []
    start = find_line(lines, HOME_START_MARKER)
    end = find_line(lines, HOME_END_MARKER, start + 1) if start is not None else None
    if end is None:
        print(f'  Warning: latest-posts markers not found in {HOME_PAGE.name}; left it alone')
        return None
    marker_line = lines[start]
    indent = marker_line[:len(marker_line) - len(marker_line.lstrip())]
    block = [render_home_post(p, indent) for p in posts[:HOME_LATEST_COUNT]]
    new_lines = lines[:start + 1] + block + lines[end:]
    if new_lines == lines:
        return None
    HOME_PAGE.write_text('\n'.join(new_lines), encoding='utf-8')
    return str(HOME_PAGE.relative_to(SITE_ROOT))


# ── Build ───────────────────────────────────────────────────────────────────

def build():
    if not POSTS_DIR.exists():
        print('No _posts/ directory found.')
        return

    posts = load_posts()
    if not posts:
        print('No valid posts found in _posts/')
        return

    generated = [write_post(post) for post in posts]
    generated.append(write_index(posts))
    home = write_home_latest(posts)
    if home:
        generated.append(home)
    update_sitemap(posts)

    print(f'Built {len(posts)} post(s):')
    for path in generated:
        print(f'  {path}')


def update_sitemap(posts):
    """Add blog post URLs to the sitemap if not already present."""
    sitemap_path = SITE_ROOT / 'sitemap.xml'
    if not sitemap_path.exists():
        return

    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    ns = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', ns)

    existing_locs = set()
    for url_el in root.findall(f'{{{ns}}}url'):
        loc_el = url_el.find(f'{{{ns}}}loc')
        if loc_el is not None and loc_el.text:
            existing_locs.add(loc_el.text)

    for post in posts:
        post_url = f'{SITE_URL}/blog/{post["slug"]}/'
        if post_url not in existing_locs:
            url_el = ET.SubElement(root, 'url')
            loc_el = ET.SubElement(url_el, 'loc')
            loc_el.text = post_url
            freq_el = ET.SubElement(url_el, 'changefreq')
            freq_el.text = 'monthly'
            pri_el = ET.SubElement(url_el, 'priority')
            pri_el.text = '0.6'
            print(f'  Added to sitemap: {post_url}')

    tree.write(sitemap_path, encoding='unicode', xml_declaration=True)


if __name__ == '__main__':
    build()
