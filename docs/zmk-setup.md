# Adding the layer signal to your ZMK firmware

Three changes to a ZMK config repo, then build and flash the side that talks to the host (the
central half, or the dongle). Peripheral halves need nothing.

## 1. Add the module

`config/west.yml` of a standard zmk-config repo (the one built by GitHub Actions or a local
`west build`):

```yaml
manifest:
  remotes:
    - name: zmkfirmware
      url-base: https://github.com/zmkfirmware
    - name: rafaelromao
      url-base: https://github.com/rafaelromao
  projects:
    - name: zmk
      remote: zmkfirmware
      revision: main
      import: app/west.yml
    - name: zmk-layer-hud
      remote: rafaelromao
      revision: main
  self:
    path: config
```

Any other way of passing a Zephyr module works too: `-DZMK_EXTRA_MODULES=/path/to/zmk-layer-hud`
on the `west build` command line, or a git submodule your build script hands to that flag. The
module is the repo itself: `zephyr/module.yml` at its root points cmake, Kconfig and the
devicetree bindings at `firmware/`.

The module needs a ZMK from February 2026 on (zmkfirmware/zmk#3140, which named the endpoint
calls it uses: `zmk_endpoint_get_selected`); `revision: main` has it.

## 2. Add the node to your keymap

Anywhere at the root of your `.keymap` (or a `.dtsi` it includes):

```c
/ {
    layer_signal {
        compatible = "zmk,layer-signal";
        heartbeat-ms = <2000>;
        positions;
    };
};
```

That is the whole integration: the module listens to ZMK's layer-state events, so every way of
switching layers (`&mo`, `&lt`, `&sl`, `&to`, `&tog`, conditional layers, auto-layers, other
modules) is reported. With `positions;` it also announces the physical position of every key
press, so the HUD lights the exact key whatever it produced (a chord, a combo, a macro, a
modifier or layer key). No binding changes.

Properties (all optional):

| property | default | meaning |
|---|---|---|
| `positions` | off | announce key positions too (one extra message per press and release) |
| `heartbeat-ms` | 0 (off) | re-send the current set while idle, so a HUD started mid-session converges; 2000 is good |
| `settle-ms` | 3 | coalesce a burst of layer changes into one announcement |

Layer ids 0–31 are representable: the set travels as a bitmap, so there is no per-layer cost and
no ceiling to raise. Positions 0–255 are representable; a key's position is its index in the
keymap's binding list, which is also the drawing's key order when `zmk-layer-hud import` draws the
keymap itself, or a YAML `keymap parse` made. A curated drawer file with a different key order lists
each drawer key's position in the host config (`positions:`).

`CONFIG_ZMK_LAYER_SIGNAL_GATT` carries the signal over BLE. It depends on `CONFIG_BT_PERIPHERAL`
and defaults on wherever that is set, which is any wireless ZMK build.

The module does not send what you type; the HUD host reads that from the keyboard's HID reports.
ZMK emits one report per change, so reading them cannot lose a keystroke, where the firmware
sending the same information would have to defer the read to a work item that coalesces — a key
pressed and released between two runs would never be reported held. The cost is Input Monitoring
on macOS.

## 3. Give the signal its carrier

Over USB the signal goes out on a CDC-ACM interface. The module ships a snippet that creates one:

```
west build ... -S layer-hud-usb-uart
```

When GitHub Actions builds the firmware, name the snippet on the board's entry in `build.yaml`
instead:

```yaml
include:
  - board: nice_nano_v2
    shield: corne_left
    snippet: layer-hud-usb-uart
```

It adds a `cdc-acm-uart` under `&zephyr_udc0` and sets the `zmk,layer-hud-uart` chosen node, which
is what turns `CONFIG_ZMK_LAYER_SIGNAL_UART` on. Point that chosen node at a UART yourself if you
would rather use a physical one.

Over BLE the module defines its own GATT service and needs nothing but `CONFIG_BT_PERIPHERAL`.
Subscribing requires encryption, so the signal only flows to a host the keyboard is bonded with.

The signal goes where the typing goes, and nowhere else: on the serial port while ZMK types over
USB, and over BLE while it types over BLE -- there to the selected profile's host alone. ZMK stays
connected to the hosts bonded on its other profiles, and a HUD on one of them sees nothing, as it
gets no key reports either; select that host's profile (`&bt BT_SEL n`) to type to it, and the
signal follows. Plugged in by USB, ZMK types over USB, so a build without the snippet shows nothing
while cabled.

## 4. Build and flash

```bash
west build -s zmk/app -b <board> -S layer-hud-usb-uart -- -DSHIELD=<shield> -DZMK_CONFIG=/path/to/config
```

or push and let the GitHub Actions workflow build it. Flash the central (or dongle) `.uf2`.

## 5. Verify from the host

With the keyboard connected and the host set up (`zmk-layer-hud setup`, see the README):

```bash
zmk-layer-hud feed --stdout --no-ws --no-keymap --no-keys --debug
```

Within two seconds (heartbeat) it prints `{"kind":"layers","ids":[]}`; holding a layer key
prints that layer's id, releasing prints `[]` again. Drop `--no-keys` to also see every key typed
as `{"kind":"key",…}` and, with `positions;` on, every key pressed as `{"kind":"press",…}`. Type
into a terminal and a text field meanwhile: nothing stray appears. If
it prints `cannot open`, see the README's troubleshooting; if it prints nothing, add `--raw` to log
every frame and HID report that decodes -- your typing, held while a secret is being typed --
which separates a silent keyboard from a host that cannot read it.

## Why a channel of its own

The signal travels on a transport of its own rather than inside the keyboard report, because a
report the host can read is also a report the OS can read.

The HID Usage Tables reserve keyboard-page usages 0xA5–0xDF, which makes them a tempting place to
put a signal: the report reaches a raw-HID reader on the host, and no OS is supposed to map the
usages to anything. Linux maps them. The kernel's `hid_keyboard[]` table fills every unassigned
slot with `KEY_UNKNOWN` (240) rather than with zero, and `hidinput` only drops a usage that maps to
zero — so every such report arrives as a real key event carrying whatever modifiers are held at the
time. Holding Gui while switching layers is enough to make a Wayland compositor act on it and
change workspace. `wev` and `libinput debug-events` show it plainly once you know to look, and
nothing shows it at all if you do not: applications receive a keycode with no keysym and mostly
ignore it.

On a channel of its own a frame is a frame and nothing can be read as a key: a CDC-ACM interface
over USB, notifications on the module's own GATT service over BLE. Both drop rather than block, so
the module cannot delay a keystroke however slow the host is. The listener works off ZMK's
layer-state events, so every way of switching layers is reported and behaviours that watch key
presses — auto-layer, adaptive keys, caps word, sticky keys — never see anything.

## Universal Dongle: single-keyboard HUD

Use a Universal Dongle firmware with the Layer HUD relay, and a Rommana central
built with the Layer HUD service. Keep just one receiver attached and type from
one keyboard at a time: the USB HID reports merge input from all its keyboards.
Set these in the Rommana HUD config (merge them with existing sections):

```yaml
keyboard:
  hid_format: universal-dongle
serial:
  port: /dev/ttyACM0   # replace with the actual HUD interface; macOS: /dev/cu.usbmodem…
```

This uses USB CDC for layers/positions and the receiver's USB keyboard interface
for typed characters. It does not attach directly to keyboard BLE profiles.
On Linux, grant access to the CDC interface using the receiver's instructions.
If hidraw access is denied, separately install
[`61-zmk-layer-hud-universal-dongle.rules`](../contrib/udev/61-zmk-layer-hud-universal-dongle.rules)
before systemd's seat rule, reload udev and replug; it targets only the receiver's
keyboard interface. On macOS, allow Input Monitoring for the HUD process as for
direct USB ZMK input. Do not run the HUD as root. With `feed --no-hid-keys` the
layer/position path remains usable without typed characters.

To validate, start the HUD with this config and use a disposable editor: check
both halves, a combo and modifiers, then unplug the receiver while holding a
modifier and verify the HUD resets. Repeat using direct USB/BLE with the normal
config to check that direct input is unchanged.
