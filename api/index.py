"""api/index.py: the whole one-page site as one Vercel Python function.

Vercel runs Python as a `handler` class built on BaseHTTPRequestHandler, which is exactly what
website.py's SiteHandler already is, so this file only adapts two things to Vercel:
- the disk is read-only except /tmp, so the Part C database and the chat's usage log go there;
- the database is built from part_c/data/*.csv when a fresh instance starts.
Resolving a ticket therefore lasts only while that instance is warm; the CSVs never change.
The Groq key comes from the GROQ_API_KEY environment variable set in Vercel's project settings.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SUPPORT_DB", "/tmp/support.db")
os.environ.setdefault("SITE_USAGE_LOG", "/tmp/usage_log_site.jsonl")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import website  # noqa: E402  (also puts part_c/ on the import path)

if not website.support_db.DB_PATH.exists():
    website.support_db.build_db().close()


class handler(website.SiteHandler):
    pass
