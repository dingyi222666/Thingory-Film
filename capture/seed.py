"""Send a v2 backup and local product covers to the isolated debug app."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import io
import argparse
import json
import subprocess
import tarfile

package = 'com.thingory.app.film'
root = Path(__file__).resolve().parents[1]
items = [
    # cover, display name, brand, model, category, price in yuan, days ago, notes
    ('headphones', 'AirPods Max', 'Apple', 'AirPods Max', 10, 3999, 485, '橙色，通勤和在家听歌用。'),
    ('laptop', 'MacBook Air 13', 'Apple', 'MacBook Air', 8, 7499, 560, '天蓝色，16 GB + 512 GB。'),
    ('phone', 'iPhone 17', 'Apple', 'iPhone 17', 6, 5999, 416, '鼠尾草绿，256 GB。'),
    ('speaker', 'HomePod mini', 'Apple', 'HomePod mini', 10, 749, 733, '客厅书架上，早餐时听播客。'),
    ('keyboard', 'Pebble Keys 2', 'Logitech', 'K380s', 11, 229, 205, '书房的无线键盘。'),
    ('earbuds', 'AirPods Pro 3', 'Apple', 'AirPods Pro 3', 10, 1899, 198, '跑步和健身用。'),
    ('pack', '日常双肩包', 'Peak Design', 'Everyday 20L', 16, 1699, 905, '周末出门，带电脑正好。'),
    ('pad', 'iPad mini', 'Apple', 'iPad mini', 7, 3599, 572, '紫色，随身阅读。'),
    ('mouse', 'MX Master 3S', 'Logitech', 'MX Master 3S', 11, 699, 690, '书桌右手边。'),
    ('instax', 'instax mini 12', 'Fujifilm', 'mini 12', 13, 599, 295, '薄荷绿，朋友送的毕业礼物。'),
    ('pill', 'Beats Pill', 'Beats', 'Pill', 10, 999, 311, '露营用的便携音箱。'),
    ('bottle', '宽口运动水壶', 'Nalgene', '32 oz', 4, 109, 177, '爬山随身带。'),
    ('watch', 'Apple Watch SE', 'Apple', 'SE 3', 12, 1999, 216, '运动记录。'),
    ('sling', '随行斜挎包', 'Peak Design', 'Sling 3L', 16, 649, 90, '出门装手机和钥匙。'),
    ('drone', 'Mini 4 Pro', 'DJI', 'Mini 4 Pro', 13, 4788, 619, '收纳盒放在书柜第二层。'),
    ('gimbal', 'Osmo Pocket 3', 'DJI', 'Osmo Pocket 3', 13, 3499, 329, '假期旅行用。'),
]
events = [
    ('headphones', 'accessory', 129, 432, '旅行收纳包'),
    ('headphones', 'accessory', 349, 186, '更换耳垫'),
    ('headphones', 'maintenance', 69, 60, '耳机清洁保养'),
    ('laptop', 'accessory', 299, 510, '多口扩展坞'),
    ('phone', 'accessory', 99, 410, '透明保护壳'),
    ('phone', 'repair', 199, 158, '维修充电口'),
    ('pad', 'accessory', 569, 344, '智能双面夹'),
    ('drone', 'accessory', 399, 535, '备用电池'),
]
subscriptions = [('iCloud+', 21, 1, 2), ('Apple Music', 11, 1, 5), ('哔哩哔哩大会员', 148, 12, 13),
                 ('网易云音乐', 15, 1, 17), ('少数派会员', 199, 12, 38)]


def adb(*args, **kwargs):
    return subprocess.run(['adb', *args], check=True, **kwargs)


def seed(vision_model=None):
    now = int(adb('shell', 'date', '+%s', capture_output=True).stdout)
    midnight = datetime.fromtimestamp(now, timezone.utc).replace(hour=0, minute=0, second=0)

    def day(n):
        return int((midnight - timedelta(days=n)).timestamp() * 1000)

    snapshot = dict(schemaVersion=2, items=[], events=[], subscriptions=[])
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for i, (key, name, brand, model, category, price, age, note) in enumerate(items):
            if vision_model and key in ('keyboard', 'mouse'):
                continue  # These two items will actually be imported from the screenshot.
            cover = root / f'assets/items/{key}.png'
            cover_uri = None
            if cover.is_file():
                archive.add(cover, arcname=f'covers/{key}.png')
                cover_uri = f'file://@COVERS@/{key}.png'
            snapshot['items'].append(dict(
                uuid=key, name=name, brand=brand, model=model, categoryId=category,
                purchasePrice=price * 100, purchaseAt=day(age), currency='CNY',
                channel='Apple Store' if brand == 'Apple' else '京东自营', notes=note,
                coverImageHash=cover_uri, createdAt=day(age), updatedAt=now * 1000 - i * 60000,
            ))
        for key, kind, amount, age, note in events:
            snapshot['events'].append(dict(
                uuid=f'{key}-{age}', itemUuid=key, type=kind, amount=amount * 100, occurredAt=day(age),
                note=note, createdAt=day(age), updatedAt=day(age),
            ))
        for i, (name, price, months, due) in enumerate(subscriptions):
            snapshot['subscriptions'].append(dict(
                uuid=f'sub-{i}', name=name, priceMinor=price * 100, currency='CNY', cycleMonths=months,
                nextChargeAt=day(-due), createdAt=day(240), updatedAt=day(2),
            ))
        data = json.dumps(snapshot, ensure_ascii=False).encode()
        entry = tarfile.TarInfo('shoot.json')
        entry.size = len(data)
        archive.addfile(entry, io.BytesIO(data))
    adb('shell', 'am', 'force-stop', package)
    adb('shell', 'run-as', package, 'mkdir', '-p', 'files')
    adb('shell', '-T', 'run-as', package, 'tar', '-xf', '-', '-C', 'files', input=buf.getvalue())
    extra = ['--es', 'visionModel', vision_model] if vision_model else []
    adb('shell', 'am', 'start', '-W', '-n', package + '/com.thingory.app.android.MainActivity', *extra)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--vision-model')
    seed(parser.parse_args().vision_model)
