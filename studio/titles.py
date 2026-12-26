"""Two-line action captions, Material Symbols Rounded and the original Thingory mark."""
from bisect import bisect_right
from functools import lru_cache

import skia as sk

from cut import ENDCARD, PAIR_IN, WALL_IN
from graphics import (BLUE, BRAND, INK, IRIS, MUTED, PAPER, PINE, RUST, arrive, cookie, ink,
                      label, mark, rgba, roundbox, smooth, tint, width)

# Start, action, object, Material symbol, accent. Type sits opposite the demonstration.
CUES = [
    (3.49, '打开', 'AI 识图', 'auto_awesome', IRIS),
    (6.24, '选择', '订单截图', 'photo_library', IRIS),
    (12.94, '自动识别', '商品和价格', 'receipt_long', IRIS),
    (17.39, '多件商品', '分别入库', 'check', PINE),
    (PAIR_IN, '核对', '购买记录', 'inventory_2', PINE),
    (WALL_IN, '浏览', '家当墙', 'grid_view', PINE),
    (31.44, '手动填写', '名称和价格', 'edit', PINE),
    (37.62, '选择分类', '填写日期', 'calendar_month', PINE),
    (40.46, '在线搜图', '设置封面', 'image_search', IRIS),
    (44.05, '保存到', '家当墙', 'check', PINE),
    (46.74, '按品牌和分类', '筛选物品', 'tune', PINE),
    (53.28, '查看', '日均成本', 'wallet', RUST),
    (56.50, '回看', '每笔花费', 'receipt_long', RUST),
    (61, '管理', '订阅服务', 'credit_card', BLUE),
    (64.10, '确认', '下次扣费日', 'calendar_month', BLUE),
    (67.50, '查看', '分类占比', 'pie_chart', PINE),
    (71.74, '切换', '图表样式', 'bar_chart', PINE),
    (74.42, '回顾', '月度支出', 'monitoring', PINE),
    (78.09, '切换', '主题色', 'palette', PINE),
    (83.45, '本地备份', '随时恢复', 'hard_drive', PINE),
]
TIMES = [cue[0] for cue in CUES] + [ENDCARD - .095]
SYMBOLS = {
    'auto_awesome': 0xe65f, 'photo_library': 0xe413, 'receipt_long': 0xef6e,
    'check': 0xe668, 'inventory_2': 0xe1a1, 'grid_view': 0xe9b0, 'edit': 0xf097,
    'calendar_month': 0xebcc, 'image_search': 0xe43f, 'tune': 0xe429, 'wallet': 0xf8ff,
    'credit_card': 0xe8a1, 'pie_chart': 0xf0da, 'bar_chart': 0xe26b, 'monitoring': 0xf190,
    'palette': 0xe40a, 'hard_drive': 0xf80e,
}
ICON_FACE = sk.Typeface.MakeFromFile(str(BRAND / 'MaterialSymbolsRounded.ttf'))


def theme(t):
    color = PINE
    for at, rgb in [(79.89, 0x0965C5), (80.59, 0x5752C9), (81.28, 0xA9610E),
                    (81.98, 0xA05137), (82.68, 0x315C4A)]:
        color = tint(color, rgb, smooth(t, at-.02, at+.16))
    return color


def backdrop(c, t, view):
    c.clear(rgba(PAPER))
    if PAIR_IN <= t < WALL_IN:
        roundbox(c, 776, 184, 997, 712, 356, ink(0xE1F6EA))
        return
    # Keep the shape still when the phone is moving. On macro shots only white is visible.
    alpha = 1 - smooth(view.size, 470, 698)
    if alpha <= 0:
        return
    if t < WALL_IN:
        base = tint(0xCEF5E0, 0xE4E1FC, smooth(t, 3.34, 4.13))
        base = tint(base, 0xD2F5DF, smooth(t, 17, 18))
        cookie(c, view.x, 540, 422, base, 13, 10, .047, alpha)
    elif t < 61:
        base = tint(0xD6F8E7, 0xFFE5D4, smooth(t, 53.52, 54.25))
        cookie(c, view.x, 532, 436, base, 8, 8, .048, alpha)
    else:
        base = tint(0xE3EDFF, 0xD2F5DF, smooth(t, 67.15, 67.94))
        cookie(c, view.x, 540, 425, base, 18, 10, .049, alpha)


@lru_cache(maxsize=24)
def glyph(name):
    f = sk.Font(ICON_FACE, 100)
    code = f.unicharToGlyph(SYMBOLS[name])
    if not code:
        raise ValueError(f'Missing symbol {name}')
    return f.getPath(code)


def symbol(c, name, x, y, size, rgb, age, alpha):
    u = arrive(age, .065, .47)
    if u == 0:
        return
    c.save()
    c.translate(x, y)
    scale = size * (.84 + .16*u) / 128
    c.scale(scale, scale)
    bg = tint(PAPER, rgb, .16)
    if rgb == PINE:
        bg = 0xC5F4DB
    elif rgb == IRIS:
        bg = 0xE0DDFF
    elif rgb == RUST:
        bg = 0xFFDEC4
    opacity = u * alpha
    if name in ('auto_awesome', 'check', 'palette', 'wallet'):
        cookie(c, 0, 0, 70, bg, 6, 9, .048, opacity)
    elif name in ('photo_library', 'image_search', 'grid_view', 'calendar_month', 'hard_drive'):
        roundbox(c, -63, -63, 126, 126, 42, ink(bg, opacity))
    else:
        c.drawCircle(0, 0, 64, ink(bg, opacity))
    path = glyph(name)
    bounds = path.computeTightBounds()
    c.scale(.83, .83)
    c.translate(-bounds.centerX(), -bounds.centerY())
    c.drawPath(path, ink(rgb, opacity))
    c.restore()


def logotype(c, age, alpha):
    mark(c, 232, 465, 129, age+.15, alpha)
    label(c, '物志', 318, 463, 129, INK, weight=754, age=age+.11, rise=.17, alpha=alpha)
    label(c, 'Thingory', 598, 478, 76, PINE, weight=625, spacing=-.010,
          age=age+.015, stagger=.013, rise=.20, alpha=alpha)
    label(c, '你的物品账本', 175, 616, 59, MUTED, weight=530, spacing=.011, age=age-.22,
          stagger=.022, rise=.26, alpha=alpha)


def captions(c, t):
    i = bisect_right(TIMES, t)-1
    if i < 0:
        logotype(c, t+.17, 1-smooth(t, 3.08, TIMES[0]))
        return
    if i >= len(CUES):
        return
    start, action, detail, icon, rgb = CUES[i]
    if icon == 'palette':
        rgb = theme(t)
    age = t-start
    alpha = 1 - smooth(t, TIMES[i+1]-.25, TIMES[i+1])
    x = 1104 if WALL_IN <= t < 61 else 191
    if PAIR_IN <= t < WALL_IN:
        x = 140
    size = 114 if len(action) < 6 else 90
    y = 459
    label(c, action, x, y, size, INK, weight=664, spacing=-.028,
          alpha=alpha, age=age, stagger=.014, rise=.22)
    end = x + width(action, size, 664, -.028)
    symbol(c, icon, end+size*.78, y+1, size*.99, rgb, age, alpha)
    label(c, detail, x-3, 618, 125, rgb, weight=710, spacing=-.030,
          alpha=alpha, age=age-.076, stagger=.016, rise=.23)


def endcard(c, t):
    start = ENDCARD
    if t < start - .39:
        return
    if t < start:
        c.drawColor(rgba(PAPER, smooth(t, start-.39, start)))
        return
    age = t-start
    c.clear(rgba(PAPER))
    mark(c, 960, 368, 187, age+.06)
    label(c, '物志', 905, 594, 119, INK, weight=755, align='right', age=age-.23, rise=.24)
    label(c, 'Thingory', 943, 605, 79, PINE, weight=630, spacing=-.010,
          age=age-.32, stagger=.014, rise=.23)
    label(c, '本地优先的个人物品账本', 960, 742, 45, MUTED, weight=515,
          spacing=.022, align='center', age=age-.61, stagger=.016, rise=.27)
