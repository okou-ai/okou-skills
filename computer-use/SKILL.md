---
name: computer-use
description: Operate macOS desktop apps on a connected Okou Desktop host by running bundled agent-desktop over Desktop Shell (`okou computer-use shell`), with screenshot transfer via `okou pipe` + `rsync`. Not for remote cloud browsers (`okou browser use`).
---

# Computer Use (`agent-desktop` over Okou Desktop Shell)

Operate apps on a user's connected Mac by running `agent-desktop` (v1.4.0, bundled inside `Okou.app/Contents/Helpers/` and automatically on `PATH` in Desktop Shell) through `okou computer-use shell`. Treat it as an accessibility-first GUI control surface: read the native accessibility tree, act through qualified `@snapshot:eN` refs, and pull screenshots only when visual inspection is actually required.

## Connecting to the Mac

1. Find the Desktop connection with `okou remote list --json` and confirm `accessAllowed` is `true` (if not, request access with `okou remote request-access <device-id> --reason "<purpose>"`).
2. Pass `--connection-id <connectionId>` to all `okou computer-use shell` and `okou pipe` commands.
3. Run `agent-desktop status` in Desktop Shell to verify Accessibility and Screen Recording permissions (`Okou.app` grants are inherited by Shell child processes).
4. Start an isolated `agent-desktop` session per task with the cursor overlay enabled by default (so the user can follow Okou's clicks, element highlights, and typing caret on visible windows without stealing focus), and clean up when done:

```bash
# Start a Shell session, isolate agent-desktop state, and enable the cursor overlay by default
okou computer-use shell cmd '
  SID=$(agent-desktop session start --name okou-run --no-trace | python3 -c "import sys,json; print(json.load(sys.stdin)[\"data\"][\"session_id\"])")
  export AGENT_DESKTOP_SESSION="$SID"
  agent-desktop cursor-overlay enable --label "Okou" || true
  agent-desktop status
' --connection-id "$CONN_ID" --wait 15
```

`cursor-overlay` is presentation-only and never changes action behavior or steals focus. If `cursor-overlay enable` fails or returns `rendered: false`, continue without blocking the task. Disable it (`agent-desktop cursor-overlay disable`) only if the user explicitly asks to hide the overlay.

Reuse the returned Desktop Shell `--session <shellSessionId>` for subsequent commands in the same task so `AGENT_DESKTOP_SESSION` stays exported, and close both when finished (`session end` also tears down the session's cursor overlay):

```bash
okou computer-use shell cmd 'agent-desktop session end "$AGENT_DESKTOP_SESSION" && agent-desktop session gc --ended' \
  --connection-id "$CONN_ID" --session "$SHELL_SID"
okou computer-use shell close "$SHELL_SID" --connection-id "$CONN_ID"
```

## Headless Default vs `--headed`

Every `agent-desktop` command runs **headless by default** — it uses the macOS Accessibility API without moving the user's cursor or stealing focus.

- **`--headed` interrupts the user** (stealing focus and moving the physical pointer), so avoid adding `--headed` whenever headless commands can finish the step.
- **Stopping to ask the user is also an interruption.** Weigh the tradeoff carefully: if a required step cannot complete headless (for example opening a native menu/dialog, `POLICY_DENIED`, or `process_focus` on a shortcut) and completing the task outweighs a brief focus interruption, pass `--headed` on that specific command only, then return to headless for subsequent steps.
- `close-app --force` discards unsaved work, and `--force` on blocked shortcuts (`cmd+q`, `cmd+shift+q`, `cmd+alt+esc`, `ctrl+cmd+q`, `cmd+shift+delete`) is destructive. Use `--force` only when the user explicitly authorized that effect.

## Keeping Outputs Compact Over Desktop Shell

Desktop Shell reads up to 32 KB per chunk over an interactive PTY. Keep `agent-desktop` responses small and clean:

1. **Known target:** use `agent-desktop find --app "<app>" --role button --name "<label>" --first` (~300 B, no tree dump).
2. **Dense apps (Chrome, Safari, Electron, IDEs):** start with `snapshot --skeleton -i --compact` (depth 3, typically 4–10 KB), then drill into one container with `snapshot --root '@<sid>:eN' -i --compact`.
3. **Small apps:** `snapshot -i --compact`. Omit `-i` only when static labels are needed to distinguish rows.
4. **Large trees or dense drills (>30 KB):** redirect to `/tmp` on the Mac and filter locally with `jq` or `rg` instead of dumping huge JSON over the PTY:

```bash
agent-desktop snapshot --window-id w-123 -i --compact > /tmp/okou-snap.json
python3 -c 'import json; d=json.load(open("/tmp/okou-snap.json"))["data"]; print(d["snapshot_id"], d["ref_count"], d["complete"])'
rg -o '"name":"[^"]*Approve[^"]*","ref_id":"[^"]+"' /tmp/okou-snap.json
```

## Pulling Screenshots to the Sandbox (`okou pipe` + `rsync`)

Inspect screenshots only when visual appearance matters or the accessibility tree is insufficient. Capture on the Mac (optionally downscale Retina 2x with `sips -Z 1600` to keep transfers fast), serve `/tmp/okou-shots` read-only with macOS built-in `/usr/bin/rsync --daemon`, and pull into the sandbox over `okou pipe`:

```bash
# 1. On the Mac (via Desktop Shell): capture, downscale, and start a temporary loopback rsync daemon
okou computer-use shell cmd '
  mkdir -p /tmp/okou-shots
  agent-desktop screenshot --app "Google Chrome" /tmp/okou-shots/shot.png
  sips -Z 1600 /tmp/okou-shots/shot.png >/dev/null
  cat <<EOF > /tmp/okou-shots/rsyncd.conf
use chroot = no
pid file = /tmp/okou-shots/rsyncd.pid
[shots]
path = /tmp/okou-shots
read only = yes
EOF
  /usr/bin/rsync --daemon --address=127.0.0.1 --port=18730 --config=/tmp/okou-shots/rsyncd.conf
' --connection-id "$CONN_ID" --session "$SHELL_SID" --wait 15

# 2. In the sandbox: forward port 18730 and pull the PNG
okou pipe forward 18730 --connection-id "$CONN_ID" &
PIPE_PID=$!
# Wait until 127.0.0.1:18730 accepts connections, then pull
rsync -a rsync://127.0.0.1:18730/shots/shot.png /tmp/mac-shot.png
kill "$PIPE_PID" 2>/dev/null || true

# 3. Clean up on the Mac when finished
okou computer-use shell cmd 'kill $(cat /tmp/okou-shots/rsyncd.pid 2>/dev/null) 2>/dev/null || true; rm -rf /tmp/okou-shots' \
  --connection-id "$CONN_ID" --session "$SHELL_SID"
```

## Observe, Act, Verify Loop

1. **Observe** with `agent-desktop snapshot -i --compact --app "<app>"` (or `--skeleton` + `--root` for large windows, or `find` for a known control).
2. **Act** on a qualified ref (`@<snapshot_id>:e<N>`) from that observation. Prefer semantic ref actions over coordinates, and `check` / `uncheck` over `toggle` or `click` because they verify state.
3. **Verify** with an independent read: a fresh snapshot, `snapshot --root`, or condition-based `wait` (never a blind sleep). A field value alone does not prove an app committed or saved a change.
4. **Handle errors** by branching on `error.code` and `error.disposition`, never on message text. Retry only when `disposition.retry` is `safe`, following `recovery.strategy`.

Fast path commands:

```bash
agent-desktop list-apps
agent-desktop list-windows --app "<app>"
agent-desktop launch "<app>"                                      # data.window confirms a window is ready
agent-desktop snapshot -i --compact --app "<app>"                 # small app interactive tree
agent-desktop snapshot --skeleton -i --compact --app "<app>"      # dense app skeleton (depth 3)
agent-desktop snapshot --root '@s8f3k2p9:e3' -i --compact         # drill into one container
agent-desktop find --app "<app>" --role button --name "<label>" --first
agent-desktop click '@s8f3k2p9:e12' --wait-for "<role>:<text>"    # act + wait + return snapshot
agent-desktop set-value '@s8f3k2p9:e4' "<text>"                   # replace whole value headless
agent-desktop type '@s8f3k2p9:e4' "<text>"                        # insert text at caret
agent-desktop get '@s8f3k2p9:e4' --property value
agent-desktop press cmd+l --app "<app>"
agent-desktop close-app "<app>"
```

Use `agent-desktop <command> --help` for full flags. Use `--stdin` (`printf '%s' "$SECRET" | agent-desktop type '@ref' --stdin`) for sensitive text so secrets stay out of process arguments and observed result fields.

### Batching and Waiting

- Combine known sequential steps in one `batch` to reduce round trips:
  `agent-desktop batch --stop-on-error '[{"command":"click","args":{"ref_id":"@s8f3k2p9:e5"}},{"command":"wait","args":{"text":"Saved","app":"<app>","timeout":3000}}]'`
- Read each entry's `ok` field — outer `ok: true` and exit 0 can still contain failed entries. `batch` is not transactional.
- For lifecycle events (`wait --event window-opened --app "<app>"`), place the action immediately before the event `wait` in the same `batch` so the baseline is captured before the transition.
- When multiple windows match an app, pass `--window-id <id>` from `list-windows` to avoid `AMBIGUOUS_TARGET`.

## Refs and Incomplete Observations

- Pass refs verbatim as `@<snapshot_id>:e<N>`. Bare `@eN` returns `INVALID_ARGS`.
- Refs belong to their snapshot and session (`AGENT_DESKTOP_SESSION` / `--session`).
- A `--root` drill keeps the same `snapshot_id` and preserves refs outside its subtree, replacing only descendant refs.
- Check `data.complete` even when `ok: true`: `complete: false` or `truncated: true` means budget ran out (raise `--timeout-ms` or drill a narrower `--root`).
- `STALE_REF`: live element changed or exited — re-observe.
- `AMBIGUOUS_TARGET`: multiple windows/elements matched — narrow with `--window-id`, `find`, or `--root`.
- `TREE_TOO_LARGE`: refmap exceeded 1 MB — retry with `--skeleton` then `--root`.

## Delivery and Damage Prevention

- Every action returns `data.disposition` (or `error.disposition`) with `delivery` (`not_delivered`, `delivered_verified`, `delivered_unverified`, `delivery_uncertain`, `unknown`) and `retry` (`safe`, `unsafe`, `unknown`).
- **Retry or substitute only when `disposition.retry` is `safe`.** When `unsafe` or `unknown`, inspect live state first — an action can land even when `ok` is `false`.
- Clicks/selects also report `data.effect` (`observed`, `indeterminate`, `not_observed`).
- `key-down`, `key-up`, `mouse-down`, `mouse-up` are unsupported across stateless CLI calls; use atomic `press`, `click`, `double-click`, `right-click`, `hover`, `drag`, `scroll`, `scroll-to`.
- Never read a value via an app's Copy shortcut (it overwrites the user's clipboard).

## macOS Specifics

- **App naming:** `--app` accepts display name (`"Google Chrome"`), localized name, or bundle ID (`com.google.Chrome`). When two instances conflict (`AMBIGUOUS_TARGET`), target by bundle ID or `--window-id`.
- **Native AX element tokens:** macOS refs carry native element tokens, so duplicate controls (twins) stay individually addressable and removed rows fail cleanly with `STALE_REF` instead of clicking a neighbor.
- **10 supported surfaces:** `window`, `focused`, `menu`, `menubar`, `sheet`, `popover`, `alert`, `dock`, `menu-bar-extras`, `notification-center`.
  - If an action reports `data.surfaces`, inspect that overlay with `snapshot --surface <kind> --app "<app>"` before acting on the window behind it.
  - `list-surfaces --app "<app>"` lists open menus, sheets, alerts, popovers, status-bar menus, and system panels; `list-windows` lists ordinary windows.
  - `press escape --app "<app>"` cancels an open menu or popover in the background.
- **Off-Space and full-screen windows:** `list-windows`, `snapshot`, and ref actions reach windows on other macOS Spaces without switching Spaces; `screenshot` fails with `ACTION_FAILED` until that window's Space is active.
- **Headless boundaries on macOS:**
  - Headless `click`, `type`, `set-value`, `clear`, `scroll`, `expand`, `collapse`, `select` (on lists/tables/outlines), `toggle`, `check`, `uncheck`, `focus`, `scroll-to`, and `mouse-click --window-id <id> --window-xy X,Y` work without taking focus.
  - Actions that open menus/dialogs (right-click, pop-up/menu buttons, combo boxes, labels ending in `…`/`...`, popover commands, `focus-window`, `minimize` of focused window, `restore` of minimized window, `clipboard-set`/`clipboard-clear`, notification mutations, `hover`, `drag`, `triple-click`, `mouse-click --xy`) return `POLICY_DENIED` headless and require `--headed`.
  - Headless `press --app` sends `return`/`escape` via accessibility and other keys only when the app has a focused element; modifier shortcuts (`cmd+...`) only reach a frontmost app (`ACTION_FAILED`, `check: process_focus` in background — click the menu item via `--surface menubar` instead, or use `--headed`).
  - AppKit disables commands such as Save while an app is inactive (`details.kind: target_disabled_app_inactive`).
- **Chromium and Electron:** `agent-desktop` activates renderer accessibility automatically; a cold renderer can take a few seconds, so re-snapshot with a larger `--timeout-ms` if the first read is thin. For a fresh Chromium/Electron app you can launch yourself, `launch "<app>" --cdp` opens a loopback DevTools port for `agent-browser` (refused if the app is already running; close it when done since local CDP has no auth).
- **Tables and cells:** Sized tables collapse to one node with `row_count`/`column_count` under `--skeleton`; drill with `--root`. Cells expose `grid_cell` `native_id` (e.g. `B7`) for `find --role cell --native-id B7 --root '<table ref>'`.
- **File dialogs & file names:** A Save panel's name field takes a file name only (not a path; `/` renders as `:`). Finder file-name text fields refuse `set-value`/`type` (`ACTION_NOT_SUPPORTED`) — rename via the file system or the app's rename command.
- **Locked screen:** If `status` reports `session.state` as `screen_locked` or `no_console_session` (or actions return `ACTION_FAILED` with those `details.kind`), ask the user to unlock the Mac.

## Troubleshooting

| Error code / symptom | Cause & fix |
| --- | --- |
| `PERM_DENIED` | `Okou.app` lacks Accessibility (or Screen Recording for `screenshot`). Ask the user to grant it in Okou Desktop / System Settings, then re-check `agent-desktop permissions`. |
| `POLICY_DENIED` | Operation cannot run headless (menu/dialog/physical input). Prefer a semantic alternative (`click` on `--surface menubar`, `select`, `set-value`); if none exists and the tradeoff is worth a brief interruption, re-run that single command with `--headed`. |
| `STALE_REF` / `SNAPSHOT_NOT_FOUND` | Element moved or snapshot is outside current `--session`. Re-snapshot in the same session and retry with the new ref. |
| `WINDOW_NOT_FOUND` | App has no open window or surface is closed. Run `list-windows` / `list-surfaces` or `launch "<app>"`. |
| `APP_UNRESPONSIVE` / `TIMEOUT` | Check `disposition.retry` first. If `unsafe`, re-observe before acting. For slow trees, raise `--timeout-ms` or use `--skeleton` + `--root`. |
| `TREE_TOO_LARGE` | Refmap exceeded 1 MB. Use `snapshot --skeleton -i --compact`, then `snapshot --root <ref>`. |

## Reporting Back

Focus on the task outcome and verified results in plain language rather than execution mechanics.

- **Omit internal details by default:** do not mention `agent-desktop`, Desktop Shell, headless mode, `okou pipe` / `rsync` transfers, snapshot refs, or routine cleanup of temporary sessions, daemons, and `/tmp` files unless the user explicitly asks for technical or debugging details.
- **Clean up silently:** still end temporary sessions, stop any temporary `rsync` daemon, and remove `/tmp` artifacts when finished; only mention cleanup if something could not be cleaned up.
- **Report technical details only when they impact the user:** note if `--headed` had to steal foreground focus or if a blocker (missing permissions, locked screen, or failed action/cleanup) requires user action.
