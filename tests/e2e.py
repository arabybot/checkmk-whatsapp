"""A real Checkmk site installs the package, a service fails and recovers; a stand-in for ArabyBot's API records what arrives.

    python3 tests/e2e.py checkmk/check-mk-raw:2.4.0-latest dist/whatsapp_arabybot-1.0.0.mkp
"""
import http.server
import json
import subprocess
import sys
import threading
import time

IMAGE, PACKAGE = sys.argv[1:3]
got = []

SITE = r'''
all_hosts += ["web1|cmk-agent|tcp|ip-v4|site:cmk|lan|prod"]
ipaddresses.update({"web1": "127.0.0.1"})
host_attributes.update({"web1": {"ipaddress": "127.0.0.1"}})
custom_checks = [{
    "id": "11111111-1111-4111-8111-111111111111", "condition": {}, "options": {},
    "value": {"service_description": "Shop", "command_line": "echo waiting", "has_perfdata": False},
}] + globals().get("custom_checks", [])
extra_service_conf["check_interval"] = [{"id": "22222222-2222-4222-8222-222222222222", "condition": {}, "value": 60.0}] + extra_service_conf.get("check_interval", [])
host_contactgroups = [{"id": "33333333-3333-4333-8333-333333333333", "condition": {}, "value": "all"}] + host_contactgroups
service_contactgroups = [{"id": "44444444-4444-4444-8444-444444444444", "condition": {}, "value": "all"}] + service_contactgroups
contacts.update({"sara": {"alias": "Sara", "pager": "+20 100 123 4567", "email": "", "contactgroups": ["all"]}})
notification_rules = [{
    "rule_id": "55555555-5555-4555-8555-555555555555", "description": "WhatsApp", "comment": "", "docu_url": "",
    "disabled": False, "allow_disable": False, "contact_object": False, "contact_all": False, "contact_all_with_email": False,
    "contact_users": ["sara"], "match_services": ["Shop"],
    "notify_plugin": ("whatsapp_arabybot", ["key=abk_test", "template=server_alert", "language=en",
                                            "api=http://host.docker.internal:8099/api/v1"]),
}]
'''


class ArabyBot(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        got.append((self.path, self.headers["Authorization"], body))
        print("ArabyBot got", self.path, json.dumps(body, ensure_ascii=False), flush=True)
        status = 503 if len(got) == 1 else 200
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps({"success": status == 200, "error_code": "TRY_AGAIN", "message_en": "Shortly."}).encode())

    def log_message(self, *_):
        pass


def docker(*words, stdin=None, check=True):
    done = subprocess.run(["docker", *words], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if check and done.returncode:
        sys.exit("docker %s\n%s" % (" ".join(words), done.stdout))
    return done.stdout


def site(command, stdin=None, check=True):
    return docker("exec", "-i", "-u", "cmk", "cmk", "bash", "-lc", "cd && " + command, stdin=stdin, check=check)


def until(what, ready, seconds=150):
    end = time.time() + seconds
    while time.time() < end:
        if ready():
            return
        time.sleep(2)
    print(site("tail -n 60 var/log/notify.log; lq 'GET services\nColumns: host_name description state plugin_output\n'", check=False))
    sys.exit("Gave up waiting for " + what)


def service(state, output):
    site("lq", "COMMAND [%d] PROCESS_SERVICE_CHECK_RESULT;web1;Shop;%d;%s\n" % (time.time(), state, output))


threading.Thread(target=http.server.ThreadingHTTPServer(("0.0.0.0", 8099), ArabyBot).serve_forever, daemon=True).start()
docker("run", "-d", "--name", "cmk", "-e", "CMK_PASSWORD=stand-in", "--add-host", "host.docker.internal:host-gateway", IMAGE)
until("the site", lambda: docker("inspect", "-f", "{{.State.Health.Status}}", "cmk").strip() == "healthy", 240)
print(site("omd version"))

docker("cp", PACKAGE, "cmk:/tmp/package.mkp")
name, version = PACKAGE.split("/")[-1][: -len(".mkp")].rsplit("-", 1)
print(site("mkp add /tmp/package.mkp && mkp enable %s %s && mkp list && ls -l local/share/check_mk/notifications" % (name, version)))
site("cat > etc/check_mk/conf.d/zz_test.mk", SITE)
print(site("cmk -R"))
until("the service", lambda: "Shop" in site("lq", "GET services\nColumns: description\n", check=False))

service(0, "OK - the shop answers")
time.sleep(5)
service(2, "CRIT - the shop does not answer")
until("the problem and its second try", lambda: len(got) >= 2)
service(0, "OK - the shop answers again")
until("the recovery", lambda: len(got) >= 3)
time.sleep(5)

first, again, recovery = got
assert first == again, "the second try is not the same message"
path, key, body = first
assert path == "/api/v1/messages/template" and key == "Bearer abk_test", first
assert body["to"] == "201001234567" and body["template"] == "server_alert" and body["language"] == "en", body
assert body["variables"][0] in ("CRIT web1: Shop", "CRITICAL web1: Shop"), body
assert body["variables"][1].startswith("CRIT - the shop does not answer; 20"), body
assert recovery[2]["variables"][0] == "OK web1: Shop" and recovery[2]["reference"] != body["reference"], recovery
log = site("cat var/log/notify.log")
assert "WhatsApp to 2010...567: sent" in log and "abk_test" not in log.split("executing")[-1], log[-3000:]
print("All good.")
