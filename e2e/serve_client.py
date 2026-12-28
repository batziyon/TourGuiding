"""Serve React's built site and support client-side navigation."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

os.chdir(Path(__file__).resolve().parents[1] / "client" / "build")
class SPA(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not Path(self.translate_path(self.path)).exists():
            self.path = "/index.html"
        super().do_GET()
ThreadingHTTPServer(("127.0.0.1", 3000), SPA).serve_forever()
