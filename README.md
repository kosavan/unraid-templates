# MASHINA on Unraid

[Русский](README.ru.md) · [Docker template](templates/mashina.xml) · [Checks](https://github.com/kosavan/unraid-templates/actions/workflows/check.yml) · [Installation support](https://github.com/kosavan/unraid-templates/issues)

[MASHINA](https://github.com/kosavan/mashina) keeps fuel, maintenance, expenses and receipts on your own server. This [MIT-licensed](LICENSE) template installs the project's image `ghcr.io/kosavan/mashina:1.23.0`. Its default web port is **8289**. It uses a read-only container filesystem with one persistent data directory.

![Two cars in the fictional MASHINA garage](https://raw.githubusercontent.com/kosavan/mashina/v1.23.0/docs/assets/en/garage.png)

## First installation without a terminal

Use these steps only for a **new garage**. If you already have data or a MASHINA template, follow [Update and rollback](#update-and-rollback).

1. Keep the `appdata` share on one private local pool. Make sure `/mnt/user/appdata/mashina` **does not exist**. Leave it for Unraid to create. Do not export the data over the network or grant other containers access to this directory or its parent. The template runs as `99:100` (`nobody:users`), an identity shared by other Unraid services.
2. Download [mashina.xml](https://raw.githubusercontent.com/kosavan/unraid-templates/main/templates/mashina.xml). For a manual installation save it on the Unraid flash drive as `/boot/config/plugins/dockerMan/templates-user/my-MASHINA.xml`. In **Docker → Add Container**, select **MASHINA** under user templates. Check the image tag, host port and **Garage data** path against the XML. In **Advanced View → Extra Parameters**, check for `--user=99:100`. Leave privileged mode off. For direct LAN testing, set **Secure cookies** and **Machine API** to `0`.
3. Generate a random code with a password manager, for example 32 letters and digits. Enter it in **One-time setup code** (`MASHINA_BOOTSTRAP_TOKEN`) and click **Apply**. Use 16–256 printable characters without leading or trailing spaces. The field masks the code on screen. Anyone with access to local templates or container settings may still read it. Keep those files private.
4. Open **WebUI** over HTTPS or on a trusted private network. Enter the code, a username (3–64 characters) and a unique password (12–256 characters) different from the code. Create your garage. Once the owner exists, MASHINA refuses further setup requests.
5. In **Docker → MASHINA → Edit**, clear **One-time setup code** and apply the change with the same data path. Check version `1.23.0` and schema `007` at `/api/v1/health`. Sign in, add a test vehicle and verify that it survives a restart.

[DockerMan](https://github.com/unraid/webgui/blob/ab7da55df462f34e94c4a7f1f0e347fe1894bf3b/emhttp/plugins/dynamix.docker.manager/include/Helpers.php#L534-L548) assigns `99:100` to a new directory and leaves an existing directory alone. [MASHINA](https://github.com/kosavan/mashina/blob/v1.23.0/backend/storage.py#L79-L103) sets the data directory and its `uploads` subdirectory to `0700` and the database file to `0600`. These permissions cannot isolate processes sharing the same UID. If startup fails, check the mount and owner before retrying. Do not widen permissions or change ownership recursively.

If the code is missing or invalid on a **new** installation, correct it in the container settings, apply the change and retry in WebUI. If an **existing** garage asks for setup, stop the container and verify the data mount before doing anything else.

The host port may be reachable on every interface. Restrict it to a trusted network. For remote access and PWA installation configure an [HTTPS reverse proxy](https://github.com/kosavan/mashina/blob/v1.23.0/docs/self-hosting.md), set **Browser origin** to the exact HTTPS origin, set **Secure cookies** to `1` and use the HTTPS address. The optional [machine API](https://github.com/kosavan/mashina/blob/v1.23.0/docs/machine-access.md) is off by default.

## Update and rollback

The image is pinned. Synchronize every device, keep browser storage intact and stop new writes. Make a full verified backup with attachments and save the current XML, image and settings privately.

**Existing garages on 1.22.0, 1.22.1 or 1.23.0 owned by `10001:10001`** should keep their saved template. Stop the container and change only **Repository** to `ghcr.io/kosavan/mashina:1.23.0` if needed. If you already run 1.23.0, no template change is required. Keep the same mount, ownership, permissions, port and browser origin. Leave the setup code blank. Older templates need no extra field for an existing account.

If you manually transfer a garage owned by `10001:10001` to the new template, **before starting it** open **Advanced View → Extra Parameters**. Remove only `--user=99:100` to use the image default, or replace it with `--user=10001:10001`. Never recursively change owners or permissions to match a new template. After updating, check health, sign in, open a receipt and verify queued edits.

For rollback, stop the new container, preserve newer records separately and restore the previous image with its matching archive and settings. See [the full recovery guide](https://github.com/kosavan/mashina/blob/v1.23.0/docs/updating.md). Never run two instances against one data directory.

## Checks and limitations

Run `python3 tests/check.py --online` for XML and image links. The [Linux CI workflow](.github/workflows/check.yml) covers new installs as `99:100` and existing mounts as `10001:10001`. It checks setup codes, rejection of a second owner, login after clearing the code, operation replay, upgrades from 1.22.1 and 1.22.0, and backup and restore. CI uses isolated directories and an ephemeral loopback port. The template editor and storage driver have not been verified on physical Unraid hardware. Community Apps review is separate.

For application bugs use [MASHINA issues](https://github.com/kosavan/mashina/issues). Redact personal data, keys and credentials before reporting a problem.
