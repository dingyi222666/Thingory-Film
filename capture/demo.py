"""Start or restore System UI demo mode without changing the user's animation settings."""
import json
import sys
from seed import adb, root

state_file = root / 'work' / 'previous-display.json'
keys = ('sysui_demo_allowed', 'sysui_tuner_demo_on')


def get(key):
    return adb('shell', 'settings', 'get', 'global', key, capture_output=True, text=True).stdout.strip()


def put(key, value):
    if value == 'null':
        adb('shell', 'settings', 'delete', 'global', key)
    else:
        adb('shell', 'settings', 'put', 'global', key, value)


def send(command, **values):
    args = ['am', 'broadcast', '-a', 'com.android.systemui.demo', '-e', 'command', command]
    for k, value in values.items():
        args.extend(['-e', k, value])
    adb('shell', *args, capture_output=True)


def start():
    state_file.parent.mkdir(exist_ok=True)
    if not state_file.exists():
        state_file.write_text(json.dumps({key: get(key) for key in keys}))
    if json.loads(state_file.read_text())[keys[1]] == '1':
        return
    put(keys[0], '1')
    send('enter')
    put(keys[1], '1')
    send('clock', hhmm='0941')
    send('notifications', visible='false')
    send('network', wifi='show', level='4', mobile='show', datatype='5g', fully='true')
    send('battery', level='100', plugged='false')
    assert get(keys[1]) == '1'


def restore():
    state = json.loads(state_file.read_text())
    if state[keys[1]] != '1':
        send('exit')
        for key in reversed(keys):
            put(key, state[key])
    assert state == {key: get(key) for key in keys}
    state_file.unlink()
    print('System UI restored', state)


if __name__ == '__main__':
    {'start': start, 'restore': restore}[sys.argv[1]]()
