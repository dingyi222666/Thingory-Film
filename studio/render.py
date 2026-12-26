"""Build the movie or sample timecoded proof frames, running from any working directory."""
import argparse
from fractions import Fraction
import json
import subprocess
from time import monotonic

import numpy as np
import skia as sk

from cut import DURATION, FPS, PAIR, PAIR_IN, SHOTS, TAPS, WALL_IN, camera, media
from device import Recorder, device
from graphics import ROOT, PAPER, rgba, smooth
from titles import backdrop, captions, endcard

WORK = ROOT / 'work'
MOVIE = ROOT / 'Thingory.mp4'
SHARE = ROOT / 'Thingory-1080p.mp4'
COLOR = 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'


def validate_export(path, width, fps, audio):
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)]))
    streams = {stream['codec_type']: stream for stream in info['streams']}
    video = streams['video']
    if (video['width'] != width or video['height'] != width*9//16
            or any(video.get(tag) != 'bt709' for tag in ('color_space', 'color_primaries', 'color_transfer'))
            or Fraction(video['avg_frame_rate']) != fps
            or int(video['nb_frames']) != fps*DURATION or float(video['duration']) != DURATION):
        raise RuntimeError('Unexpected video dimensions, color, duration or cadence')
    if audio:
        track = streams['audio']
        if (track['codec_name'] != 'aac' or track['sample_rate'] != '48000' or track['channels'] != 2
                or abs(float(track['duration']) - DURATION) > .001):
            raise RuntimeError('Unexpected soundtrack or duration')
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(path),
                    '-map', '0:v', '-map', '0:a?', '-f', 'null', '-'], check=True)


def share():
    building = WORK / '1080p-rendering.mp4'
    subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(MOVIE), '-map', '0:v', '-map', '0:a',
        '-filter_threads', '4', '-vf', f'scale=1920:1080:flags=lanczos+accurate_rnd,setsar=1,{COLOR}',
        '-c:v', 'libx264', '-preset', 'medium', '-threads', '7', '-profile:v', 'high',
        '-crf', '16', '-g', str(2*FPS), '-pix_fmt', 'yuv420p', '-color_range', 'tv',
        '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
        '-c:a', 'copy', '-map_metadata', '0', '-movflags', '+faststart', str(building)], check=True)
    validate_export(building, 1920, FPS, True)
    print(building.replace(SHARE))


class Stage:
    def __init__(self, width):
        self.width = width
        self.height = width * 9 // 16
        self.video = Recorder()
        self.second = Recorder()
        self.pixels = np.empty((self.height, width, 4), dtype=np.uint8)
        info = sk.ImageInfo.Make(width, self.height, sk.kRGBA_8888_ColorType, sk.kOpaque_AlphaType)
        self.surface = sk.Surface.MakeRasterDirect(info, self.pixels, width * 4)
        self.canvas = self.surface.getCanvas()
        self.canvas.scale(width/1920, width/1920)

    def render(self, t):
        c = self.canvas
        shot, pts = media(t)
        if shot is not None:
            view = camera(t)
            backdrop(c, t, view)
            pair = PAIR_IN <= t < WALL_IN
            if pair:
                c.save()
                push = 1 + .026 * smooth(t, PAIR_IN, WALL_IN)
                center = (view.x + PAIR.x) / 2
                c.translate(center, 540)
                c.scale(push, push)
                c.translate(-center, -540)
            device(c, view, self.video.at(shot, pts), t, TAPS)
            if pair:
                # The two actual item details, recorded separately after the same import.
                mouse = self.second.at('recorded-items', min(9.05, 6.55 + t - PAIR_IN))
                device(c, PAIR, mouse, t)
                c.restore()
            captions(c, t)
        else:
            c.clear(rgba(PAPER))
        endcard(c, t)
        return self.pixels

    def close(self):
        self.video.close()
        self.second.close()

    def proof(self, seconds):
        for t in sorted(seconds):
            self.render(t)
            path = WORK / f'proof-{t:.2f}.png'
            self.surface.makeImageSnapshot().save(str(path), sk.kPNG)
        self.close()

    def movie(self, preview=False):
        fps = 30 if preview else FPS
        track = WORK / 'mix.wav'
        output = WORK / 'draft.mp4' if preview else MOVIE
        building = WORK / f'{output.stem}-rendering.mp4'
        args = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba',
                '-s:v', f'{self.width}x{self.height}', '-r', str(fps), '-i', 'pipe:0']
        audio = track.is_file()
        if not audio and not preview:
            raise FileNotFoundError('Generate the soundtrack with studio/sound.py before export.')
        if audio:
            args += ['-i', str(track), '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000']
        args += ['-filter_threads', '4', '-vf', 'scale=iw:ih:flags=accurate_rnd+full_chroma_int:in_range=pc:'
                 f'out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,{COLOR}', '-c:v', 'libx264',
                 '-preset', 'veryfast' if preview else 'medium', '-threads', '7',
                 '-crf', '17' if preview else '15.5', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
                 '-color_range', 'tv', '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
                 '-g', str(fps*2), '-movflags', '+faststart', '-metadata', 'title=物志 Thingory · 个人物品账本',
                 '-metadata', 'comment=物志 Android 操作实录 · 示例账本 | Music: Scaling Up by Ruskerdax (CC0 1.0) '
                 '| SFX: Kenney, Ben Burnes (CC0 1.0)', str(building)]
        count = fps * DURATION
        start = monotonic()
        with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
            try:
                for i in range(count):
                    frame = self.render(i/fps)
                    encoder.stdin.write(frame.data)
                    if (i+1) % (2*fps) == 0:
                        speed = (i+1)/(monotonic()-start)
                        print(f'{i+1:4d}/{count} frames · {speed:.1f} fps · {(count-i-1)/speed:.0f}s left', flush=True)
            finally:
                self.close()
                encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError('Video encoder failed')
        validate_export(building, self.width, fps, audio)
        building.replace(output)
        print(output, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['proof', 'preview', 'movie', 'share'])
    parser.add_argument('seconds', type=float, nargs='*')
    parser.add_argument('--width', type=int)
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    if args.mode == 'share':
        if not MOVIE.is_file():
            parser.error('Render the movie first to create Thingory.mp4.')
        share()
        return
    if args.mode == 'proof':
        if not args.seconds or not all(0 <= t < DURATION for t in args.seconds):
            parser.error(f'Choose frame times in [0, {DURATION}) seconds. Try proof 88.')
        takes = {media(t)[0] for t in args.seconds} - {None}
    else:
        takes = {name for name, _ in SHOTS}
    missing = sorted(f'{name}.mp4' for name in takes if not (ROOT / 'assets/takes' / f'{name}.mp4').is_file())
    if missing:
        parser.error('Supply recordings in assets/takes/ or try proof 88 for the end card. '
                     'Missing files: ' + ', '.join(missing))
    width = args.width or {'proof': 960, 'preview': 1280, 'movie': 3840}[args.mode]
    assert width % 16 == 0
    assert all(a[1][-1][0] == b[1][0][0] for a, b in zip(SHOTS, SHOTS[1:]))
    stage = Stage(width)
    if args.mode == 'proof':
        stage.proof(args.seconds)
    else:
        stage.movie(preview=args.mode == 'preview')


if __name__ == '__main__':
    main()
