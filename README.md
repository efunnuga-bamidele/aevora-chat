# Aevora Chat

A clean Linux desktop app for **WhatsApp Web**, with several accounts side by side, a tray
icon, unread badges, and an optional app lock.

> **Unofficial.** Aevora Chat is an independent project. It is not made, endorsed or supported
> by WhatsApp or Meta. It simply opens the official web.whatsapp.com page in its own window;
> your messages stay end-to-end encrypted between WhatsApp and your phone.

## What it does

- **Several WhatsApp accounts** (up to 9), each fully separate — its own sign-in, cookies and
  storage. Switch with the sidebar or **Ctrl+1 … Ctrl+9**.
- **Unread counts** on each account, the tray icon and the dock icon.
- **Desktop notifications**, with an option to **hide message previews**.
- **App lock** — PIN or password, locks after a quiet period you choose and on start-up.
  Optional **blur until hover** for the chat list and open chat.
- **Spellcheck** in English (UK), English (US) and Portuguese (Portugal).
- Light / dark / system theme, zoom per account (**Ctrl + / Ctrl − / Ctrl 0**).
- Downloads go to the folder you choose; **videos open in your own video player**
  (the built-in engine cannot play every video format).
- **Starts on login** (in the tray) and **updates itself** from GitHub Releases, SHA-256 verified.
- Links in chats open in your normal browser. Only WhatsApp Web is ever loaded inside the app.

## Install

1. Download `AevoraChat-<version>-x86_64.AppImage` and `SHA256SUMS` from
   [Releases](https://github.com/efunnuga-bamidele/aevora-chat/releases).
2. Check it (optional): `sha256sum -c SHA256SUMS`
3. Make it executable and run it:
   ```bash
   mkdir -p ~/Applications
   mv AevoraChat-*-x86_64.AppImage ~/Applications/AevoraChat.AppImage
   chmod +x ~/Applications/AevoraChat.AppImage
   ~/Applications/AevoraChat.AppImage
   ```
4. Click **Add your first WhatsApp account**, then on your phone open WhatsApp →
   **Settings → Linked devices → Link a device** and scan the QR code.

The first start adds Aevora Chat to your app menu. Keep the AppImage where you put it: the menu
entry, start-on-login and updates all point to that file.

### "Your system blocks the security sandbox"

Ubuntu 24.04 and some other distributions restrict the kernel feature that the web engine's
sandbox uses. Aevora Chat then asks whether to run without it (only WhatsApp Web is ever loaded).
To keep the sandbox instead: `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`
(add it to `/etc/sysctl.d/` to keep it after a restart).

## Where things are kept

| What | Where |
|---|---|
| Settings (PIN is stored only as a salted scrypt hash) | `~/.config/aevora-chat/config.toml` (mode 600) |
| Each account's WhatsApp Web data | `~/.local/share/aevora-chat/profiles/<id>/` |
| App menu entry / start on login | `~/.local/share/applications/`, `~/.config/autostart/` |

Removing an account in the app signs this computer out of it and deletes its folder.

## Development

```bash
cp .env.example .env    # optional, see the comments inside
make install            # editable install + dev tools
make check              # ruff + mypy (strict) + pytest (offscreen, never contacts WhatsApp)
make run                # open the app
make appimage           # build dist/AevoraChat-<version>-x86_64.AppImage
```

Releases: bump `__version__` in `src/aevora_chat/__init__.py`, update `CHANGELOG.md`, merge to
`main`, then tag `vX.Y.Z` — the Release workflow tests, builds and publishes the AppImage. See
[docs/RUNBOOK.md](docs/RUNBOOK.md).

## Licence

MIT. "WhatsApp" is a trademark of WhatsApp LLC, used here only to describe compatibility.
