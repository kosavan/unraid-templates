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
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPCookieProcessor, Request, urlopen
import uuid

from check import APP, IMAGE, check

PYTHON = "/app/.venv/bin/python"
PREVIOUS = "ghcr.io/kosavan/mashina:1.22.1"
EARLIER = "ghcr.io/kosavan/mashina:1.22.0"
RESTORE_URL = (
    "https://raw.githubusercontent.com/kosavan/mashina/"
    "c8f6960a041fc62aefeca6d83eb2304c4641c765/tools/check_container_restore.py"
)
RESTORE_SHA256 = "5aa9b2f3715f74749493e0279f9bef9fb1ddace7ca16c5656d629bb921bb2e14"


def docker(*args, stdin=None, env=None):
    return subprocess.check_output(["docker", *args], input=stdin, env=env).decode().strip()


@contextmanager
def serve(image, directory, setup_code):
    options = ["--network", APP.findtext("Network"), *APP.findtext("ExtraParams").split()]
    env = os.environ.copy()
    for config in APP.findall("Config"):
        target = config.get("Target")
        if config.get("Type") == "Port":
            options += ["-p", f"127.0.0.1::{target}"]
        elif config.get("Type") == "Path":
            options += ["-v", f"{directory}:{target}:{config.get('Mode')}"]
        elif target == "MASHINA_BOOTSTRAP_TOKEN":
            # Keep the code out of CLI arguments. Recreate with an empty field after setup.
            if image == IMAGE:
                env[target] = setup_code
                options += ["-e", target]
        elif config.get("Type") == "Variable":
            options += ["-e", target + "=" + config.get("Default").split("|")[0]]
    cid = docker("run", "-d", *options, image, env=env)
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
        for path in ("/app/data", "/app/data/mashina.db"):
            assert docker("exec", cid, "stat", "-c", "%u:%g", path) == "10001:10001"
        assert docker("inspect", "-f", "{{.HostConfig.ReadonlyRootfs}}", cid) == "true"
        assert docker("inspect", "-f", "{{.HostConfig.Privileged}}", cid) == "false"
        print(f"{health['version']} passed health, schema and runtime checks.", flush=True)
        yield cid, address
    finally:
        docker("stop", cid)
        docker("rm", cid)


def exercise(image, directory, *, create, restore, credentials, mutation, setup_code):
    with serve(image, directory, setup_code if create else "") as (cid, address):
        opener = build_opener(HTTPCookieProcessor(CookieJar()))
        headers = {"Content-Type": "application/json", "Origin": address}

        def api(endpoint, data=None):
            body = json.dumps(data).encode() if data is not None else None
            request = Request(address + "/api/v1/" + endpoint, body, headers)
            with opener.open(request, timeout=15) as result:
                return json.load(result)

        def reject_setup(payload, expected):
            try:
                api("setup", payload)
            except HTTPError as error:
                with error:
                    assert error.code == expected, error.code
            else:
                raise AssertionError("Unexpected owner creation")

        status = api("setup")
        assert status["required"] is create
        setup = {**credentials, "bootstrap_token": setup_code}
        if create and image == IMAGE:
            assert status == {"required": True, "method": "installer"}
            reject_setup(credentials, 403)
            reject_setup({**setup, "bootstrap_token": secrets.token_urlsafe(32)}, 403)
            assert api("setup", setup)["is_admin"] is True
        elif create:
            # Old installations were initialized with the CLI.
            cli = ["docker", "exec", "-i", cid, PYTHON, "-m", "backend.cli", "create-admin"]
            inputs = [credentials["username"], credentials["password"], credentials["password"], ""]
            subprocess.run(cli, input="\n".join(inputs), text=True, capture_output=True, check=True)
        assert api("setup") == {"required": False}
        reject_setup({**setup, "username": "second-owner"}, 409)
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
    images = (IMAGE, PREVIOUS, EARLIER)
    for image in images:
        subprocess.run(["docker", "pull", "--quiet", image], check=True)
    for starting_image in images:
        # The runner is disposable. Each scenario gets a dedicated empty local bind mount.
        directory = Path(tempfile.mkdtemp(prefix="mashina-test-", dir=os.environ["RUNNER_TEMP"]))
        subprocess.run(["sudo", "chown", "10001:10001", str(directory)], check=True)
        fixtures = {
            "setup_code": secrets.token_urlsafe(32),
            "credentials": {"username": "ci-owner", "password": secrets.token_urlsafe(32)},
            "mutation": {
                "entity": "vehicle", "action": "create", "id": str(uuid.uuid4()),
                "operation_id": str(uuid.uuid4()), "data": {"name": "CI test car"},
            },
        }
        exercise(starting_image, directory, create=True, restore=False, **fixtures)
        exercise(IMAGE, directory, create=False, restore=starting_image == PREVIOUS, **fixtures)
    print("Web setup, registration lock, recreation and upgrades on unchanged mounts passed.")


if __name__ == "__main__":
    main()
