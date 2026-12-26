#!/usr/bin/env python3
"""Put a human narrator's page-by-page recordings into the book (Plautdietsch: one phone recording per page).

    python3 tools/voice.py pdt 0=cover.m4a 1=garden.m4a ...

The number is the page number printed in the book (0 = the cover). Trims the silence at both ends, keeps the voice at
about -20 LUFS with safe peaks, saves audio/<code>/<page>.mp3 and prints every pause (in seconds of the SAVED file),
so the sentence starts a scene is timed to can be written into "cues" in content/i18n/<code>.json.
"""
import json, os, re, subprocess, sys
from common import path, story

LUFS, PEAK = -20.0, -1.5


def ff(src, af):
    return subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', src, '-af', af, '-f', 'null', '-'], capture_output=True, text=True).stderr


def pauses(src, d=0.18):
    log = ff(src, f'silencedetect=n=-36dB:d={d}')
    return list(zip([float(x) for x in re.findall(r'silence_start: ([\d.-]+)', log)], [float(x) for x in re.findall(r'silence_end: ([\d.]+)', log)]))


def main():
    code, items = sys.argv[1], [a.split('=', 1) for a in sys.argv[2:]]
    pages = story()['pages']
    os.makedirs(path('audio', code), exist_ok=True)
    for n, src in items:
        pid = pages[int(n)]['id']
        total = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout)
        gaps = pauses(src)
        a, k = 0, 0
        if gaps and gaps[0][0] < 0.05:
            while k + 1 < len(gaps) and gaps[k + 1][0] - gaps[k][1] < 0.12:   # a click, not speech: keep trimming
                k += 1
            a = max(0, gaps[k][1] - 0.25)
        b, k = total, len(gaps) - 1
        if gaps and gaps[-1][1] > total - 0.05:
            while k > 0 and gaps[k][0] - gaps[k - 1][1] < 0.12:   # the tap that stops the recording is not speech either
                k -= 1
            b = min(total, gaps[k][0] + 0.45)
        level = float(re.findall(r'I:\s+(-[\d.]+) LUFS', ff(src, 'ebur128'))[-1])
        out = path('audio', code, pid + '.mp3')
        af = f'volume={LUFS - level:.2f}dB,alimiter=limit={PEAK}dB:level=false,afade=t=in:d=0.05,afade=t=out:st={b - a - 0.2:.3f}:d=0.2'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{a:.3f}', '-to', f'{b:.3f}', '-i', src, '-af', af, '-ac', '1', '-ar', '44100',
                        '-c:a', 'libmp3lame', '-b:a', '96k', out], check=True)
        print(f'{n} {pid}: {b - a:.1f} s (was {level} LUFS); speech restarts after a pause at:')
        print('   ' + ', '.join(f'{e:.2f} ({e - s:.2f} s)' for s, e in pauses(out) if e < b - a - 0.1))


if __name__ == '__main__':
    main()
