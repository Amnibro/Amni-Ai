"""Polite HTTPS fetcher: allow-list, robots.txt, per-host rate limit, size cap."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import defaultdict
from pathlib import Path

UA = "AdamSelfLearn/0.2 (Amni-Ai ground-up learner; public reference sources only)"


class PoliteFetcher:
    def __init__(self, allow, rate=1.0, timeout=20, max_bytes=3_000_000, log_path=None):
        self.allow = {h.lower() for h in allow}
        self.rate = float(rate)
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.log_path = Path(log_path) if log_path else None
        self.last = defaultdict(float)
        self.robots = {}
        self.requests = 0

    def _log(self, rec):
        if not self.log_path:
            return
        rec = dict(rec)
        rec["t"] = time.time()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def robots_ok(self, url):
        u = urllib.parse.urlparse(url)
        host = u.netloc.lower()
        rp = self.robots.get(host)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            robots_url = f"https://{host}/robots.txt"
            try:
                req = urllib.request.Request(robots_url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    body = r.read(200_000).decode("utf-8", "replace")
                rp.parse(body.splitlines())
            except urllib.error.HTTPError as e:
                # RFC 9309: 4xx means no robots rules; 5xx / other failures stay conservative.
                if 400 <= int(e.code) < 500:
                    rp.parse([])
                else:
                    rp.disallow_all = True
            except Exception:
                rp.disallow_all = True
            self.robots[host] = rp
        return rp.can_fetch(UA, url)

    def get(self, url, accept=None):
        u = urllib.parse.urlparse(url)
        host = u.netloc.lower()
        if u.scheme != "https" or host not in self.allow:
            self._log({"url": url, "status": "blocked-not-allowlisted"})
            return None
        if not self.robots_ok(url):
            self._log({"url": url, "status": "blocked-robots"})
            return None
        wait = self.rate - (time.time() - self.last[host])
        if wait > 0:
            time.sleep(wait)
        self.last[host] = time.time()
        headers = {"User-Agent": UA}
        if accept:
            headers["Accept"] = accept
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = r.read(self.max_bytes)
            self.requests += 1
            self._log({"url": url, "status": "ok", "bytes": len(data)})
            return data
        except urllib.error.HTTPError as e:
            self._log({"url": url, "status": f"http-{e.code}"})
            return None
        except Exception as e:
            self._log({"url": url, "status": "error", "error": str(e)[:200]})
            return None

    def get_text(self, url, accept=None):
        data = self.get(url, accept=accept)
        if data is None:
            return None
        return data.decode("utf-8", "replace")
