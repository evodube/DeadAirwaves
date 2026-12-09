"""Converts the album tracks into the sound files DeadAirwaves.esp plays.

Every song becomes a 16-bit PCM stereo WAV at 48 kHz, loudness-matched to the same
level (stations.json "loudness_target_lufs", two-pass EBU R128 loudnorm), and is
written where the plugin's sound descriptors point:

    <out>\\Sound\\FX\\MUS\\Radio\\DeadAirwaves\\<station id>\\<Title without spaces>.wav

Needs ffmpeg on PATH (or pass --ffmpeg).

Usage:
    python tools/convert_songs.py --albums "C:\\Users\\Dan\\Desktop\\Albums" [--out dist\\Data]
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edid_part(s):
    return re.sub(r"[^A-Za-z0-9]", "", s)


def find_source(albums_root, station, song):
    for album in station["albums"]:
        path = os.path.join(albums_root, *re.split(r"[\\/]", album), song["file"])
        if os.path.isfile(path):
            return path
    return None


def measure(ffmpeg, src, target):
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-i", src,
           "-af", "loudnorm=I=%s:TP=-1.5:LRA=11:print_format=json" % target, "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True, errors="replace").stderr
    j = err[err.rfind("{"):err.rfind("}") + 1]
    return json.loads(j)


def convert(ffmpeg, src, dst, target):
    m = measure(ffmpeg, src, target)
    af = ("loudnorm=I={t}:TP=-1.5:LRA=11:measured_I={i}:measured_TP={tp}:measured_LRA={lra}:"
          "measured_thresh={th}:offset={off}:linear=true").format(
        t=target, i=m["input_i"], tp=m["input_tp"], lra=m["input_lra"], th=m["input_thresh"],
        off=m["target_offset"])
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-map", "0:a:0",
           "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", "-map_metadata", "-1", dst]
    subprocess.run(cmd, check=True)
    return m["input_i"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--albums", required=True, help="folder holding the album folders")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "Data"), help="the mod's Data folder")
    ap.add_argument("--config", default=os.path.join(ROOT, "stations.json"))
    ap.add_argument("--ffmpeg", default="ffmpeg")
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding="utf-8"))
    target = cfg.get("loudness_target_lufs", -16.0)
    missing = []
    for st in cfg["stations"]:
        folder = os.path.join(a.out, "Sound", "FX", "MUS", "Radio", "DeadAirwaves", st["id"])
        os.makedirs(folder, exist_ok=True)
        for song in st["songs"]:
            src = find_source(a.albums, st, song)
            if not src:
                missing.append("%s: %s" % (st["name"], song["file"]))
                continue
            dst = os.path.join(folder, edid_part(song["title"]) + ".wav")
            was = convert(a.ffmpeg, src, dst, target)
            print("%-22s %-28s %6s LUFS -> %s LUFS" % (st["name"], song["title"], was, target))
    if missing:
        print("\nNot found:\n  " + "\n  ".join(missing))
        sys.exit(1)


if __name__ == "__main__":
    main()
