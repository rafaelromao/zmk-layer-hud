# Development

## From a clone

```bash
git clone https://github.com/rafaelromao/zmk-layer-hud
cd zmk-layer-hud
make install
```

`make install` is `bin/zmk-layer-hud setup --link`: it puts `zmk-layer-hud` on your PATH pointing
at the clone, so you run exactly what everyone else runs. Everything else — the virtualenv, the
system packages, the config, the udev rule — is what `setup` does for any machine. `make venv`
builds just the virtualenv, which is what the error messages that mention it mean. What goes in
it is pinned in `host/requirements.txt`, which `update` installs from as well; to bump one,
`.venv/bin/pip install --upgrade <package>`, copy the version `.venv/bin/pip freeze` prints into
the file, and `make venv && make test`.

`$ZMKHUD_BIN_DIR` puts the command somewhere other than `~/.local/bin`.

`zmk-layer-hud update` refuses to touch a clone; `git pull` is its update path.

## The suites

```bash
make test        # firmware wire policy (C) + host decoder and keymap conversion (Python) + the page (node) + the landing page
make test-hud    # just the page; KEYMAP=hud/keymap.json runs it against your own board
make test-site   # just the landing page: what it is built from, and its demo on the HUD page
make audit       # the drawing against the keyboard's own keymap; SOURCE=path/to/zmk-config for a working copy
make fixture     # rebuild the committed test keymap from the configured one
make samples     # write the sample boards' definitions again, as import does (the Diamond's needs ~/projects/keyboards)
```

A keymap message is made one way: `keymap.build_message(cfg, definitions)`, from the config and
the definitions beside it (`KeymapSource` reads both and nothing else). A path the config or a
keymap-drawer YAML names is found by `keymap.resolve`, from the file that names it (a layout file
walking up from there), and `sync.inputs` lists every file the definitions are made from, which
`sync --watch` watches and `doctor` compares with the definitions' time.

`zmk-layer-hud keymap` checks that the HUD's own files load: the config and the definitions
`import` wrote. The samples in `config/` carry theirs (`*.definitions.json`), so the demo, the
fixtures and the landing page draw them with no keymap-drawer and no network.

The feed reads each wired keyboard connection through one loop, `hudfeed.Reader`: a scan every
rescan, each device opened and read on a thread of its own through a `Stream` that releases what
it held when it goes. Serial, hidraw and HID keys are its hooks (find, open, read, close), so
`hudfeed_test` drives the loop with a fake transport, a pipe for a hidraw node and a fake hidapi,
and BLE's session with a fake bleak client; only a real keyboard checks the drivers themselves.

`firmware/src/signal_frame.h` is the single definition of the wire format; the C and Python tests
share its vectors, so a change on one side that is not mirrored on the other fails both.

`host/keynames.py` is the single statement of the key vocabulary: every named key (its key name,
usages, glyph, control character and the spellings drawings use for it), the modifiers, and the
characters each key of a US layout types. `host/hiddecode.py` decodes the keyboard's reports with it,
`host/uskeys.py` inverts it, the tools read a legend's named key from it (`name_of`), and the pages
get it as `hud/keynames.js`, which `make keynames` writes and the host tests fail on when it is
behind. Naming another key is one record there, then `make keynames` and `make site`.

`make test-hud` sweeps the page: every key on every layer it can be shown on, every combo on every
layer it is declared on and in four press orders, every press that must draw no combo, and the
typed-keys strip against what a keyboard would have sent to type each legend. Over 5000 checks in
about a third of a second. The cases are generated from the keymap message, so pointing it at
another board sweeps that board.

What the page draws is read by `hud/keystrokes.js`: the feed's messages go in, each with the time it
came, and the board comes out -- the layers up, the keys down and lit, the combo pills, the keys that
brought a layer up -- with what was struck, said once nothing can take it back, for the page to
count. It keeps no time of its own (what is due next is an answer, not a timer), so
`hud/tests/keystrokes_test.js` drives it with plain numbers and no DOM: a chord a bigger one
supersedes inside its term, a guess its position takes back, a layer drop held back for a key's
flash. The other suites go through the page, the DOM included.

Those two drive one channel each, with the page's own rules for what a keymap means, and that is
how a letter typed by a combo lit nothing once the board had to work from the character: both
stayed green. `hud/tests/words_test.js` works from the keyboard's side instead. `host/ways.py`
lists every way the keymap has of typing each legend — its key, a combo, another layer, a held
Shift — under ZMK's own rules (a combo fires on the highest active layer only; a hold-tap's report
comes when the key comes up), stated there rather than borrowed from `hud.js`. Each way is replayed
down every channel it can arrive by: positions and reports in either order, reports alone with and
without layers, positions alone, and typing sent in with combos on and off. Words go key after key
on one page at a typist's pace, so a way is also tested next to its neighbours: a one-shot layer
that outlives its key, a chord inside a combo term, a macro across two layers. It also lists the
chords a layer rules out -- a base combo's keys struck with a layer up that declares none on them --
and each is struck as ZMK types it: its keys one by one, and no pill.

The Python tools read a keymap message one way, `host/keymap_message.py`, the page's `view.js` in
Python: which drawer layer a ZMK layer is, where a ZMK position is on the board, the stack live
layers draw, a key through transparent ones. `ways.py`, `play.py`, `export.py` and `session.py`
all read that. What stays the oracle's own is how a legend is typed: `ways.typed`.

`make audit` checks what those cases cannot: the drawing itself. One drawer layer stands for every
ZMK layer drawn as it, so where two of them fire different things on the same keys, the HUD can be
right for only one. It reads the keyboard's keymap with keymap-drawer's own parser (what `import`
reads) and lists every such chord.

`hud/tests/dom.js` is a browser small enough to read — the DOM the page touches and a clock the
test drives by hand — so `hud/hud.js` and `hud/keys.js` run under node exactly as they ship, with
no npm and nothing to build. A DOM that small can also be wrong, so the same cases run in the real
page: serve `hud/` on localhost (the page honours `?keymap=` and `?ws=` only from `file:` or a
local server, so a link cannot point a published copy at another server), open
`index.html?keymap=tests/fixtures/diamond.json`, and

```js
await import("./tests/browser.js"); await hudBrowserSweep("tests/fixtures/diamond.json")
```

prints the same count and the same failure digest that `node hud/tests/hud_test.js --signature`
does. A case the two disagree about is a hole in the shim.

## Driving the HUD without a keyboard

`zmk-layer-hud poke` sends the feed the messages a keyboard would have produced, and
`zmk-layer-hud demo` serves the pages against a sample keymap, on a socket of its own that `poke
--url` reaches. The WebSocket both speak is documented in [protocol.md](protocol.md). Its URL
carries a token for the run: `poke` reads a running HUD's from `$ZMKHUD_STATE/token`, and the
demo prints its own with its URLs.

A demo script ([demo-scripts.md](demo-scripts.md)) is compiled by `host/play.py` into the
positions, layers and reports a keyboard would send, and when. `host/play_test.py` holds it to the
keymap's own ways of typing each character (`host/ways.py`) and to what the page needs of the
timing, and `hud/tests/play_test.js` plays the committed scripts on the page, keystroke by
keystroke. `make fixture` also rebuilds `hud/tests/fixtures/example-3x5.json`, the 3x5 sample's
keymap those scripts are typed on.

## The landing page

`site/` is the page at <https://rafaelromao.github.io/zmk-layer-hud/>. GitHub Pages serves `docs/`
from `main`, so `make site` builds the page into `docs/`, and it is published by committing what
that writes. `STRICT=1` fails, rather than skips, on anything that would not be drawn as it is at
home.

`site/build.py` puts together the page's own files, the HUD page as it ships (the files
`hud/index.html` names, nothing else), and for each board in `site/boards.json` its keymap message
and its demo. A board's message is built the way the panel builds it, from its config and the
definitions committed beside it (`make samples` writes them again), so the build needs neither
keymap-drawer nor the network. Its `source` is replaced with a public one, since a dump names the
keymap by a path under the home folder of whoever built it, and its keys are dark, like the page
(`hud.dark: 1`). A demo is compiled ahead of time by `host/play.py`, in the shape `--capture`
prints. A board whose definitions are missing is skipped with a line saying so.

In `docs/` the page is `index.html` and its files beside it, `hud/` and `boards/`; `hud.gif` is
used where it is. A build removes and rewrites exactly those names and leaves the docs, the demo
scripts and everything else in `docs/` alone, and a build of unchanged sources writes the same
bytes, so `git status` after `make site` shows only what really changed. Jekyll renders the
Markdown in `docs/` beside the page, as before; the page's own files have no front matter and are
served as they are. `make test-site` ends with `site/build.py --check`, which says which published
files are behind `hud/` or `site/`: a change to the HUD reaches the page only once `make site` has
been run and its output committed.

The page runs the HUD in a frame, `hud/index.html?embed`. With `?embed` the HUD installs no keydown
listener of its own and hides the ✕, because the page around it owns the keyboard. Its stats
column's heading is no link there either, because the page around it is the page it links to. `site/demo.js`
turns the browser's key and input events into the feed's own key messages (typing sent in: `sent`,
and `synthetic`, since no firmware position stands behind them) and plays a compiled demo on a
clock of its own; `site/site.js` hands both to the frame through `hud.receive`. The frame never gets
`?ws=`: there is no feed behind a public page. To look at it, serve `docs`
(`python3 -m http.server -d docs 8790`) and open <http://localhost:8790>.

`site/og.png`, the card that link previews show, is rendered by hand from `site/og.html` and
committed; `make site` then copies it into `docs/`. `og.html` draws the real HUD as the 3x5 demo
leaves it 1450 ms in:

```bash
make site
python3 -m http.server -d docs 8791 --bind 127.0.0.1 &
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu \
  --no-first-run --user-data-dir="$(mktemp -d)" --hide-scrollbars --window-size=1200,630 \
  --virtual-time-budget=3000 --screenshot="$PWD/site/og.png" http://127.0.0.1:8791/og.html
kill %1
make site
```

On Linux, `google-chrome` or `chromium` in place of the macOS path.

## The command line

`bin/zmk-layer-hud` finds an interpreter and hands off to `host/cli.py`, which is where every verb
lives. Two rules it keeps, and both matter:

- **Nothing above the stdlib is imported at module level.** `doctor` and `setup` have to run on a
  machine where the virtualenv does not exist yet — that is when they are most needed — and
  Apple's `/usr/bin/python3` is 3.9, where keymap-drawer will not even install.
- **The verbs that need the venv re-exec into it first** (`NEEDS_VENV`, and `needs_venv` for
  `session export`, the one part of `session` that draws with keymap-drawer, in
  `host/export.py`). The rest must keep working on a half-installed machine.

The panel is one module, `host/panelcore.py`, with two windows: `host/macos/panel.py` (AppKit) and
`host/linux/panel.py` (GTK, layer-shell). What the page tells its panel (hide, size, site, wpm,
stats, nodrag), what the command line asks of it, and what `panel.json` says are
`panelcore.Panel`'s; each platform's panel is a `panelcore.Window` to it, and owns only how the HUD
is drawn, placed, moved and hidden there. Neither platform's panel imports without AppKit or GTK,
so `host/panelcore_test.py` drives the panel with a window that records what it is asked, and
`cli_test` signals the real panel with a window that does nothing.

Showing and hiding goes to the running panel directly: `show` and `hide` write what they want to
`$STATE/panel.want` and send the panel SIGUSR2, and the panel does it and says so in
`$STATE/panel.json` (`{"pid", "shown", "wpm"}`), which `status` and the menubar icons read too
(`host/panelstate.py`). The live WPM gets there from the page, which posts `{"kind":"wpm"}` to its
panel whenever the number changes. One signal and a file rather than one signal each, because on Linux WebKit
suspends its own threads with SIGUSR1, and the GTK panel is a WebKit process. Hidden is drawn as
nothing rather than closed: the window stays, transparent and taking no clicks, so WebKit never
takes the page for a hidden one and slows the timers it counts with.

Whether the HUD runs, and what it shows, is read one way: `panelstate.hud`. It takes `panel.json`
only when a HUD panel stands behind it (a pid alive and a panel's, never one handed out again), says
which copy of zmk-layer-hud that panel runs from, and adds the feed. Every verb reads it, the
macOS icon reads it, and the bars -- Omarchy's and Noctalia's, which cannot import Python -- read it
as `zmk-layer-hud status --json`, the same object for any other bar or script.

The icons read the HUD's state and run the command line, so they work the same whether the HUD
is running or not:
- **macOS:** `host/macos/menubar.py` is a process of its own, and stays when the HUD quits.
  `start.sh` starts it with the HUD. It holds a lock, so a second copy exits at once, because
  macOS's `pgrep` does not see its own ancestors.
- **Omarchy:** `host/linux/omarchy` is a bar-widget plugin for Omarchy 4's shell. `menubar enable`
  copies it into `~/.config/omarchy/plugins/rafaelromao.zmk-layer-hud`, with the paths written into
  its QML. Then it lists that id in `bar.layout.right` of `~/.config/omarchy/shell.json`, which is
  what enables a third-party widget. Its menu and its hover panel are the shell's own `PopupCard`
  (`qs.Ui`): the menu in click mode, drawn as the tray draws its menus, and the stats in hover mode,
  with an owner of their own, because the bar closes a popout through its owner's `close()` and
  PopupCard's own would undo the binding to `open`.
- **Noctalia:** `host/linux/noctalia` is a bar-widget plugin for Noctalia v5's bar, written in Luau
  (Noctalia's plugins are a `plugin.toml` plus Luau entries, not QML). `menubar enable` copies it
  into `~/.local/share/noctalia/plugins/layer-hud` (under `$NOCTALIA_DATA_HOME`, else
  `$XDG_DATA_HOME`, when one is set: the order the shell itself looks in, and the same goes for its
  `settings.toml` under `$NOCTALIA_STATE_HOME`, else `$XDG_STATE_HOME`; a `NOCTALIA_` variable set
  only for the shell is not one this command sees), with the paths written into the Luau, then asks
  the running shell to load it, to enable it (`noctalia msg plugins enable zmk/layer-hud`) and to
  name the widget in the config (`widget.zmk-hud.type`), and lists `zmk-hud` at the end of `end` of
  every enabled bar. The directory is named for the id's tail, `layer-hud`, not for the app:
  enabling a plugin from a path source makes Noctalia re-read `<source>/<id tail>/plugin.toml`, so
  any other directory name loads on a scan yet fails to enable ("parse error: File could not be
  opened for reading"). The bar's own tooltip shows the HUD's stats the way the Omarchy widget does
  with a hover popout, and a right-click walks the three WPMs through `zmk-layer-hud menubar wpm`,
  read back from `status --json`.

  The bar lists come back from `noctalia msg config-get`, whose output format Noctalia's docs do
  not give (they say a path's effective value is printed and an unknown path is an error; older
  shells answered an unknown or defaulted path with an empty reply and exit 0). So both quote
  styles are read, and a list that cannot be read as an array of strings -- an error, an empty
  reply, anything else -- is "cannot tell", never `[]`: `end` is reported and left alone, where the
  other sides (which this only ever sweeps for copies) are skipped. `enable` says per bar what it
  could not do, and exits 1 for it, rather than "already there". `disable` removes the plugin's
  folder only once the shell has taken the icon out of the bars (the folder is what lets a later
  `disable` try again); with no `noctalia` on the PATH there is no bar of its to clean and the
  folder goes alone. `menubar status` reads Noctalia's saved `settings.toml` with `tomllib` where
  there is one (Python 3.11) and says nothing about it where there is not. The bars are the ones
  `bar.order` names: Noctalia also runs a bar its config defines without naming it there (it puts
  those after the named ones), and such a bar is not one `enable`, `disable` or `status` sees.

  Because the directory's name is only the id's tail, another author's plugin can have it too
  (`someone/layer-hud`), so the name is never taken as proof. The directory is this plugin's when
  the `plugin.toml` in it opens with the id `zmk/layer-hud` (`noctalia_plugin_state`). Python 3.10
  has no `tomllib`, so the id is read by hand, and only where no TOML parser is needed to be sure
  of it: as the manifest's first statement, after nothing but blank lines and comments, as this
  plugin's own manifest has it. An `id = ...` further down could be a line inside a multi-line
  string or an entry's own id, and is not looked for; nor is a line with whitespace or a line
  ending TOML does not allow (a no-break space, a form feed, a carriage return alone). What it
  cannot be sure of is someone else's, never ours. Only then do `enable`, `disable`, `update` and
  `uninstall` write over it or remove it. Anything else in its place -- another plugin, a
  directory without a manifest, a file -- is left alone: `enable` says so and exits 1, since the
  directory stands where the plugin has to go; `disable` takes our icon out of the bars as ever,
  says on stderr what it left, and exits 0, for what it promises still holds and only moving
  someone else's plugin could clear a failure (it exits 1 only for what it could not do itself);
  `uninstall` says so, `update` does not run `menubar enable` for it, and `menubar status` calls
  the plugin not installed and says why. Whose the directory is, is asked again in the function
  that removes or moves it, right before it does, since `disable` first asks the shell several
  things (each up to 20 seconds) and `enable` first copies the new plugin. A link to a copy of the
  plugin is removed as a link. A copy is removed with its `plugin.toml` last, so one the disk
  stops part way still reads as ours and the next run tries again; an empty directory in its place
  (all that is left when only the directory itself cannot go) counts as nothing, not as someone
  else's. The new copy is made ready one level down in a directory of its
  own (`mkdtemp`, named `.zmk-layer-hud.*`), so the shell, which takes every directory of the
  plugins directory with a `plugin.toml` in it for a plugin, never sees a half-made copy. An older
  copy of ours is moved aside into that directory whole, the new one is moved into its place, and
  only then does the old one go: killed at any point, `enable` leaves a whole copy in place or
  none, never one that has lost its `plugin.toml` and so would read as someone else's. If the new
  copy cannot move in, the old one is moved back; if that fails too, the staging directory is kept
  with the old copy whole inside it, and both failures are said, with where the copy is. A link
  in the plugin's place is put back the same way, pointing where it pointed. The next
  `enable` or `disable` removes such a staging directory when all in it is copies of this plugin
  (or empty), and otherwise names it and leaves it, saying which it found: copies of ours the disk
  would not let go of, or something else -- and then whether it has a `plugin.toml` of its own,
  which makes Noctalia try to load it whatever its name. A staging directory, or a copy in it,
  changed in the last five minutes is neither touched nor named: it may belong to another run at
  work right now (two `enable`s, or an `enable` and a `disable`, at once), whose copies taken from
  under it would leave nothing installed when both are done. What the disk refuses (a plugins directory
  that cannot be written to, a move or a removal that fails) is said with the path and the reason,
  and the command exits 1, rather than ending in a traceback.

What the icons show comes from the page: `{"kind":"stats"}` (docs/protocol.md) carries the
session's average and top WPM and the rows of its stats column, at most once a second, and the
panel writes them into `panel.json`. Which WPM an icon shows, the live one or the session's
average or top, is `$STATE/menubar.json`, which the icons read and set through
`zmk-layer-hud menubar wpm`.

The global shortcuts (`host/shortcuts.py`, `shortcuts:` in the config) run the same verbs:
`toggle`, and `power`, which starts a HUD that is not running and stops one that is.
- **macOS:** the menubar process binds them as Carbon hotkeys (`RegisterEventHotKey` through
  ctypes, since PyObjC does not wrap it). They need no Accessibility or Input Monitoring grant, and
  they take the key from the app in front. The config's mtime is checked on the icon's 0.5 s timer,
  and the hotkeys are bound again when it changes.
- **Omarchy:** a Wayland client cannot take a key for itself, so `hud.sh` runs `shortcuts.py` on
  every start. A config in Lua (Omarchy 4's `hyprland.lua`) gets `~/.config/hypr/zmk-layer-hud.lua`:
  per key `hl.unbind` in a `pcall` (nothing may have it) and then `hl.bind`, the calls Omarchy's own
  `o.rebind` makes, read by a `pcall(dofile, ...)` line appended to `hyprland.lua`. A hyprlang
  config gets `zmk-layer-hud.conf`, an `unbind` and a `bindd` per key, sourced at the end of
  `hyprland.conf`. Either line goes last, so its unbinds come after Omarchy's own bindings:
  Hyprland fires every bind on a key. When either file changed, `hyprctl reload`, as Omarchy's own
  scripts do after an edit; the first edit of a file keeps a copy as `<file>.bak-zmk-layer-hud`. The
  labels go to `$STATE/shortcuts.json` for the bar's menu.
- **niri:** the same `shortcuts.py`, writing its config's KDL instead: `~/.config/niri/zmk-layer-hud.kdl`
  holds one `binds` block (each key a `spawn` of the verb, niri running spawn's arguments with no
  shell, so the environment rides along as `env`'s own), read by an `include optional=true` line
  once appended to the end of `config.kdl` -- last, so niri's merge gives these keys from whatever
  had them. The first edit keeps `config.kdl.bak-zmk-layer-hud`. niri watches its config files and
  reads them again by itself when one changes; when either file changed, `shortcuts.py` also asks
  (`niri msg action load-config-file`) so the binds land without the wait; a reload that fails is
  said on stderr, and a client that is not on PATH is no failure (hud.sh runs this under `set -e`).
  Each bind is `repeat=false`: niri repeats a held bind, Hyprland's `bind` does not. The include
  needs niri 26.04 (`NIRI_MIN`; a plain `include` is 25.11): `niri_version` reads `niri --version`
  (niri's source spells it `MAJOR.MINOR[.PATCH] (commit)`, a distribution build may use a string
  of its own, so the first `digits.digits` is taken), an older niri leaves `config.kdl` alone, and
  one that cannot be read is let through. Which compositor it is follows `NIRI_SOCKET` (in
  everything niri starts), then a niri config beside no Hyprland with `niri` on PATH.

The Linux panel's drag works from what the compositor can say. Under Hyprland the pointer's place
on the layout is its `cursorpos` (`cursor` in `panel.py`). niri's IPC has no such call, so under
niri (`NIRI_SOCKET`) the drag is worked out from the pointer's coordinates on the surface itself
(`follow_surface`, which also lets go of the echo a margin change brings back). That path is
niri's alone: Hyprland's is as it was. `ZMKHUD_DRAG=1` logs either to `panel.log`.

An output going away -- a monitor asleep or unplugged, a suspend -- takes the Linux panel's layer
surfaces with it. gtk-layer-shell drops that close from 0.10 on, leaving the window with no surface
under it, and before 0.10 it destroyed the window: either way the panel answered `show` with
nothing until it was restarted. So it asks for the close (`set_respect_close`), keeps the window
(its `delete-event` returns true), and maps its surfaces again on the monitor it would pick now
whenever monitors come or go, a surface is closed, or a `show` finds the compositor without the
HUD's (`surface_there`). A WebKit web process that goes away leaves an empty view, which is a
transparent one, so the page is loaded again, less and less often if it keeps going.

The macOS login item (`autostart enable`) runs `host/macos/launcher.c`, compiled into
`ZMK Layer HUD.app` with its own Info.plist and an ad-hoc signature. macOS's privacy checks ask the
*responsible* app, which a child inherits from its parent. Started by launchd as plain Python,
that would be Homebrew's Python.app, which carries no Bluetooth purpose string, so the feed would
lose a Bluetooth keyboard. The launcher spawns the command as its child and stays its parent; an
exec would turn it back into Python. It is rebuilt only when its source changes, because a new
binary is a new identity, and macOS would forget the grants it had.

Starting and stopping stays in `host/macos/start.sh` and `host/linux/hud.sh`; `cli.py` picks one
and gives them the same verbs. `poke` and `feed` are split off before argparse sees them and
handed their whole line, because their flags belong to `host/hudpoke.py` and `host/hudfeed.py` and
restating them here would only give them somewhere to drift apart.

## Commits, CI and releases

Commit messages start with a [Conventional Commits](https://www.conventionalcommits.org/) type --
`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `ci:`, `chore:`, and `feat!:` or a `BREAKING CHANGE:`
footer for what breaks a config, a definitions file or a command -- then the subject as usual:
`fix: the signal goes only to the host the keyboard is typing to`. The commits before this rule are
prose and stay as they are.

**CI** (`.github/workflows/ci.yml`) runs on every push to main and every pull request, on each
platform the HUD runs on:

| Job | Runs |
|---|---|
| host (ubuntu, macos) | `make test-host` with the pinned packages |
| host (Arch Linux) | every host module compiled with Arch's system Python, which the Linux panel runs under; then `test-host` and `test-firmware` |
| pages and site | `make test-hud test-site` |
| firmware module | `make test-firmware` |

**Releases** are release-please's (`.github/workflows/release.yml`, `release-please-config.json`).
Each push to main keeps a release pull request up to date: the next version from the commits since
the last release (`feat` a minor, `fix` a patch, a breaking change a major), its `CHANGELOG.md`
entry, and the version in `version.txt`. Merging it tags `vX.Y.Z` and makes the GitHub release,
which `install.sh` and `update` take. A `Release-As: x.y.z` footer in a commit's body asks for a
version outright.

The release pull request is opened by a GitHub App (the repository variable `ZMK_LAYER_HUD_APP_ID`
and the secret `ZMK_LAYER_HUD_APP_PRIVATE_KEY`; it asks for contents and pull requests, read and
write), not by the workflow's own token: a pull request opened with that token starts no workflow, and
opening one with it needs *Settings › Actions › General › Workflow permissions* changed. Opened by the
App it gets `ci` like any other pull request, and `e2e` too (below): its branch is named
`release-please--branches--main--components--zmk-layer-hud`.

## End-to-end validation

`ci` runs unit tests; nothing in it starts a panel or a compositor. `.github/workflows/e2e.yml` does:
it starts the real HUD on each platform, looks at what the platform shows of it, drives it and stops it.
`e2e/driver.py` is the one script behind every job (standard library only); only its probe of the HUD's
surfaces differs.

**When it runs.** On release-please's pull request, and on any pull request labelled
`release-validation` -- which is how a change to a panel, a compositor integration or the shortcuts is
shown to work before it merges:

```bash
gh pr edit <number> --add-label release-validation
```

On every other pull request every job is skipped by their own `if`, which GitHub reports as passed.
That is deliberate: a path or branch filter on the trigger would leave a required check pending for a
run that never comes. Whether a fork's run is also held until a maintainer approves it is not this
workflow's doing: it is the repository's Actions setting for fork pull requests, and where that asks for
an approval the run waits for it after the label is on ("A fork's pull request", below). Every event on a
gated pull request (opening, a push, a reopening, any label) runs the
validation on its own, and no run cancels another. The workflow has no `concurrency` group on purpose: a
run that is cancelled leaves cancelled checks on the commit, and the pull request shows as failed though
the validation passed, which is what a group did on the release pull request, whose opening and
`autorelease: pending` label are two events in the same second. For the same reason a label that is not
`release-validation` does not skip the jobs: a skipped run would put a passing "skipped" check under the
same name beside the real one.

**A fork's pull request: what the label gates, and what it does not.** These jobs run a pull request's
own code: its `e2e/` scripts and the HUD of its tree, with `sudo` on the runner and, in the Linux jobs,
as root in a `--privileged` container. The trigger is `pull_request`, so a fork's run has a read-only
token and no secrets, and what the code can reach is the throwaway runner.

The label is not what keeps a fork's code from such a run. A `pull_request` run is made from the
workflow files of the pull request's own merge commit, so a fork that edits `.github/workflows/` can
take the jobs' `if:` out, or add a workflow of its own, and get the same `sudo` and `--privileged` run
with no label on the pull request. Against a fork that does that, the only gate is GitHub's own approval
of fork runs: a setting of the repository (Settings, Actions, General) that decides whose runs wait for
a maintainer. Nothing in this tree can say how it is set; look at it there, and count on no more than it
asks for. What the label gates is cost and accident: with the workflow as it is here, there is no long
job per platform on every pull request, and no privileged run of a contributor's change before someone
has looked at it.

So, before labelling a fork's pull request, and before approving a run of one that GitHub holds:

1. Read the pull request's whole diff as it stands, `.github/workflows/` included: a change there
   changes what runs and what gates it, on this very run. What runs is not only `e2e/` either: the
   jobs set up and start the HUD of that tree.
2. Check that the commit the run is on is the one that was read. A push between the reading and the
   label, or the approval, puts the run on a newer commit; the run's page shows its commit, and
   `gh pr view <number> --json headRefOid` the pull request's head. The run starts when the label
   goes on, so this check comes after the fact: it cannot keep a newer commit from running, only
   find that one is. When it is, cancel the run (`gh run cancel <run-id>`), take the label off,
   and read the new commit before labelling again.
3. Take the label off when the run is done:

   ```bash
   gh pr edit <number> --remove-label release-validation
   ```

The label stays on the pull request. While it is on, and the workflow is as it is here, every later
push from the fork runs the jobs again, on code nobody has read and with no new decision by a
maintainer -- unless GitHub's approval holds that run too, which is not to be counted on without having
looked at the setting. A push that needs validating gets the label again, after its diff has been read.
The workflow does not take the label off and should not be made to try: a fork's run has a read-only
token and cannot change the pull request, which is GitHub's design. Taking the label off starts no run
(`unlabeled` is not among the trigger's types).

| Job | Where | What it starts |
|---|---|---|
| macOS | `macos-latest`; the venv from `setup --venv-only`, hidapi from Homebrew, the menubar icon opted out | the real AppKit and WKWebView panel; its surface is the panel process's window in the window list |
| Arch Linux and Hyprland | an `archlinux` container, `--privileged`, on the Ubuntu runner, whose host loads `vkms` (a virtual KMS device) because Hyprland cannot start without a DRM device | Hyprland on vkms with software GL and a minimal config (`e2e/linux/hyprland.lua`), then the real GTK 3, WebKit2 and layer-shell panel; its surfaces are `zmkhud-layer` and `zmkhud-keys` on `hyprctl layers -j` |
| Arch Linux and niri | the same container script (`E2E_COMPOSITOR=niri`), with niri running *nested*: its winit backend inside a headless `weston` (pixman), because niri's own DRM backend refuses software rendering | niri with a minimal `config.kdl` (`e2e/linux/niri.kdl`), then the same panel; its surfaces are the same two namespaces on `niri msg --json layers`, which says no geometry, so presence only |

What `e2e/driver.py` checks, in order, with an isolated `$ZMKHUD_STATE`, the 3x5 sample config and the
Bluetooth reader off:

1. `start` exits 0, and a panel stands behind `status --json` (a live pid, this copy's, the feed where
   the platform keeps it), and the page loaded and said so over the panel's bridge.
2. The platform shows the HUD's surfaces. On Hyprland and niri the shortcuts too: `hud.sh` wrote them
   (Hyprland: into `~/.config/hypr`, which Hyprland read again without errors and lists as a bind; niri: a KDL
   file with every bind `repeat=false`, included last in `config.kdl`, that `niri validate` accepts and niri
   loads without error, at the start and again when asked with `niri msg action load-config-file`).
3. `doctor` runs and names the platform (niri's is told by `NIRI_SOCKET`).
4. The socket: the token file is 0600; the right token upgrades; a wrong token, no token and a foreign
   Origin each get HTTP 403, and the feed logs each refusal (the property
   [security-review.md](security-review.md) finding 1 had only by hand).
5. `poke` is accepted and fanned out: a client that connects afterwards is replayed the layers poked.
6. `hide`, `show` and `toggle` flip `shown` in `status --json` and panel.json, and the surfaces follow
   as they are meant to: macOS draws a hidden HUD at alpha 0; under Hyprland and niri the surfaces stay
   mapped (hidden is drawn as nothing, not unmapped, so the page's timers keep counting).
7. `stop` leaves no panel or feed process, no listening socket and no surface.

A run leaves its artifacts (`e2e-macos`, `e2e-hyprland`, `e2e-niri`): the driver's log and every command's output,
the state directory (logs and panel.json, never the socket's token), the platform's own listings
(`hyprctl` or `niri msg` JSON, the window list, taken while the HUD is shown and again at the end), best-effort screenshots, and a summary table on the run's page. A
failed run is read from those first.

**What it does not prove.** It asserts no legend and no pixel: the screenshots are artifacts, never
checked. The feed runs with no keyboard and Bluetooth off, so reading a real board over USB serial, HID
or BLE, the layer signal, the typed-keys strip from real reports and the firmware are not exercised
(`poke` stands in). Nor are lock screens, password probes and Secure Input, how a drag feels, a second
monitor, the macOS login item or menubar icon, the Omarchy bar plugin, and any GPU: Hyprland runs on a
virtual device with software rendering, so a driver-specific fault (NVIDIA's DMA-BUF, say) cannot show,
and niri's own DRM backend is not run at all (the HUD never touches it; the nested niri is the same
compositor to a layer-shell client).
Those stay with whoever changed them, as the pull request template says.

**What it rests on.** On macOS, the runner's GUI session: the panel's window has to show up in the window
list, which it did on `macos-latest` (first run, 2026-11-17). If a runner image stops listing it,
`--surfaces best-effort` makes the driver skip the surface checks, say so in the report and the
summary (a skip is never counted as a pass), and rely on panel.json and the process; what that run
would not prove is that anything is on screen. Hyprland's maintainers do not support headless CI, and this job follows what
others found to work on a hosted runner (vkms, `LIBSEAT_BACKEND=noop`, software GL, the AppArmor
user-namespace setting for WebKit's sandbox), not what Hyprland documents. A runner image or an Arch
package change can break it without a change here: read the artifacts before the code. The jobs run a
pull request's own `e2e/` scripts with `sudo` and a privileged container on a throwaway runner. With
the workflow as it is here they start on a fork's pull request only when a maintainer labels it, which
is why that label comes off again after the run; against a fork that changes the workflow, what stands
in the way is GitHub's approval of fork runs and not the label ("A fork's pull request", above).

niri: its DRM backend skips software EGL renderers on purpose (`src/backend/tty.rs`, "software EGL renderers
are skipped", v26.04 and main), so on vkms it comes up with no output; the first run of this job found
that. It therefore runs nested (a `WAYLAND_DISPLAY` makes it take its winit backend) in a headless weston,
which renders in software for it. The shortcuts' include needs niri 26.04 or newer (`host/shortcuts.py`
says so and writes nothing for an older one), and Arch's package is what the job gets.

To run the driver by hand (it starts and stops the real HUD of the tree and ends every panel of it, so
it refuses outside CI without `--local`): `bin/zmk-layer-hud setup --venv-only`, then
`python3 e2e/driver.py --artifacts DIR --local` -- on macOS with the menubar opted out
(`touch ~/.config/zmk-layer-hud/menubar-off`) and the venv's Python, on Hyprland from inside the session.
Its helpers' tests, `e2e/driver_test.py`, run with `make test-host`, and so on every platform's `ci`.
