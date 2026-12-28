import json
import os
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILE_ID = "test-profile"
ADDRESS = "172.20.15.66/32"
EXISTING = [
    {"address": "172.20.10.25/32", "description": "EQ01"},
    {"host": "cloudflareaccess.com"},
]


class CloudflareHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def respond(self, status, result=None, errors=None, result_info=None):
        body = {"success": status == 200, "result": result, "errors": errors or []}
        if result_info is not None:
            body["result_info"] = result_info
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        server = self.server
        if server.auth_error:
            self.respond(403, errors=[{"message": "Authentication error"}])
        elif self.path.endswith("/include"):
            self.respond(200, server.includes, result_info=server.result_info)
        elif self.path.endswith("/devices/policy"):
            self.respond(
                200,
                {
                    "policy_id": PROFILE_ID if server.default_profile else "other",
                    "include": server.includes,
                    "exclude": server.excludes,
                },
            )
        elif self.path.endswith("/devices/policy/" + PROFILE_ID):
            self.respond(
                200,
                {
                    "policy_id": PROFILE_ID,
                    "include": server.includes,
                    "exclude": server.excludes,
                },
            )
        else:
            self.respond(404, errors=[{"message": "Unexpected path"}])

    def do_PUT(self):
        server = self.server
        expected = "/devices/policy" + (
            "" if server.default_profile else "/" + PROFILE_ID
        ) + "/include"
        if not self.path.endswith(expected):
            self.respond(404, errors=[{"message": "Unexpected path"}])
            return
        server.includes = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        server.writes += 1
        self.respond(200, server.includes)


class WarpSplitTunnelTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), CloudflareHandler)
        self.server.includes = [dict(entry) for entry in EXISTING]
        self.server.excludes = []
        self.server.default_profile = True
        self.server.auth_error = False
        self.server.result_info = None
        self.server.writes = 0
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def run_playbook(self):
        env = os.environ.copy()
        env.update(CLOUDFLARE_API_TOKEN="test-token", CLOUDFLARE_ACCOUNT_ID="test")
        return subprocess.run(
            [
                "ansible-playbook",
                "-i",
                "playbooks/hosts.yml",
                "playbooks/setup.yml",
                "--tags",
                "warp",
                "-e",
                "cloudflare_warp_profile_id=" + PROFILE_ID,
                "-e",
                f"cloudflare_warp_api_url=http://127.0.0.1:{self.server.server_port}",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )

    def test_default_profile_preserves_entries_and_is_idempotent(self):
        first = self.run_playbook()
        self.assertEqual(first.returncode, 0, first.stdout)
        self.assertEqual(
            self.server.includes, EXISTING + [{"address": ADDRESS, "description": "EQ01"}]
        )
        second = self.run_playbook()
        self.assertEqual(second.returncode, 0, second.stdout)
        self.assertEqual(self.server.writes, 1)

    def test_custom_profile_uses_its_own_endpoint(self):
        self.server.default_profile = False
        result = self.run_playbook()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.server.writes, 1)
        self.assertEqual(self.server.includes[:-1], EXISTING)
        self.assertEqual(self.server.includes[-1]["address"], ADDRESS)

    def test_exclude_mode_is_not_changed(self):
        self.server.excludes = [{"address": "10.0.0.0/8"}]
        result = self.run_playbook()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refusing to change its split-tunnel mode", result.stdout)
        self.assertEqual(self.server.writes, 0)

    def test_authentication_errors_are_reported(self):
        self.server.auth_error = True
        result = self.run_playbook()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Authentication error", result.stdout)
        self.assertEqual(self.server.writes, 0)

    def test_incomplete_include_list_is_not_overwritten(self):
        self.server.result_info = {"total_count": len(EXISTING) + 1}
        result = self.run_playbook()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Could not read the complete WARP include list", result.stdout)
        self.assertEqual(self.server.writes, 0)


if __name__ == "__main__":
    unittest.main()
