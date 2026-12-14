"""api/index.py: the whole one-page site as one Vercel Python function.

Vercel runs Python as a `handler` class built on BaseHTTPRequestHandler, which is exactly what
website.py's SiteHandler already is, so this file only adapts two things to Vercel:
- the disk is read-only except /tmp, so the Part C database and the chat's usage log go there;
- the database is built from part_c/data/*.csv when a fresh instance starts;
- Vercel calls the function as /api/index, so the visitor's real path arrives as ?__path=... .
Resolving a ticket therefore lasts only while that instance is warm; the CSVs never change.
The Groq key comes from the GROQ_API_KEY environment variable set in Vercel's project settings.
"""
import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

os.environ.setdefault("SUPPORT_DB", "/tmp/support.db")
os.environ.setdefault("SITE_USAGE_LOG", "/tmp/usage_log_site.jsonl")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import website  # noqa: E402  (also puts part_c/ on the import path)

if not website.support_db.DB_PATH.exists():
    website.support_db.build_db().close()


def original_path(path):
    """Vercel calls this function as /api/index; vercel.json passes the visitor's real path along
    as ?__path=... . Turn '/api/index?__path=suggest&q=98' back into '/suggest?q=98'."""
    parts = urlsplit(path)
    query = parse_qsl(parts.query, keep_blank_values=True)
    real = [value for key, value in query if key == "__path"]
    if not real:
        return path
    rest = urlencode([(key, value) for key, value in query if key != "__path"])
    return "/" + real[0] + ("?" + rest if rest else "")


class handler(website.SiteHandler):
    def parse_request(self):
        ok = super().parse_request()  # reads the request line and sets self.path
        if ok:
            self.path = original_path(self.path)
        return ok
