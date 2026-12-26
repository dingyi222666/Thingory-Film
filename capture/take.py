"""Capture real, timed touches using ADB on a 1200×2670 Android screen in System UI demo mode."""
import json
from pathlib import Path
import subprocess
import sys
import time

from seed import adb, package, root


def shell(*args):
    proc = adb('shell', *map(str, args), capture_output=True, text=True)
    if proc.stderr:
        raise RuntimeError(proc.stderr)
    return proc.stdout.strip()


def ready():
    activity = shell('dumpsys', 'activity', 'activities')
    if not any('topResumedActivity' in line and package + '/' in line for line in activity.splitlines()):
        raise RuntimeError('Bring 物志 · 拍摄 to the foreground first.')
    if 'showing=true' in shell('dumpsys', 'window', 'policy'):
        raise RuntimeError('The phone is locked.')
    if shell('settings', 'get', 'global', 'sysui_tuner_demo_on') != '1':
        raise RuntimeError('Enter System UI demo mode first.')


def perform(action):
    if isinstance(action, str):
        if action == 'back':
            shell('input', 'keyevent', 'BACK')
        else:
            shell('input', 'text', action.replace(' ', '%s'))
    elif len(action) == 2:
        shell('input', 'tap', *action)
    else:
        shell('input', 'swipe', *action)


def shoot(name, seconds, events):
    ready()
    destination = root / 'work' / (name + '.mp4')
    destination.parent.mkdir(exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)
    log = destination.with_suffix('.log')
    with log.open('w') as out:
        process = subprocess.Popen([
            'scrcpy', '--no-window', '--no-audio', '--no-control', '--no-power-on',
            '--video-codec=h265', '--video-bit-rate=40M', '--max-fps=60',
            f'--record={destination}', f'--time-limit={seconds}',
        ], stdout=out, stderr=subprocess.STDOUT)
        start = time.monotonic()
        try:
            while not destination.exists():
                if process.poll() is not None or time.monotonic() - start > 8:
                    raise RuntimeError(log.read_text())
                time.sleep(.02)
            origin = time.monotonic()
            for at, action in events:
                time.sleep(max(0, origin + at - time.monotonic() - .10))
                ready()
                time.sleep(max(0, origin + at - time.monotonic()))
                print(f'{time.monotonic()-origin:.3f}', action, flush=True)
                perform(action)
            if process.wait(timeout=seconds+3) != 0:
                raise RuntimeError(log.read_text())
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()
    print(log.read_text())


if __name__ == '__main__':
    name = sys.argv[1]
    takes = json.loads(Path(__file__).with_name('takes.json').read_text())
    shoot(name, *takes[name])
