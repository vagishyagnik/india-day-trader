#!/usr/bin/env python3
import argparse
import datetime
import http.server
import os
import sys
import urllib.parse
import webbrowser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common  # noqa: E402
import kite  # noqa: E402
import market  # noqa: E402

SESSION = "trader/kite_session.json"


def wait_for_request_token(port):
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got["token"] = (q.get("request_token") or [None])[0]
            got["status"] = (q.get("status") or [None])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Login captured. You can close this tab.")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", port), Handler)
    while "token" not in got:
        srv.handle_request()
    srv.server_close()
    return got


def main(argv=None):
    p = argparse.ArgumentParser(description="Daily Zerodha login: saves a fresh access token.")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--session", default=SESSION)
    a = p.parse_args(argv)
    common.load_env()
    key, secret = os.environ.get("KITE_API_KEY"), os.environ.get("KITE_API_SECRET")
    if not key or not secret:
        print("No Kite keys found. Open Terminal and run: python3 <plugin>/tools/setup.py (never paste keys in chat).")
        return 1
    url = kite.LOGIN + urllib.parse.quote(key)
    print("Redirect URL registered in your Kite app must be http://127.0.0.1:%d/callback" % a.port)
    print("Opening: " + url)
    webbrowser.open(url)
    got = wait_for_request_token(a.port)
    if not got.get("token") or got.get("status") not in (None, "success"):
        print("Login did not return a request_token (status %s)." % got.get("status"))
        return 1
    try:
        data = kite.exchange_token(key, secret, got["token"])
    except kite.KiteError as e:
        print("Token exchange failed: %s" % e)
        return 1
    day = market.to_ist(common.now_utc()).date().isoformat()
    common.write_json(a.session, {"api_key": key, "access_token": data["access_token"], "date": day})
    os.chmod(a.session, 0o600)
    print("Saved %s for %s. Tokens expire around 6 AM IST; run this again each trading day." % (a.session, day))
    return 0


if __name__ == "__main__":
    sys.exit(main())
