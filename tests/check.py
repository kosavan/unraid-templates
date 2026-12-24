"""Static template checks. Run with --online to verify upstream screenshots and icon."""
from pathlib import Path
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
APP = ET.parse(ROOT / "templates" / "mashina.xml").getroot()
PROFILE = ET.parse(ROOT / "ca_profile.xml").getroot()
IMAGE = "ghcr.io/kosavan/mashina:1.23.0"
BASE = "https://github.com/kosavan/unraid-templates"


def check(online=False):
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    assert PROFILE.tag == "CommunityApplications" and PROFILE.findtext("Profile").strip()
    assert PROFILE.findtext("WebPage") == BASE
    assert APP.tag == "Container" and APP.get("version") == "2"
    assert re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", APP.findtext("Name"))
    assert APP.findtext("Repository") == IMAGE
    assert APP.findtext("Network") == "bridge"
    assert APP.findtext("Privileged") == "false"
    assert APP.findtext("Project") == "https://github.com/kosavan/mashina"
    assert APP.findtext("Support") == BASE + "/issues"
    assert APP.findtext("TemplateURL") == (
        "https://raw.githubusercontent.com/kosavan/unraid-templates/main/templates/mashina.xml"
    )
    assert APP.findtext("Category") == "Productivity:"
    assert APP.findtext("Overview").strip() and len(APP.findall("Requires")) == 1
    assert "create-admin" not in ET.tostring(APP, encoding="unicode")
    assert APP.find("PostArgs") is None
    assert APP.findtext("ExtraParams").split() == [
        "--user=99:100", "--init", "--read-only", "--tmpfs=/tmp:rw,size=128m,mode=1777",
        "--cap-drop=ALL", "--security-opt=no-new-privileges", "--stop-timeout=30",
    ]
    configs = {item.get("Target"): item for item in APP.findall("Config")}
    assert len(configs) == len(APP.findall("Config")) == 6
    setup = configs["MASHINA_BOOTSTRAP_TOKEN"]
    assert setup.get("Mask") == "true" and setup.get("Required") == "false"
    assert setup.get("Display") == "always"
    for item in configs.values():
        assert not item.text and set(item.attrib) == {
            "Name", "Target", "Default", "Mode", "Description", "Type", "Display", "Required", "Mask"
        }
    assert APP.findtext("WebUI") == "http://[IP]:[PORT:8000]"
    for target, kind, mode, default in [
        ("8000", "Port", "tcp", "8289"),
        ("/app/data", "Path", "rw", "/mnt/user/appdata/mashina"),
        ("MASHINA_BOOTSTRAP_TOKEN", "Variable", "", ""),
        ("MASHINA_ORIGIN", "Variable", "", ""),
        ("MASHINA_SECURE_COOKIES", "Variable", "", "0|1"),
        ("MASHINA_API_ENABLED", "Variable", "", "0|1"),
    ]:
        cfg = configs[target]
        assert (cfg.get("Type"), cfg.get("Mode"), cfg.get("Default")) == (kind, mode, default)
    assert APP.findtext("Icon") == PROFILE.findtext("Icon")
    images = [APP.findtext("Icon")] + [s.text for s in APP.findall("Screenshot")]
    assert len(images) == 3
    for url in images:
        assert url.startswith("https://raw.githubusercontent.com/kosavan/mashina/v1.23.0/")
        if online:
            with urllib.request.urlopen(url, timeout=30) as response:
                assert response.read(8) == b"\x89PNG\r\n\x1a\n"
    print("XML, MIT license, mount, WebUI and container settings passed.")
    if online:
        print("Release icon and two screenshots are publicly accessible PNGs.")


if __name__ == "__main__":
    check("--online" in sys.argv)
