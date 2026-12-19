"""Tests for the HID Remapper r2026-11-26 keyboard input collection."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import hudfeed


# Keyboard input prefix captured from firmware/src/our_descriptor.cc at ccc5e06,
# excluding the following LED output and mouse/consumer collections.
DESCRIPTOR = bytes.fromhex(
    "05010906a1018502050719e029e7150025017501950881021904297395708102"
    "1987298b95058102099009919502810295018103"
)


class ReceiverHid(unittest.TestCase):
    def test_bitmap_ranges_and_release(self):
        r = bytearray.fromhex("02 03 01 00 00 00 00 00 00 00 00 00 00 00 00 80 e1")
        self.assertEqual(hudfeed.split_dongle_report(r), (3, [4, 0x73, 0x87, 0x90, 0x91]))
        self.assertEqual(hudfeed.split_dongle_report([2, 0] + [0] * 15), (0, []))
        self.assertIsNone(hudfeed.split_dongle_report([1] + [0] * 16))
        self.assertIsNone(hudfeed.split_dongle_report(r[:-1]))
        self.assertEqual(hudfeed.split_report([1, 3, 0, 4]), (3, b"\x04"))

    def test_linux_discovery_accepts_only_one_matching_usb_keyboard(self):
        with TemporaryDirectory() as tmp:
            def add(node, descriptor, bus="0003"):
                dev = Path(tmp, node, "device")
                dev.mkdir(parents=True)
                (dev / "uevent").write_text(f"HID_ID={bus}:0000CAFE:0000BAF2\nHID_NAME=Receiver\n")
                (dev / "report_descriptor").write_bytes(descriptor)
            add("hidraw0", DESCRIPTOR)
            add("hidraw1", b"\x06\x00\xff")
            add("hidraw2", DESCRIPTOR, "0005")
            r = hudfeed.DongleHidrawReader(lambda m: None, vid=0xCAFE, pid=0xBAF2, sysfs=tmp)
            self.assertEqual(r.find(), [("/dev/hidraw0", "Receiver")])
            add("hidraw3", DESCRIPTOR)
            self.assertEqual(r.find(), [])

    def test_macos_usage_filters_before_deduplication(self):
        devs = [{"path": b"config", "usage_page": 0xFF00, "usage": 0x22},
                {"path": b"input", "usage_page": 1, "usage": 2},
                {"path": b"input", "usage_page": 1, "usage": 6}]
        r = hudfeed.DongleHidKeysReader(lambda m: None, vid=0xCAFE, pid=0xBAF2)
        r.hid = SimpleNamespace(enumerate=lambda *args: devs)
        self.assertEqual(r.find(), [(b"input", "?")])

    def test_receiver_mode_is_explicit_and_preserves_configured_cdc(self):
        with TemporaryDirectory() as tmp:
            config = Path(tmp, "config.yaml")
            def feed(text, **opts):
                config.write_text(text + "\nfeed: {secure_input: 0}\n")
                return hudfeed.Feed(lambda m: None, config=str(config), keymap=False,
                                    sessions=False, log=lambda msg: None, **opts)
            direct = feed("keyboard: {name: Rommana}")
            self.assertIsNotNone(direct.ble)
            self.assertEqual(direct.hid.vid, hudfeed.ZMK_VID)
            cfg = "keyboard: {hid_format: universal-dongle}\nserial: {port: /dev/test-cdc}"
            receiver = feed(cfg)
            self.assertIsNone(receiver.ble)
            self.assertEqual(receiver.hid.vid, 0xCAFE)
            self.assertEqual(receiver.reader.port, "/dev/test-cdc")
            self.assertIsNone(feed(cfg, hid_keys=False).hid)
            self.assertIsNone(feed("keyboard: {hid_format: universal-dongle}").hid)

    def test_receiver_snapshot_uses_normal_stream_release_on_disconnect(self):
        messages = []
        stream = hudfeed.Stream(messages.append, "Receiver")
        mods, keys = hudfeed.split_dongle_report([2, 2, 1] + [0] * 14)
        stream.message({"kind": "keys", "mods": mods, "keys": keys}, 0)
        stream.close()
        self.assertTrue(any(m.get("type") == "keyDown" and m.get("flags", {}).get("shift")
                            for m in messages), messages)
        self.assertTrue(any(m.get("type") == "keyUp" for m in messages), messages)
        self.assertTrue(any(m.get("type") == "flagsChanged" and not m.get("flags", {}).get("shift")
                            for m in messages), messages)
