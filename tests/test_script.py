"""The script as Checkmk calls it, against a stand-in for ArabyBot's API."""
import http.server
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "whatsapp_arabybot"
PROBLEM = {
    "WHAT": "SERVICE", "NOTIFICATIONTYPE": "PROBLEM", "HOSTNAME": "web1", "SERVICEDESC": "Shop", "SERVICESTATE": "CRITICAL",
    "SERVICEOUTPUT": "The shop does\tnot answer\nHTTP 502", "HOSTSTATE": "UP", "HOSTOUTPUT": "PING OK", "CONTACTNAME": "sara",
    "CONTACTPAGER": "+20 100 123 4567", "SHORTDATETIME": "2026-12-23 09:10:00", "MICROTIME": "1798010000000001",
    "NOTIFICATIONCOMMENT": "", "NOTIFICATIONAUTHOR": "",
}
RULE = ["key=abk_test", "template=server_alert", "language=en"]


class ArabyBot(http.server.BaseHTTPRequestHandler):
    answers, got = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.got.append((self.path, self.headers["Authorization"], body))
        status, answer = self.answers.pop(0) if self.answers else (200, {"success": True})
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/elsewhere")
        self.end_headers()
        self.wfile.write(json.dumps(answer).encode())

    do_GET = do_POST

    def log_message(self, *_):
        pass


class Script(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ArabyBot)
        cls.api = "api=http://127.0.0.1:%d/v1" % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        ArabyBot.answers, ArabyBot.got = [], []

    def run_script(self, context, rule, env=None, bulk=None):
        given = dict(env or {}, PATH=os.environ["PATH"])
        parameters = {"PARAMETER_%d" % (n + 1): text for n, text in enumerate([*rule, self.api])}
        stdin = ""
        if bulk is None:
            given.update({"NOTIFY_" + name: text for name, text in {**context, **parameters}.items()})
        else:
            blocks = ["".join("%s=%s\n" % (k, v.replace("\n", "\x01")) for k, v in block.items()) for block in [parameters, *bulk]]
            stdin = "\n".join(blocks)
        done = subprocess.run([sys.executable, str(SCRIPT), *(["--bulk"] if bulk is not None else [])], env=given, input=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
        self.assertNotRegex(done.stdout, "abk_[a-z]")  # the key never reaches the log
        return done.returncode, done.stdout

    def test_a_problem(self):
        code, said = self.run_script(PROBLEM, RULE)
        self.assertEqual((code, said), (0, "WhatsApp to 2010...567: sent\n"))
        path, key, body = ArabyBot.got[0]
        self.assertEqual((path, key), ("/v1/messages/template", "Bearer abk_test"))
        self.assertRegex(body.pop("reference"), r"^checkmk-[0-9a-f]{32}$")
        self.assertEqual(body, {"to": "201001234567", "template": "server_alert", "language": "en", "variables": [
            "CRITICAL web1: Shop", "The shop does not answer; HTTP 502; 2026-12-23 09:10:00"]})

    def test_the_other_events(self):
        for kind, extra, head in (
            ("RECOVERY", {"SERVICESTATE": "OK"}, "OK web1: Shop"),
            ("PROBLEM", {"WHAT": "HOST", "HOSTSTATE": "DOWN"}, "DOWN web1"),
            ("ACKNOWLEDGEMENT", {"NOTIFICATIONCOMMENT": "on it", "NOTIFICATIONAUTHOR": "sara"}, "Acknowledged web1: Shop"),
            ("DOWNTIMECANCELLED", {}, "Downtime cancelled web1: Shop"),
            ("ALERTHANDLER (OK)", {}, "Alert handler web1: Shop"),
        ):
            self.run_script({**PROBLEM, **extra, "NOTIFICATIONTYPE": kind}, RULE)
            self.assertEqual(ArabyBot.got[-1][2]["variables"][0], head)
        self.assertTrue(ArabyBot.got[2][2]["variables"][1].startswith("sara: on it; The shop"))

    def test_a_refused_message_is_not_tried_again(self):
        ArabyBot.answers = [(401, {"error_code": "INVALID_KEY", "message_en": "This key does not work."})]
        code, said = self.run_script(PROBLEM, RULE)
        self.assertEqual((code, len(ArabyBot.got)), (2, 1))
        self.assertIn("INVALID_KEY: This key does not work.", said)

    def test_a_busy_moment_is_tried_again_with_the_same_message(self):
        ArabyBot.answers = [(503, {})]
        self.assertEqual(self.run_script(PROBLEM, RULE)[0], 0)
        self.assertEqual(len(ArabyBot.got), 2)
        self.assertEqual(ArabyBot.got[0], ArabyBot.got[1])

    def test_a_longer_failure_is_left_to_checkmk(self):
        ArabyBot.answers = [(503, {})] * 3
        self.assertEqual(self.run_script(PROBLEM, RULE)[0], 1)
        self.run_script(PROBLEM, RULE)
        self.assertEqual(len({body["reference"] for _, _, body in ArabyBot.got}), 1)

    def test_an_unconfirmed_message_does_not_go_again(self):
        ArabyBot.answers = [(202, {"error_code": "UNCERTAIN"})]
        code, said = self.run_script(PROBLEM, RULE)
        self.assertEqual((code, len(ArabyBot.got)), (0, 1))
        self.assertIn("not confirmed yet", said)

    def test_the_key_does_not_follow_a_redirect(self):
        ArabyBot.answers = [(302, {})]
        self.assertEqual(self.run_script(PROBLEM, RULE)[0], 2)
        self.assertEqual(len(ArabyBot.got), 1)

    def test_the_key_in_a_file(self):
        with tempfile.TemporaryDirectory() as site:
            self.assertEqual(self.run_script(PROBLEM, RULE[1:], {"OMD_ROOT": site})[0], 2)
            os.mkdir(os.path.join(site, "etc"))
            pathlib.Path(site, "etc", "arabybot.key").write_text("abk_file\n")
            self.assertEqual(self.run_script(PROBLEM, RULE[1:], {"OMD_ROOT": site})[0], 0)
        self.assertEqual([got[1] for got in ArabyBot.got], ["Bearer abk_file"])

    def test_what_is_missing_is_said(self):
        self.assertIn('"Pager address" of sara', self.run_script({**PROBLEM, "CONTACTPAGER": ""}, RULE)[1])
        self.assertIn("not a phone number", self.run_script({**PROBLEM, "CONTACTPAGER": "sara"}, [*RULE, "to=100"])[1])
        code, said = self.run_script(PROBLEM, ["secret words", *RULE])
        self.assertEqual(code, 2)
        self.assertNotIn("secret", said)
        self.assertEqual(ArabyBot.got, [])

    def test_several_phones_and_a_plain_text(self):
        self.run_script(PROBLEM, ["key=abk_test", "to=00201001234567, 966501234567, 201001234567", "from=+20 155 000 0000"])
        self.assertEqual([body["to"] for _, _, body in ArabyBot.got], ["201001234567", "966501234567"])
        path, _, body = ArabyBot.got[0]
        self.assertEqual((path, body["from"]), ("/v1/messages/text", "201550000000"))
        self.assertTrue(body["text"].startswith("CRITICAL web1: Shop\n\nThe shop does not answer; HTTP 502"))

    def test_a_bulk_is_one_message(self):
        more = [{**PROBLEM, "HOSTNAME": "web%d" % n, "MICROTIME": str(n)} for n in range(1, 31)]
        self.assertEqual(self.run_script(None, RULE, bulk=more[:2])[0], 0)
        self.assertEqual(ArabyBot.got[0][2]["variables"], [
            "2 notifications from 2 hosts",
            "CRITICAL web1: Shop (The shop does not answer; HTTP 502); CRITICAL web2: Shop (The shop does not answer; HTTP 502)"])
        self.run_script(None, RULE, bulk=more)
        head, body = ArabyBot.got[1][2]["variables"]
        self.assertEqual(head, "30 notifications from 30 hosts")
        self.assertRegex(body, r"; and \d+ more$")
        self.assertLessEqual(len(body), 600)
        self.run_script(None, RULE, bulk=more[:1])
        self.assertEqual(ArabyBot.got[2][2]["variables"][0], "CRITICAL web1: Shop")


if __name__ == "__main__":
    unittest.main()
