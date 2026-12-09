# Runbook

## Release a new version
```bash
git switch -c release/vX.Y.Z
# bump __version__ in src/aevora_chat/__init__.py, add a CHANGELOG entry
make check
git commit -am "chore(release): vX.Y.Z"
git push -u origin release/vX.Y.Z
gh pr create --fill && gh pr merge --squash --delete-branch   # after CI is green
git switch main && git pull
git tag vX.Y.Z && git push origin vX.Y.Z    # Release workflow builds + publishes
```
Or on github.com: **Releases → Draft a new release**, new tag `vX.Y.Z` on `main`, **Publish**.
The Release workflow then builds the AppImage and attaches it (a few minutes).
Installed copies update themselves within a day (or at next start).

## Roll back a bad release
`gh release delete vX.Y.Z --yes && git push --delete origin vX.Y.Z`, then release the previous
code as a higher version (vX.Y.Z+1). Apps only move to a *newer* version, so deleting the release
stops the spread; users already on it get the fix with the next one.

## Troubleshooting on a user's laptop
| Symptom | Fix |
|---|---|
| Blank window, "sandbox" message in the terminal | Accept "Run without sandbox", or `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` |
| "WhatsApp works with Google Chrome 60+" page | User agent out of date: update Aevora Chat |
| No dock badge | The dock must support Unity LauncherEntry (Ubuntu Dock / Dash to Dock / KDE do) |
| Forgot the PIN | Close the app, set `enabled = false` under `[lock]` in `~/.config/aevora-chat/config.toml` |
| Account stuck on a QR loop | Remove the account in the app and add it again |
| Run with logs | `~/Applications/AevoraChat.AppImage` from a terminal |
