"""Edit the original CC0 master of Scaling Up and mix the credited library effects."""
from functools import lru_cache
import json
from math import sqrt
import subprocess

import numpy as np

from cut import BPM, DURATION, ENDCARD, KEYS, PAIR_IN, TAPS, WALL_IN, camera
from graphics import ROOT

WORK = ROOT / 'work'
SR = 48_000
LENGTH = SR * DURATION
MUSIC = ROOT / 'assets/music/Scaling-Up.flac'
# Source bar to cut to, by destination bar. Zero-based 4/4, original tempo and pitch.
EDITS = [(8, 20), (28, 92)]

# Physical peak levels before mastering. Asset paths are relative to assets/sfx.
SAMPLES = {
    'tap': ('tap.ogg', .40), 'accent': ('accent.ogg', .312),
    'pop': ('pop.ogg', .297), 'choose': ('choose.ogg', .29),
    'switch': ('switch.ogg', .196), 'complete': ('complete.ogg', .225),
    'button': ('button.wav', .31), 'panel': ('panel.wav', .193),
    'swipe': ('swipe.wav', .17), 'return': ('return.wav', .165),
    'key1': ('key1.wav', .345), 'key2': ('key2.wav', .372),
    'key3': ('key3.wav', .305), 'key4': ('key4.wav', .333),
}


def decode(path, channels, filters=None):
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(path),
            '-ac', str(channels), '-ar', str(SR)]
    if filters:
        args += ['-af', filters]
    args += ['-f', 'f32le', '-']
    return np.frombuffer(subprocess.check_output(args), dtype='<f4')


def soundtrack():
    original = decode(MUSIC, 2).reshape(-1, 2)
    music = original[:LENGTH].copy()
    bar = SR * 240 / BPM
    # Short equal-power fades just ahead of the downbeats retain each incoming attack.
    fade = round(SR * .064)
    phase = np.linspace(0, np.pi/2, fade, dtype=np.float32)[:, None]
    for dest_bar, source_bar in EDITS:
        start = round(dest_bar * bar) - round(.014 * SR)
        pos = start + round((source_bar - dest_bar) * bar)
        music[start-fade:start] *= np.cos(phase)
        music[start-fade:start] += original[pos-fade:pos] * np.sin(phase)
        music[start:] = original[pos:pos+LENGTH-start]
    music[:240] *= np.linspace(0., 1., 240)[:, None]
    tail = round(.59*SR)
    music[-tail:] *= np.linspace(1., 0., tail)[:, None] ** 2
    return music


@lru_cache(maxsize=None)
def sample(name):
    filename, level = SAMPLES[name]
    data = decode(ROOT / 'assets/sfx' / filename, 1, 'highpass=f=175,lowpass=f=11200')
    return data * (level / np.max(np.abs(data)))


def effects(music):
    track = np.zeros_like(music)
    duck = np.ones(LENGTH, dtype=np.float32)

    def place(at, name, gain=1., shift=0.):
        start = round(at*SR)
        wave = sample(name) * gain
        pan = (.15 if camera(at).x > 960 else -.15) + shift
        track[start:start+len(wave), 0] += wave * sqrt(1-pan)
        track[start:start+len(wave), 1] += wave * sqrt(1+pan)
        # Leave headroom for the attack, with a longer release on the two confirmations.
        amount, release = (.28, .36) if name == 'complete' else (.135, .155)
        before, after = round(.03*SR), round(release*SR)
        section = duck[start-before:start+after]
        envelope = np.interp(np.arange(-before, after), [-before, 0, .027*SR, after],
                             [1., 1.-amount, 1.-amount, 1.])
        np.minimum(section, envelope, out=section)

    for at, x, _, name in TAPS:
        gain = .82 if 79.8 < at < 83.1 else 1.
        place(at+.018, name, gain, (x-600)/6000)
    for at, key in zip(KEYS, '132413243142', strict=True):
        place(at-.006, 'key'+key, .95)
    for at in (17.45, 45.68):
        place(at, 'complete')
    for at in (4.26, 6.02, 14.02, 32.17, 41.40, 47.16, 64.25):
        place(at, 'panel', .80)
    for at in (12.59, 19.56, 37.44, 43.50, 51.38, 60.53, 66.27, 83.36):
        place(at, 'return', .76)
    for at in (.13, 7.47, PAIR_IN-.07, WALL_IN-.07, 27.35, 28.75, 30.08, 44.35,
               56.62, 59.37, 60.93, 74.50, 75.63, 77.37, ENDCARD+.015):
        place(at, 'swipe')
    music *= duck[:, None]
    return track


def measure(pcm):
    analysis = subprocess.run(PCM_INPUT + [
        '-af', 'loudnorm=I=-15:TP=-1.5:LRA=8:print_format=json', '-f', 'null', '-'],
        check=True, input=pcm, capture_output=True).stderr.decode()
    result = json.loads(analysis[analysis.rfind('{'):analysis.rfind('}')+1])
    print('LUFS', result['input_i'], 'dBTP', result['input_tp'], 'LRA', result['input_lra'])
    return float(result['input_i'])


PCM_INPUT = ['ffmpeg', '-hide_banner', '-nostats', '-nostdin', '-f', 'f32le',
             '-ac', '2', '-ar', str(SR), '-i', 'pipe:0']


def mixdown():
    required = [MUSIC] + [ROOT / 'assets/sfx' / filename for filename, _ in SAMPLES.values()]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.is_file()]
    if missing:
        raise SystemExit('Supply the audio files listed in CREDITS.md. Missing: ' + ', '.join(missing))
    WORK.mkdir(exist_ok=True)
    music = soundtrack()
    foley = effects(music)
    master = (music + foley).astype('<f4', copy=False).tobytes()
    gain = -15 - measure(master)
    # 4x oversampled limiter catches the few coincident peaks at the edits.
    filters = (f'volume={gain:.3f}dB,aresample=192000,'
               f'alimiter=limit=0.72:attack=5:release=60:level=false:latency=true,aresample={SR}')
    limited = subprocess.check_output(PCM_INPUT + ['-v', 'error', '-af', filters, '-f', 'f32le', '-'],
                                      input=master)
    if len(limited) != LENGTH * 2 * 4:
        raise RuntimeError('Unexpected audio length')
    measure(limited)
    path = WORK / 'mix-building.wav'
    subprocess.run(PCM_INPUT + ['-v', 'error', '-y', '-c:a', 'pcm_s24le', str(path)],
                   input=limited, check=True)
    print(path.replace(WORK / 'mix.wav'))


if __name__ == '__main__':
    mixdown()
