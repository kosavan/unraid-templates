"""Run on an ephemeral Linux runner. Only isolated, randomly named fixtures are used."""
from contextlib import contextmanager
import hashlib
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import build_opener, HTTPCookieProcessor, Request, urlopen
import uuid

from check import APP, IMAGE, check

PYTHON = "/app/.venv/bin/python"
PREVIOUS = "ghcr.io/kosavan/mashina:1.22.0"
RESTORE_URL = (
    "https://raw.githubusercontent.com/kosavan/mashina/"
    "c8f6960a041fc62aefeca6d83eb2304c4641c765/tools/check_container_restore.py"
)
RESTORE_SHA256 = "5aa9b2f3715f74749493e0279f9bef9fb1ddace7ca16c5656d629bb921bb2e14"


def docker(*args, stdin=None):
    return subprocess.check_output(["docker", *args], input=stdin).decode().strip()


@contextmanager
def serve(image, directory):
    options = ["--network", APP.findtext("Network"), *APP.findtext("ExtraParams").split()]
    for config in APP.findall("Config"):
        target = config.get("Target")
        if config.get("Type") == "Port":
            options += ["-p", f"127.0.0.1::{target}"]
        elif config.get("Type") == "Path":
            options += ["-v", f"{directory}:{target}:{config.get('Mode')}"]
        elif config.get("Type") == "Variable":
            options += ["-e", target + "=" + config.get("Default").split("|")[0]]
    cid = docker("run", "-d", *options, image)
    try:
        address = "http://" + docker("port", cid, "8000/tcp")
        for _ in range(60):
            try:
                with urlopen(address + "/api/v1/health", timeout=3) as res:
                    health = json.load(res)
                break
            except (URLError, OSError):
                time.sleep(1)
        else:
            raise RuntimeError("The test container never reached the health endpoint")
        assert health == {"version": image.split(":")[-1], "schema": "007", "status": "ok"}
        assert docker("exec", cid, "id", "-u") == "10001"
        assert docker("exec", cid, "id", "-g") == "10001"
        assert docker("inspect", "-f", "{{.HostConfig.ReadonlyRootfs}}", cid) == "true"
        assert docker("inspect", "-f", "{{.HostConfig.Privileged}}", cid) == "false"
        print(f"{health['version']} passed health, schema and runtime checks.", flush=True)
        yield cid, address
    finally:
        docker("stop", cid)
        docker("rm", cid)


def exercise(image, directory, *, create, restore, credentials, mutation):
    with serve(image, directory) as (cid, address):
        opener = build_opener(HTTPCookieProcessor(CookieJar()))
        headers = {"Content-Type": "application/json", "Origin": address}

        def api(endpoint, data=None):
            body = json.dumps(data).encode() if data is not None else None
            request = Request(address + "/api/v1/" + endpoint, body, headers)
            with opener.open(request, timeout=15) as result:
                return json.load(result)

        assert api("setup")["required"] is create
        if create:
            # Exercise the interactive CLI with a one-use password delivered by stdin.
            cli = ["docker", "exec", "-i", cid, PYTHON, "-m", "backend.cli", "create-admin"]
            inputs = [credentials["username"], credentials["password"], credentials["password"], ""]
            subprocess.run(cli, input="\n".join(inputs), text=True, capture_output=True, check=True)
            assert not api("setup")["required"]
        headers["X-CSRF-Token"] = api("login", credentials)["csrf"]
        api("mutate", mutation)  # Replay the same operation across a restart / upgrade.
        cars = api("state")["vehicles"]
        assert [(car["id"], car["name"]) for car in cars] == [(mutation["id"], "CI test car")]
        print("Login and idempotent vehicle write passed.", flush=True)
        if restore:
            with urlopen(RESTORE_URL, timeout=30) as response:
                script = response.read()
            assert hashlib.sha256(script).hexdigest() == RESTORE_SHA256
            print(docker("exec", "-i", cid, PYTHON, "-", stdin=script))


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("This test expects an ephemeral GitHub-hosted runner")
    check()
    for image in [IMAGE, PREVIOUS]:
        subprocess.run(["docker", "pull", "--quiet", image], check=True)
    for starting_image in (IMAGE, PREVIOUS):
        # The runner is disposable. Each scenario gets a dedicated empty local bind mount.
        directory = Path(tempfile.mkdtemp(prefix="mashina-test-", dir=os.environ["RUNNER_TEMP"]))
        subprocess.run(["sudo", "chown", "10001:10001", str(directory)], check=True)
        fixtures = {
            "credentials": {"username": "ci-owner", "password": secrets.token_urlsafe(32)},
            "mutation": {
                "entity": "vehicle", "action": "create", "id": str(uuid.uuid4()),
                "operation_id": str(uuid.uuid4()), "data": {"name": "CI test car"},
            },
        }
        exercise(starting_image, directory, create=True, restore=False, **fixtures)
        exercise(IMAGE, directory, create=False, restore=starting_image == PREVIOUS, **fixtures)
    print("Fresh install, recreation on the same mount and upgrade passed.")


if __name__ == "__main__":
    main()
