import os
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import urllib.request
import http.cookiejar

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

class ProxyHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/"):
            target = "https://election.we4shakthi.in" + self.path[4:]
            try:
                with opener.open(target) as resp:
                    body = resp.read()
                    self.send_response(resp.status)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(f'{{"error": "{str(e)}"}}'.encode())
        else:
            super().do_GET()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Running at http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), ProxyHandler).serve_forever()