import argparse
import json
import logging
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT= Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_dashboard_snapshot import build_snapshot


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT/"frontend"), **kwargs)

    def send_json(self, status, payload):
        body= json.dumps(payload, allow_nan= False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path= urlsplit(self.path).path
        if path in ("/snapshot.json", "/api/snapshot"):
            try:
                payload= build_snapshot()
                self.send_json(200, payload)
            except Exception:
                logging.error("Dashboard snapshot generation failed")
                self.send_json(503, {"error": "Dashboard data unavailable"})
            return
        if path.startswith("/api/"):
            self.send_json(404, {"error": "Unknown endpoint"})
            return
        super().do_GET()


def main():
    parser= argparse.ArgumentParser(description="Serve the local Dhundh dashboard and snapshot API")
    parser.add_argument("--port", type=int, default=8000)
    args= parser.parse_args()
    server= ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    print(f"Dhundh local dashboard: http://127.0.0.1:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__== "__main__":
    main()
