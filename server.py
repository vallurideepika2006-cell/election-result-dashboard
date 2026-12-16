from http.server import HTTPServer, SimpleHTTPRequestHandler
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

print("Running at http://localhost:8000")
HTTPServer(("0.0.0.0", 8000), ProxyHandler).serve_forever()
