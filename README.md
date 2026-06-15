# Quietfeed

A small, local RSS reader built with Python and Flask. 

Feeds and settings live in a single SQLite file on your own computer.

Designed with a dyslexia-friendly reading experience in mind: adjustable font, text size, line spacing, letter spacing, reading width, themes (including a high-contrast mode), and a "reduce motion" option.

---

## 1. Requirements

- Python 3.9 or newer

## 2. Running it

```
python app.py
```

On the **very first run** `install.py` will automatically install requirements and create a shortcut.

After that one-time setup, your browser opens at `http://127.0.0.1:5522/`

Leave the terminal open while Quietfeed is running. Press `Ctrl+C` to stop.

## 3. Desktop shortcut

The shortcut is created automatically on first run — no scripts to run:

| OS | File created |
|----|-------------|
| Windows | `Quietfeed.lnk` |
|         |                 |
|         |                 |

## 4. Using Quietfeed

- **Feeds** — paste an RSS/Atom URL to add a feed. A few suggestions are
  offered if your library is empty.
- **Library** — your articles, newest first. Filter by *All*, *Unread*,
  or *Starred*, or click a feed in the sidebar.
- Click an article title to expand and read it in place (also marks it
  as read). Star articles you want to find later.
- **Refresh all** fetches new articles from every feed at once.
- **Settings** — theme, font, text size, line spacing, letter spacing,
  reading width. Changes preview live before you save.

## 5. Where your data lives

Everything is in the `data/` folder:
- `data/quietfeed.db` — your feeds and articles (SQLite)
- `data/settings.json` — your display preferences
- `data/.shortcut_created` — first-run marker (delete to re-create shortcut)

To start fresh, delete the `data/` folder.

## 6. Project structure

```
quietfeed/
├── app.py           ← the entire application — run this
├── templates/       ← HTML (Jinja2)
├── static/
│   ├── css/style.css
│   ├── js/
│   └── icon.*       ← swap for your own icon anytime
└── data/            ← created on first run
```

Plain Python, SQLite, HTML, CSS and a little vanilla JavaScript.



> This app was generated for my by Claude to ease my reading experience at work. I realize no RSS feed is design with Dyslexia in mind, only people with low vision. So I made my own. Done.
