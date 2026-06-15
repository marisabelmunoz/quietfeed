#!/usr/bin/env python3
"""
Quietfeed — a small, local RSS reader.
"""

import json
import os
import sqlite3
import threading
import webbrowser
from datetime import datetime, timezone
import logging

# Set up detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

import bleach
import feedparser
from flask import Flask, render_template, request, redirect, url_for, jsonify, flash, g

# ---------------------------------------------------------------------------
# Paths & constants (Copying the exact flow of server.py)
# ---------------------------------------------------------------------------

import sys
from pathlib import Path
from jinja2 import FileSystemLoader, TemplateNotFound

# Force Python to look in this exact folder, just like server.py does
BASE_DIR = Path(__file__).parent.resolve()
logger.info(f"BASE_DIR resolved to: {BASE_DIR}")

# Check if templates directory exists
templates_dir = BASE_DIR / "templates"
logger.info(f"Templates directory path: {templates_dir}")
logger.info(f"Templates directory exists: {templates_dir.exists()}")

if templates_dir.exists():
    template_files = list(templates_dir.glob("*.html"))
    logger.info(f"Found {len(template_files)} template files: {[f.name for f in template_files]}")
else:
    logger.error(f"Templates directory NOT FOUND at {templates_dir}")

# Check if static directory exists
static_dir = BASE_DIR / "static"
logger.info(f"Static directory exists: {static_dir.exists()}")

sys.path.insert(0, str(BASE_DIR))

DATA_DIR = BASE_DIR / "data"
DB_PATH = str(DATA_DIR / "quietfeed.db")
SETTINGS_PATH = DATA_DIR / "settings.json"
PORT = 5522

logger.info(f"DATA_DIR: {DATA_DIR}")
logger.info(f"DB_PATH: {DB_PATH}")
logger.info(f"SETTINGS_PATH: {SETTINGS_PATH}")

DEFAULT_SETTINGS = {
    "theme": "light",
    "font_family": "default",
    "font_size": 18,
    "line_height": 1.7,
    "letter_spacing": 0.02,
    "max_width": 700,
    "underline_links": True,
    "reduce_motion": False,
    "articles_per_page": 20,
}

ALLOWED_TAGS = [
    "p", "br", "strong", "b", "em", "i", "u", "a", "ul", "ol", "li",
    "blockquote", "code", "pre", "h1", "h2", "h3", "h4", "h5", "h6",
    "img", "span", "div", "figure", "figcaption", "hr", "table",
    "thead", "tbody", "tr", "th", "td",
]
ALLOWED_ATTRS = {
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "width", "height"],
}

SUGGESTED_FEEDS = [
    ("Hacker News", "https://news.ycombinator.com/rss"),
    ("BBC News", "http://feeds.bbci.co.uk/news/rss.xml"),
    ("NASA", "https://www.nasa.gov/feed/"),
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
]

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = Flask(__name__, static_folder=str(static_dir) if static_dir.exists() else str(BASE_DIR / "static"))

# This strips away Flask's internal guesswork entirely.
# It forces the app to open templates straight from the hardcoded folder path.
if templates_dir.exists():
    app.jinja_loader = FileSystemLoader(str(templates_dir))
    logger.info(f"Jinja loader set to: {templates_dir}")
else:
    logger.error(f"Jinja loader could not be set - templates directory missing at {templates_dir}")

app.secret_key = "quietfeed-local-secret"
app.debug = True  # Enable debug mode for troubleshooting

# Add error handler to catch template errors
@app.errorhandler(404)
def not_found_error(error):
    logger.error(f"404 error: {request.url} - {error}")
    return jsonify({
        "error": "Page not found",
        "url": request.url,
        "method": request.method,
        "templates_available": [f.name for f in templates_dir.glob("*.html")] if templates_dir.exists() else []
    }), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"500 error: {error}")
    return jsonify({"error": "Internal server error", "details": str(error)}), 500

@app.errorhandler(TemplateNotFound)
def template_not_found_error(error):
    logger.error(f"Template not found: {error}")
    logger.error(f"Requested URL: {request.url}")
    logger.error(f"Available templates: {[f.name for f in templates_dir.glob('*.html')] if templates_dir.exists() else []}")
    return jsonify({
        "error": f"Template not found: {error}",
        "requested_template": str(error),
        "available_templates": [f.name for f in templates_dir.glob("*.html")] if templates_dir.exists() else []
    }), 500

# Log all requests
@app.before_request
def log_request_info():
    logger.debug(f"Request: {request.method} {request.url}")
    logger.debug(f"Headers: {dict(request.headers)}")
    if request.method == "POST":
        logger.debug(f"Form data: {dict(request.form)}")

def get_db():
    if "db" not in g:
        logger.debug(f"Creating new database connection to {DB_PATH}")
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        logger.debug("Database connection established")
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        logger.debug("Closing database connection")
        db.close()

def init_db():
    logger.info("Initializing database...")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logger.info(f"Data directory ensured at {DATA_DIR}")
    
    db = sqlite3.connect(DB_PATH)
    logger.info(f"Database created/opened at {DB_PATH}")
    
    db.executescript("""
        CREATE TABLE IF NOT EXISTS feeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT UNIQUE NOT NULL,
            site_url TEXT,
            added_at TEXT,
            last_fetched TEXT
        );

        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feed_id INTEGER NOT NULL,
            guid TEXT UNIQUE NOT NULL,
            title TEXT,
            link TEXT,
            summary TEXT,
            content TEXT,
            author TEXT,
            published TEXT,
            read INTEGER NOT NULL DEFAULT 0,
            starred INTEGER NOT NULL DEFAULT 0,
            fetched_at TEXT,
            FOREIGN KEY (feed_id) REFERENCES feeds (id)
        );

        CREATE INDEX IF NOT EXISTS idx_articles_feed ON articles (feed_id);
        CREATE INDEX IF NOT EXISTS idx_articles_published ON articles (published);
    """)
    db.commit()
    db.close()
    logger.info("Database initialization complete")

def load_settings():
    if not os.path.exists(SETTINGS_PATH):
        logger.info(f"Settings file not found, using defaults: {DEFAULT_SETTINGS}")
        return DEFAULT_SETTINGS.copy()
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        merged = DEFAULT_SETTINGS.copy()
        merged.update(data)
        logger.info(f"Settings loaded from {SETTINGS_PATH}")
        return merged
    except (json.JSONDecodeError, OSError) as e:
        logger.error(f"Error loading settings: {e}")
        return DEFAULT_SETTINGS.copy()

def save_settings(settings):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    logger.info(f"Settings saved to {SETTINGS_PATH}")

def clean_html(html):
    if not html:
        return ""
    return bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True)

def humanize_date(iso_str):
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
    except ValueError:
        return iso_str
    now = datetime.utcnow()
    seconds = (now - dt).total_seconds()
    if seconds < 0:
        seconds = 0
    if seconds < 60:
        return "just now"
    minutes = seconds / 60
    if minutes < 60:
        m = int(minutes)
        return f"{m} minute{'s' if m != 1 else ''} ago"
    hours = minutes / 60
    if hours < 24:
        h = int(hours)
        return f"{h} hour{'s' if h != 1 else ''} ago"
    days = hours / 24
    if days < 7:
        d = int(days)
        return f"{d} day{'s' if d != 1 else ''} ago"
    return dt.strftime("%b %d, %Y")

app.jinja_env.filters["humanize"] = humanize_date

def entry_published_iso(entry):
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if not t:
        return datetime.utcnow().isoformat()
    try:
        return datetime(*t[:6], tzinfo=timezone.utc).replace(tzinfo=None).isoformat()
    except (ValueError, TypeError):
        return datetime.utcnow().isoformat()

def save_entries(db, feed_id, entries):
    new_count = 0
    for entry in entries:
        guid = entry.get("id") or entry.get("link")
        if not guid:
            continue
        if db.execute("SELECT id FROM articles WHERE guid = ?", (guid,)).fetchone():
            continue
        title = entry.get("title", "(untitled)")
        link = entry.get("link", "")
        author = entry.get("author", "")
        content_html = ""
        if entry.get("content"):
            content_html = entry["content"][0].get("value", "")
        elif entry.get("summary"):
            content_html = entry["summary"]
        raw_summary = entry.get("summary", "")
        summary_text = bleach.clean(raw_summary, tags=[], strip=True).strip()
        if len(summary_text) > 400:
            summary_text = summary_text[:400].rsplit(" ", 1)[0] + "…"
        db.execute(
            """INSERT INTO articles
               (feed_id, guid, title, link, summary, content, author, published, fetched_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (feed_id, guid, title, link, summary_text,
             clean_html(content_html), author, entry_published_iso(entry),
             datetime.utcnow().isoformat()),
        )
        new_count += 1
    logger.debug(f"Saved {new_count} new entries for feed_id {feed_id}")
    return new_count

# ---------------------------------------------------------------------------
# Routes (all with explicit endpoints and logging)
# ---------------------------------------------------------------------------

@app.route("/", endpoint="index")
def index():
    logger.info("Index page requested")
    try:
        settings = load_settings()
        db = get_db()
        view = request.args.get("view", "all")
        if view not in ("all", "unread", "starred"):
            view = "all"
        feed_id = request.args.get("feed", type=int)
        page = max(1, request.args.get("page", 1, type=int))
        per_page = settings["articles_per_page"]
        where = ["1=1"]
        params = []
        if view == "unread":
            where.append("articles.read = 0")
        elif view == "starred":
            where.append("articles.starred = 1")
        if feed_id:
            where.append("articles.feed_id = ?")
            params.append(feed_id)
        where_clause = " AND ".join(where)
        total = db.execute(f"SELECT COUNT(*) FROM articles WHERE {where_clause}", params).fetchone()[0]
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = min(page, total_pages)
        articles = db.execute(
            f"""SELECT articles.*, feeds.title AS feed_title
                FROM articles JOIN feeds ON feeds.id = articles.feed_id
                WHERE {where_clause}
                ORDER BY published DESC
                LIMIT ? OFFSET ?""",
            params + [per_page, (page - 1) * per_page],
        ).fetchall()
        feeds = db.execute(
            """SELECT feeds.*,
                      (SELECT COUNT(*) FROM articles
                       WHERE articles.feed_id = feeds.id AND articles.read = 0) AS unread_count
               FROM feeds
               WHERE feeds.url != ''
               ORDER BY title COLLATE NOCASE"""
        ).fetchall()
        logger.info(f"Rendering index with {len(articles)} articles, {len(feeds)} feeds")
        return render_template("index.html", articles=articles, feeds=feeds,
                               settings=settings, view=view, feed_id=feed_id,
                               page=page, total_pages=total_pages)
    except Exception as e:
        logger.error(f"Error in index route: {e}", exc_info=True)
        raise

@app.route("/feeds", endpoint="feeds_page")
def feeds_page():
    logger.info("Feeds page requested")
    try:
        settings = load_settings()
        db = get_db()
        feeds = db.execute(
            """SELECT feeds.*,
                      (SELECT COUNT(*) FROM articles WHERE articles.feed_id = feeds.id) AS article_count,
                      (SELECT COUNT(*) FROM articles
                       WHERE articles.feed_id = feeds.id AND articles.read = 0) AS unread_count
               FROM feeds
               WHERE feeds.url != ''
               ORDER BY title COLLATE NOCASE"""
        ).fetchall()
        logger.info(f"Rendering feeds page with {len(feeds)} feeds")
        return render_template("feeds.html", feeds=feeds, settings=settings, suggestions=SUGGESTED_FEEDS)
    except Exception as e:
        logger.error(f"Error in feeds_page route: {e}", exc_info=True)
        raise

@app.route("/feeds/add", methods=["POST"], endpoint="add_feed")
def add_feed():
    logger.info("Add feed request received")
    url = request.form.get("url", "").strip()
    if not url:
        flash("Please enter a feed URL.", "error")
        return redirect(url_for("feeds_page"))
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        parsed = feedparser.parse(url)
        logger.debug(f"Feed parsed: {parsed.feed.get('title', 'No title')}")
    except Exception as e:
        logger.error(f"Error parsing feed {url}: {e}")
        flash(f"Could not read a feed from {url}.", "error")
        return redirect(url_for("feeds_page"))
    if not parsed.entries and parsed.bozo:
        logger.warning(f"Could not read feed from {url}")
        flash(f"Could not read a feed from {url}. Please check the URL.", "error")
        return redirect(url_for("feeds_page"))
    title = parsed.feed.get("title") or url
    site_url = parsed.feed.get("link", "")
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO feeds (title, url, site_url, added_at, last_fetched) VALUES (?, ?, ?, ?, ?)",
            (title, url, site_url, datetime.utcnow().isoformat(), datetime.utcnow().isoformat()),
        )
        save_entries(db, cur.lastrowid, parsed.entries)
        db.commit()
        logger.info(f'Added feed: "{title}"')
        flash(f'Added "{title}" to your library.', "success")
    except sqlite3.IntegrityError:
        db.rollback()
        logger.warning(f"Duplicate feed attempted: {url}")
        flash("That feed is already in your library.", "error")
    return redirect(url_for("feeds_page"))






@app.route("/feeds/<int:feed_id>/refresh", methods=["POST"], endpoint="refresh_feed")
def refresh_feed(feed_id):
    logger.info(f"Refresh feed request for ID {feed_id}")
    db = get_db()
    feed = db.execute("SELECT * FROM feeds WHERE id = ?", (feed_id,)).fetchone()
    if not feed:
        logger.warning(f"Feed {feed_id} not found")
        flash("That feed could not be found.", "error")
        return redirect(url_for("feeds_page"))
    try:
        parsed = feedparser.parse(feed["url"])
        new_count = save_entries(db, feed_id, parsed.entries)
        db.execute("UPDATE feeds SET last_fetched = ? WHERE id = ?",
                   (datetime.utcnow().isoformat(), feed_id))
        db.commit()
        logger.info(f'Refreshed feed "{feed["title"]}" - {new_count} new articles')
        flash(f'"{feed["title"]}" refreshed — {new_count} new article(s).', "success")
    except Exception as e:
        logger.error(f'Error refreshing feed "{feed["title"]}": {e}')
        flash(f'Could not refresh "{feed["title"]}" right now.', "error")
    return redirect(request.referrer or url_for("feeds_page"))

@app.route("/feeds/mark_all_as_read", methods=["POST"])
def mark_all_as_read():
    logger.info("Mark all as read request received")
    db = get_db()
    
    feed_id = request.form.get("feed_id", type=int)
    view = request.form.get("view", "all")
    
    if feed_id:
        db.execute("UPDATE articles SET read = 1 WHERE feed_id = ?", (feed_id,))
        logger.info(f"All articles for feed_id {feed_id} marked as read")
    elif view == "starred":
        db.execute("UPDATE articles SET read = 1 WHERE starred = 1")
        logger.info("All starred articles marked as read")
    else:
        db.execute("UPDATE articles SET read = 1")
        logger.info("All database articles marked as read")
        
    db.commit()
    flash("Articles marked as read.", "success")
    
    return redirect(request.referrer or url_for("index"))

@app.route("/feeds/refresh-all", methods=["POST"], endpoint="refresh_all")
def refresh_all():
    """Refresh all feeds"""
    logger.info("Refreshing all feeds")
    db = get_db()
    feeds = db.execute("SELECT * FROM feeds").fetchall()
    
    if not feeds:
        logger.warning("No feeds to refresh")
        flash("Add a feed first — head to the Feeds page.", "error")
        return redirect(request.referrer or url_for("feeds_page"))
    
    total_new = 0
    failures = 0
    
    for feed in feeds:
        try:
            logger.info(f"Refreshing feed: {feed['title']}")
            parsed = feedparser.parse(feed["url"])
            new_count = save_entries(db, feed["id"], parsed.entries)
            total_new += new_count
            db.execute("UPDATE feeds SET last_fetched = ? WHERE id = ?",
                       (datetime.utcnow().isoformat(), feed["id"]))
            logger.info(f"  Added {new_count} new articles from {feed['title']}")
        except Exception as e:
            logger.error(f"Failed to refresh feed {feed['title']}: {e}")
            failures += 1
    
    db.commit()
    
    if failures:
        logger.warning(f"Refresh complete: {total_new} new articles, {failures} failures")
        flash(f"Refreshed with {total_new} new article(s). {failures} feed(s) could not be reached.", "warning")
    else:
        logger.info(f"Refresh complete: {total_new} new articles")
        flash(f"Refreshed — {total_new} new article(s).", "success")
    
    return redirect(request.referrer or url_for("index"))

@app.route("/feeds/<int:feed_id>/delete", methods=["POST"], endpoint="delete_feed")
def delete_feed(feed_id):
    logger.info(f"Delete feed request for ID {feed_id}")
    db = get_db()
    feed = db.execute("SELECT * FROM feeds WHERE id = ?", (feed_id,)).fetchone()
    if not feed:
        flash("Feed not found.", "error")
        return redirect(url_for("feeds_page"))

    # Count starred articles we're keeping
    starred_count = db.execute(
        "SELECT COUNT(*) FROM articles WHERE feed_id = ? AND starred = 1", (feed_id,)
    ).fetchone()[0]

    # Delete only non-starred articles from this feed
    db.execute("DELETE FROM articles WHERE feed_id = ? AND starred = 0", (feed_id,))

    if starred_count > 0:
        # Detach starred articles from the feed so they survive; mark their feed as deleted
        # by prefixing the feed title so the sidebar stays clean
        db.execute(
            "UPDATE feeds SET title = ?, url = '' WHERE id = ?",
            (f"[Removed] {feed['title']}", feed_id),
        )
        db.commit()
        logger.info(f'Removed feed "{feed["title"]}", kept {starred_count} starred article(s)')
        flash(
            f'Removed "{feed["title"]}" — kept {starred_count} starred article(s) in your Starred view.',
            "success",
        )
    else:
        db.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
        db.commit()
        logger.info(f'Removed feed "{feed["title"]}"')
        flash(f'Removed "{feed["title"]}" from your library.', "success")

    return redirect(url_for("feeds_page"))

@app.route("/article/<int:article_id>/toggle_read", methods=["POST"], endpoint="toggle_read")
def toggle_read(article_id):
    logger.debug(f"Toggle read for article {article_id}")
    db = get_db()
    article = db.execute("SELECT read FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not article:
        logger.warning(f"Article {article_id} not found")
        return jsonify({"error": "not found"}), 404
    new_val = 0 if article["read"] else 1
    db.execute("UPDATE articles SET read = ? WHERE id = ?", (new_val, article_id))
    db.commit()
    logger.debug(f"Article {article_id} read status changed to {new_val}")
    return jsonify({"read": bool(new_val)})

@app.route("/article/<int:article_id>/toggle_star", methods=["POST"], endpoint="toggle_star")
def toggle_star(article_id):
    logger.debug(f"Toggle star for article {article_id}")
    db = get_db()
    article = db.execute("SELECT starred FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not article:
        logger.warning(f"Article {article_id} not found")
        return jsonify({"error": "not found"}), 404
    new_val = 0 if article["starred"] else 1
    db.execute("UPDATE articles SET starred = ? WHERE id = ?", (new_val, article_id))
    db.commit()
    logger.debug(f"Article {article_id} starred status changed to {new_val}")
    return jsonify({"starred": bool(new_val)})

@app.route("/api/article/<int:article_id>", endpoint="api_article")
def api_article(article_id):
    logger.debug(f"API request for article {article_id}")
    db = get_db()
    article = db.execute(
        """SELECT articles.*, feeds.title AS feed_title
           FROM articles JOIN feeds ON feeds.id = articles.feed_id
           WHERE articles.id = ?""",
        (article_id,),
    ).fetchone()
    if not article:
        logger.warning(f"Article {article_id} not found in API request")
        return jsonify({"error": "not found"}), 404
    if not article["read"]:
        db.execute("UPDATE articles SET read = 1 WHERE id = ?", (article_id,))
        db.commit()
        logger.debug(f"Article {article_id} marked as read via API")
    return jsonify({
        "id": article["id"],
        "title": article["title"],
        "link": article["link"],
        "author": article["author"],
        "feed_title": article["feed_title"],
        "published": humanize_date(article["published"]),
        "content": article["content"] or f"<p>{article['summary']}</p>",
    })

@app.route("/settings", methods=["GET", "POST"], endpoint="settings_page")
def settings_page():
    logger.info(f"Settings page requested with method {request.method}")
    try:
        if request.method == "POST":
            form = request.form
            try:
                new_settings = {
                    "theme": form.get("theme", DEFAULT_SETTINGS["theme"]),
                    "font_family": form.get("font_family", DEFAULT_SETTINGS["font_family"]),
                    "font_size": max(14, min(28, int(form.get("font_size", DEFAULT_SETTINGS["font_size"])))),
                    "line_height": max(1.2, min(2.4, float(form.get("line_height", DEFAULT_SETTINGS["line_height"])))),
                    "letter_spacing": max(0.0, min(0.12, float(form.get("letter_spacing", DEFAULT_SETTINGS["letter_spacing"])))),
                    "max_width": max(480, min(1000, int(form.get("max_width", DEFAULT_SETTINGS["max_width"])))),
                    "underline_links": "underline_links" in form,
                    "reduce_motion": "reduce_motion" in form,
                    "articles_per_page": int(form.get("articles_per_page", DEFAULT_SETTINGS["articles_per_page"])),
                }
            except (ValueError, TypeError) as e:
                logger.error(f"Invalid settings values: {e}")
                flash("Some settings values were invalid and were not saved.", "error")
                return redirect(url_for("settings_page"))
            if new_settings["theme"] not in ("light", "dark", "sepia", "contrast"):
                new_settings["theme"] = DEFAULT_SETTINGS["theme"]
            if new_settings["font_family"] not in ("default", "dyslexic", "serif", "mono"):
                new_settings["font_family"] = DEFAULT_SETTINGS["font_family"]
            if new_settings["articles_per_page"] not in (10, 20, 30, 50):
                new_settings["articles_per_page"] = DEFAULT_SETTINGS["articles_per_page"]
            save_settings(new_settings)
            logger.info("Settings saved successfully")
            flash("Settings saved.", "success")
            return redirect(url_for("settings_page"))
        return render_template("settings.html", settings=load_settings())
    except Exception as e:
        logger.error(f"Error in settings_page route: {e}", exc_info=True)
        raise

@app.route("/settings/reset", methods=["POST"], endpoint="reset_settings")
def reset_settings():
    logger.info("Settings reset requested")
    save_settings(DEFAULT_SETTINGS.copy())
    flash("Settings reset to defaults.", "success")
    return redirect(url_for("settings_page"))

# Add a diagnostic route
@app.route("/diagnostic", endpoint="diagnostic")
def diagnostic():
    """Diagnostic endpoint to check configuration"""
    logger.info("Diagnostic endpoint accessed")
    
    # Test template loading
    template_test = {}
    if templates_dir.exists():
        for template in ["index.html", "feeds.html", "settings.html", "base.html"]:
            template_test[template] = (templates_dir / template).exists()
    
    # Get all registered routes
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            "endpoint": rule.endpoint,
            "methods": list(rule.methods),
            "path": str(rule)
        })
    
    return jsonify({
        "base_dir": str(BASE_DIR),
        "templates_dir": str(templates_dir),
        "templates_exist": templates_dir.exists(),
        "templates": [f.name for f in templates_dir.glob("*.html")] if templates_dir.exists() else [],
        "template_files_present": template_test,
        "static_dir": str(static_dir),
        "static_exists": static_dir.exists(),
        "data_dir": str(DATA_DIR),
        "db_path": DB_PATH,
        "db_exists": os.path.exists(DB_PATH),
        "settings_path": str(SETTINGS_PATH),
        "settings_exists": os.path.exists(SETTINGS_PATH),
        "python_version": sys.version,
        "flask_version": flask.__version__,
        "registered_routes": routes,
        "total_routes": len(routes)
    })

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("Starting Quietfeed RSS Reader")
    logger.info("=" * 60)
    
    # Run diagnostics before starting
    logger.info("Running pre-start diagnostics...")
    if not templates_dir.exists():
        logger.error(f"CRITICAL: Templates directory missing at {templates_dir}")
        logger.error("Please create the templates directory and add the required HTML files")
        logger.error("Required templates: base.html, index.html, feeds.html, settings.html")
    else:
        required_templates = ["base.html", "index.html", "feeds.html", "settings.html"]
        missing = [t for t in required_templates if not (templates_dir / t).exists()]
        if missing:
            logger.error(f"CRITICAL: Missing template files: {missing}")
        else:
            logger.info("All required template files found")
    
    # Initialize database
    init_db()
    
    # Print all registered routes for debugging
    logger.info("Registered routes:")
    for rule in app.url_map.iter_rules():
        logger.info(f"  {rule.endpoint}: {list(rule.methods)} -> {rule}")
    
    logger.info(f"Server will start on http://127.0.0.1:{PORT}")
    logger.info(f"Open http://127.0.0.1:{PORT}/diagnostic for system checks")
    logger.info("=" * 60)
    
    # Open browser once after server starts
    threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}/")).start()
    app.run(host="127.0.0.1", port=PORT, debug=True, use_reloader=False)