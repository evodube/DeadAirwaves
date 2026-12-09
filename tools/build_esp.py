"""Builds DeadAirwaves.esp (an ESL-flagged plugin) from stations.json.

The stations are set up the way the vanilla game sets up the Atom Cats station
(quest DN054Radio): a quest that holds the transmitter in an alias, and one looping
scene whose phases each play one song through a Radio action. No scripts are used.

Every station gets its own transmitter, placed in the Commonwealth's persistent cell
(the same cell as the vanilla transmitters) with "Ignores Distance Checks" on, so it
can be heard anywhere. The plugin's only vanilla records are the Commonwealth
worldspace and its persistent cell, which are needed to hold those references.
They're copies of the Fallout4.esm records, so nothing about them changes.

Usage: python tools/build_esp.py [--out dist/Data/DeadAirwaves.esp]
"""
import argparse
import json
import os
import random
import re
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VANILLA = os.path.join(ROOT, "tools", "vanilla")

FORM_VERSION = 131          # Fallout 4 form version (same as Fallout4.esm)
ESL_FLAG = 0x200
PERSISTENT = 0x400
COMPRESSED = 0x40000

# Fallout4.esm forms (master index 00)
WRLD_COMMONWEALTH = 0x0000003C
CELL_COMMONWEALTH_PERSISTENT = 0x00018AA2
ACTI_RADIO_TRANSMITTER = 0x0001FA5A      # RadioTransmitter
SNCT_AUDIO_CATEGORY_RADIO = 0x00021B16   # AudioCategoryRadio (the Radio volume slider)
SOPM_STEREO = 0x0007EDCA                 # SOMStereo (what vanilla radio songs use)
SNDR_TYPE_STANDARD = 0x1EEF540A

# Copied from the vanilla transmitter references (RadioInstituteTransmitterRef)
XPRM_VANILLA = bytes.fromhex("000080420000804200008042cecc4c3f9998983ececc4c3e9a99993e01000000")
XRDO_MIN_WEAK = 50.0
XRDO_MAX_WEAK_BITS = 0x51BA43B7                # ~1e11, as vanilla
XRDO_IGNORES_DISTANCE = 0x1
TRANSMITTER_POS = (-16640.0, 128.0, 2688.0)    # next to the vanilla Classical Radio transmitter


def zstr(s):
    return s.encode("cp1252") + b"\0"


def sub(sig, data):
    if len(data) > 0xFFFF:
        return b"XXXX" + struct.pack("<HI", 4, len(data)) + sig.encode() + struct.pack("<H", 0) + data
    return sig.encode() + struct.pack("<H", len(data)) + data


def u8(v): return struct.pack("<B", v)
def u16(v): return struct.pack("<H", v)
def u32(v): return struct.pack("<I", v)
def i32(v): return struct.pack("<i", v)
def f32(v): return struct.pack("<f", v)


class Plugin:
    def __init__(self):
        self.next_id = 0x800      # ESL range: 0x800-0xFFF
        self.count = 0            # records + groups, for HEDR

    def new_id(self):
        if self.next_id > 0xFFF:
            raise SystemExit("ran out of ESL form IDs")
        fid = 0x01000000 | self.next_id   # 01 = this plugin (one master)
        self.next_id += 1
        return fid

    def record(self, sig, fid, subs, flags=0, compress=False):
        self.count += 1
        data = b"".join(subs)
        if compress:
            data = u32(len(data)) + zlib.compress(data, 9)
            flags |= COMPRESSED
        return sig.encode() + struct.pack("<IIIIHH", len(data), flags, fid, 0, FORM_VERSION, 0) + data

    def raw_record(self, raw):
        self.count += 1
        return raw

    def group(self, label, gtype, body):
        self.count += 1
        if isinstance(label, str):
            label = struct.unpack("<I", label.encode())[0]
        return b"GRUP" + struct.pack("<IIiHHHH", 24 + len(body), label, gtype, 0, 0, 0, 0) + body


def edid_part(s):
    return re.sub(r"[^A-Za-z0-9]", "", s)


def sound_path(station, song):
    return "Data\\Sound\\FX\\MUS\\Radio\\DeadAirwaves\\%s\\%s.wav" % (station["id"], edid_part(song["title"]))


def playlist(station):
    """A few shuffled rounds of every song, with no song coming back within a few songs of
    itself, including where the loop wraps around to the start."""
    n = len(station["songs"])
    rounds = station.get("playlist_rounds", 3)
    gap = min(4, n // 2)
    rng = random.Random(station.get("seed", 0))
    for _ in range(10000):
        order = []
        for _r in range(rounds):
            order += rng.sample(range(n), n)
        total = len(order)
        ok = all(order[i] != order[(i + d) % total] for i in range(total) for d in range(1, gap + 1))
        if ok:
            return order
    raise SystemExit("couldn't build a playlist for " + station["name"])


def build(cfg):
    p = Plugin()
    refs, quests, mesgs, sndrs = [], [], [], []
    tag = "DAW_"

    for st in cfg["stations"]:
        sid = st["id"]
        ref_id, quest_id, scene_id, mesg_id = p.new_id(), p.new_id(), p.new_id(), p.new_id()
        song_ids = [p.new_id() for _ in st["songs"]]

        # Sound descriptors, one per song
        atten = int(round(st.get("attenuation_db", 8.0) * 100))
        for song, fid in zip(st["songs"], song_ids):
            sndrs.append(p.record("SNDR", fid, [
                sub("EDID", zstr("%sMUS%s%s" % (tag, sid, edid_part(song["title"])))),
                sub("CNAM", u32(SNDR_TYPE_STANDARD)),
                sub("GNAM", u32(SNCT_AUDIO_CATEGORY_RADIO)),
                sub("ANAM", zstr(sound_path(st, song))),
                sub("ONAM", u32(SOPM_STEREO)),
                sub("LNAM", u32(0)),
                # freq shift 0, freq variance 0, priority 128, db variance 0, static attenuation
                sub("BNAM", struct.pack("<bbBBH", 0, 0, 128, 0, atten)),
            ]))

        # Station name shown on the Pip-Boy (the alias's display name, as Classical Radio does)
        mesgs.append(p.record("MESG", mesg_id, [
            sub("EDID", zstr("%sRadioDisplay%s" % (tag, sid))),
            sub("DESC", zstr("")),
            sub("FULL", zstr(st["name"])),
            sub("INAM", u32(0)),
            sub("DNAM", u32(0)),
            sub("TNAM", u32(2)),
        ]))

        # Transmitter
        x, y, z = TRANSMITTER_POS
        y += 256.0 * (len(refs) + 1)
        refs.append(p.record("REFR", ref_id, [
            sub("EDID", zstr("%sRadioTransmitter%sRef" % (tag, sid))),
            sub("NAME", u32(ACTI_RADIO_TRANSMITTER)),
            sub("XPRM", XPRM_VANILLA),
            sub("XRDO", f32(st["frequency"]) + f32(XRDO_MIN_WEAK) + u32(XRDO_MAX_WEAK_BITS) + u32(XRDO_IGNORES_DISTANCE)),
            sub("DATA", struct.pack("<6f", x, y, z, 0.0, 0.0, 0.0)),
        ], flags=PERSISTENT))

        # Looping scene: one phase and one Radio action per playlist slot
        order = playlist(st)
        phases, actions = [], []
        for i, song_index in enumerate(order):
            phases += [
                sub("HNAM", b""), sub("NAM0", zstr("")), sub("NEXT", b""), sub("NEXT", b""),
                sub("WNAM", u32(350)), sub("HNAM", b""),
            ]
            song = st["songs"][song_index]
            actions += [
                sub("ANAM", u16(6)),                       # Radio
                sub("NAM0", zstr(song["title"])),
                sub("ALID", i32(0)),                       # the transmitter alias
                sub("INAM", u32(i + 1)),
                sub("SNAM", u32(i)), sub("ENAM", u32(i)),  # start and end phase
                sub("DATA", u32(0)),                       # no topic
                sub("HTID", u32(song_ids[song_index])),    # play this song
                sub("DMAX", f32(0.0)),
                sub("ANAM", b""),
            ]
        scene = [
            sub("EDID", zstr("%s%sRadioLoop" % (tag, sid))),
            # Begin on Quest Start, Show All Text, Repeat Conditions While True, flag 8 (as vanilla radio)
            sub("FNAM", u32(0x10D)),
        ] + phases + [
            sub("ALID", i32(0)), sub("LNAM", u32(0)), sub("DNAM", u32(0)),
        ] + actions + [
            sub("PNAM", u32(quest_id)),
            sub("INAM", u32(len(order))),
            sub("VNAM", struct.pack("<4I", 3, 3, 3, 3)),
            sub("XNAM", u32(0)),
        ]
        scene_rec = p.record("SCEN", scene_id, scene, compress=True)

        quest = p.record("QUST", quest_id, [
            sub("EDID", zstr("%sRadio%sQuest" % (tag, sid))),
            sub("FULL", zstr(st["name"])),
            # Start Game Enabled + 0x10 + Run Once (as RadioSilverShroudQuest), priority 30
            sub("DNAM", struct.pack("<HBBfB3s", 0x0111, 30, 0, 0.0, 0, b"\0\0\0")),
            sub("NEXT", b""),
            sub("ANAM", u32(1)),
            sub("ALST", u32(0)),
            sub("ALID", zstr("Transmitter")),
            sub("FNAM", u32(0x4000)),       # Uses Stored Text, as Classical Radio
            sub("ALFR", u32(ref_id)),
            sub("ALDN", u32(mesg_id)),
            sub("VTCK", u32(0)),
            sub("ALED", b""),
        ])
        quests.append(quest + p.group(quest_id, 10, scene_rec))

    # Commonwealth worldspace and persistent cell (identical copies of Fallout4.esm's)
    wrld_raw = open(os.path.join(VANILLA, "WRLD_Commonwealth.bin"), "rb").read()
    wrld = p.record("WRLD", WRLD_COMMONWEALTH, [wrld_raw[24:]],
                    flags=struct.unpack_from("<I", wrld_raw, 8)[0], compress=True)
    cell = p.raw_record(open(os.path.join(VANILLA, "CELL_CommonwealthPersistent.bin"), "rb").read())
    cell_children = p.group(CELL_COMMONWEALTH_PERSISTENT, 6,
                            p.group(CELL_COMMONWEALTH_PERSISTENT, 8, b"".join(refs)))
    wrld_group = p.group("WRLD", 0, wrld + p.group(WRLD_COMMONWEALTH, 1, cell + cell_children))

    body = (wrld_group
            + p.group("QUST", 0, b"".join(quests))
            + p.group("MESG", 0, b"".join(mesgs))
            + p.group("SNDR", 0, b"".join(sndrs)))

    header_subs = [
        sub("HEDR", f32(1.0) + u32(p.count) + u32(p.next_id)),
        sub("CNAM", zstr(cfg.get("author", ""))),
        sub("SNAM", zstr(cfg.get("description", ""))),
        sub("MAST", zstr("Fallout4.esm")),
        sub("DATA", struct.pack("<Q", 0)),
    ]
    data = b"".join(header_subs)
    tes4 = b"TES4" + struct.pack("<IIIIHH", len(data), ESL_FLAG, 0, 0, FORM_VERSION, 0) + data
    return tes4 + body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(ROOT, "stations.json"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    out = a.out or os.path.join(ROOT, "dist", "Data", cfg["plugin"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    data = build(cfg)
    open(out, "wb").write(data)
    print("wrote %s (%d bytes)" % (out, len(data)))


if __name__ == "__main__":
    main()
