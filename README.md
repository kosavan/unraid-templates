# MASHINA on Unraid

[Русский](README.ru.md) · [Docker template](templates/mashina.xml) · [Checks](https://github.com/kosavan/unraid-templates/actions/workflows/check.yml) · [Installation support](https://github.com/kosavan/unraid-templates/issues)

[MASHINA](https://github.com/kosavan/mashina) keeps fuel, maintenance, expenses and receipts on your own server. This [MIT-licensed](LICENSE) template installs the project's image `ghcr.io/kosavan/mashina:1.22.1`. Its default web port is **8289**. It uses a read-only container filesystem with one persistent data directory.

![Two cars in the fictional MASHINA garage](https://raw.githubusercontent.com/kosavan/mashina/v1.22.1/docs/assets/en/garage.png)

## First installation

1. Use a private local appdata share on a single storage pool. Keep the database and its SQLite files together. For a new garage, open the Unraid terminal and run the commands below. Adjust the path if you changed the appdata location. The command stops if the directory already exists. Never apply fresh setup to an existing garage.

   ```sh
   garage=/mnt/user/appdata/mashina
   mkdir -m 700 "$garage" && chown 10001:10001 "$garage"
   ```

2. Download [mashina.xml](https://raw.githubusercontent.com/kosavan/unraid-templates/main/templates/mashina.xml). For a manual installation save it on the Unraid flash drive as `/boot/config/plugins/dockerMan/templates-user/my-MASHINA.xml`. Keep any existing template. In **Docker → Add Container**, select **MASHINA** under user templates. Check the image tag, host port, appdata path and extra parameters against the XML before applying. If the interface leaves a value blank, use the matching `Default` from the XML. Set the two switches to `0` for direct LAN testing.
3. In **Docker → MASHINA → Console** run the following command and choose a username and a unique password of at least 12 characters. The first account is created locally. Keep credentials out of XML and shell history.

   ```sh
   /app/.venv/bin/python -m backend.cli create-admin
   ```

4. Open **WebUI** on a trusted network. At `/api/v1/health`, check for version `1.22.1` and schema `007`. Sign in, add a test vehicle and verify that it survives a restart. If startup fails, check that UID and GID 10001 can write to the selected directory. Keep privileged mode off.

The host port may be reachable on every interface. Restrict it to a trusted network. For remote access and PWA installation configure an [HTTPS reverse proxy](https://github.com/kosavan/mashina/blob/v1.22.1/docs/self-hosting.md), set **Browser origin** to the exact HTTPS origin, set **Secure cookies** to `1` and use the HTTPS address. The optional [machine API](https://github.com/kosavan/mashina/blob/v1.22.1/docs/machine-access.md) is off by default.

## Update and rollback

The image is pinned. Synchronize every device, keep browser storage intact and stop new writes. Make a full verified backup with attachments and save the current XML, image and settings privately. Stop the old container before changing the version. Keep the same data path and browser origin. After updating, check health, sign in, open a receipt and verify queued edits. For rollback, stop the new container, preserve newer records separately and restore the previous image with its matching archive and settings. See [the full recovery guide](https://github.com/kosavan/mashina/blob/v1.22.1/docs/updating.md). Never run two instances against one data directory.

## Checks and limitations

Run `python3 tests/check.py --online` for XML and image links. The [Linux CI workflow](.github/workflows/check.yml) tests Docker with isolated bind mounts, admin creation, login, a repeated operation after container recreation, an upgrade from 1.22.0 and a backup/restore drill. CI uses an ephemeral loopback port. Unraid's template editor, storage driver and Community Apps review need separate verification.

For application bugs use [MASHINA issues](https://github.com/kosavan/mashina/issues). Redact personal data, keys and credentials before reporting a problem.
