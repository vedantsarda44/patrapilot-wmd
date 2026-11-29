"""Read-only demo server with fixed fictional data and preset answer routes."""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

WEB_ROOT = Path(__file__).resolve().parent

CASE = {
    "fictional": True,
    "applicant": "Mira Sen",
    "date_of_birth": "17 April 1997",
    "place_of_birth": "Pune",
    "appointment": "12 December 2026",
    "application": "Fresh passport",
    "scheme": "Normal",
}
CHECKLIST = [
    {"title": "Present-address proof", "description": "Review the current Passport Seva list and the document’s qualifiers."},
    {"title": "Date-of-birth proof", "description": "Confirm the category that applies to the applicant’s date of birth."},
    {"title": "Non-ECR evidence, if applicable", "description": "Check the official category list and supporting proof."},
]
ANSWERS = {
    "first-step": {
        "answer": "For this fictional fresh Normal adult example, check present-address proof, date-of-birth proof, and Non-ECR evidence if applicable. The official advisor’s list is indicative; confirm unusual circumstances with Passport Seva.",
        "sources": [
            {"title": "Passport Seva · Fresh document advisor", "url": "https://services1.passportindia.gov.in/psp/docAdvisor/attachmentAdvFreshInp"},
            {"title": "Passport Seva · Proof of address", "url": "https://services2.passportindia.gov.in/psp/ListDocuments"},
        ],
    },
    "name-difference": {
        "answer": "The example shows “Mira Sen” and “Mira S. Sen”. Compare both originals and confirm the intended application spelling. This preview does not decide which form is acceptable.",
        "sources": [
            {"title": "Passport Seva · Application instructions", "url": "https://www.passportindia.gov.in/AppOnlineProject/pdf/ApplicationformInstructionBooklet-V3.0.pdf"},
        ],
    },
    "final-authority": {
        "answer": "No. PatraPilot is an independent preparation tool. Passport Seva and passport authorities decide current requirements and whether submitted documents are accepted.",
        "sources": [
            {"title": "Passport Seva · Apply for a fresh passport", "url": "https://www.passportindia.gov.in/psp/ApplyFreshPassport"},
        ],
    },
}


class PreviewHandler(SimpleHTTPRequestHandler):
    server_version = "PatraPilotPreview/1.0"
    sys_version = ""

    def log_message(self, _format, *args):
        # The demo accepts no user-entered payloads and writes no request logs.
        return

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self'; font-src 'self'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path.startswith("/api/"):
            if parsed.query:
                self._json({"error": "Unknown preview route."}, 404)
            elif parsed.path == "/api/demo/case":
                self._json(CASE)
            elif parsed.path == "/api/demo/checklist":
                self._json({"fictional": True, "items": CHECKLIST})
            elif parsed.path.startswith("/api/demo/answer/"):
                preset = parsed.path.removeprefix("/api/demo/answer/")
                answer = ANSWERS.get(preset)
                self._json(answer if answer else {"error": "Unknown preset."}, 200 if answer else 404)
            else:
                self._json({"error": "Unknown preview route."}, 404)
            return
        if parsed.path not in {"/", "/index.html"}:
            self._json({"error": "Unknown preview route."}, 404)
            return
        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def _method_not_allowed(self):
        self.send_response(405)
        self.send_header("Allow", "GET, HEAD")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        self._method_not_allowed()

    def do_PUT(self):
        self._method_not_allowed()

    def do_PATCH(self):
        self._method_not_allowed()

    def do_DELETE(self):
        self._method_not_allowed()

    def do_OPTIONS(self):
        self._method_not_allowed()

    def do_HEAD(self):
        parsed = urlsplit(self.path)
        if parsed.path.startswith("/api/"):
            self._method_not_allowed()
            return
        if parsed.path not in {"/", "/index.html"}:
            self._json({"error": "Unknown preview route."}, 404)
            return
        if parsed.path == "/":
            self.path = "/index.html"
        super().do_HEAD()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: loopback only).")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    handler = partial(PreviewHandler, directory=str(WEB_ROOT))
    with ThreadingHTTPServer((args.host, args.port), handler) as server:
        print(f"PatraPilot fictional-only preview on http://{args.host}:{args.port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
