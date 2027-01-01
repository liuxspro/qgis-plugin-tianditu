# pylint: disable=c-extension-no-member,no-name-in-module
"""对比不同 TIME_BLEND 的时间轴横坐标排布。

用法：
    uv run python preview/time_blend.py
输出：
    preview/blend_jiangsu.png（江苏真实数据）
    preview/blend_dense.png（模拟山东那种越往后越密的档期）
"""

import datetime
import random

from common import HERE, load_timeline_modules, make_app
from PyQt6 import QtWidgets
from PyQt6.QtCore import QDate

BLENDS = (1.0, 0.6, 0.4)


def dense_dates():
    """模拟山东那种 2006-2026、越往后越密的档期"""
    random.seed(7)
    items = []
    day = datetime.date(2006, 3, 1)
    end = datetime.date(2026, 6, 1)
    while day < end:
        items.append({"date": QDate(day.year, day.month, 1), "name": "影像"})
        if day.year < 2012:
            months = random.choice([8, 10, 14])
        elif day.year < 2019:
            months = random.choice([2, 3, 5])
        else:
            months = random.choice([1, 1, 2])
        month = day.month - 1 + months
        day = datetime.date(day.year + month // 12, month % 12 + 1, 1)
    return items


def render(bar_cls, items, path, title, width=1000):
    container = QtWidgets.QWidget()
    container.setAutoFillBackground(True)
    layout = QtWidgets.QVBoxLayout(container)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(0)
    for blend in BLENDS:
        layout.addWidget(
            QtWidgets.QLabel(f"{title} · 混合系数 {blend:.1f}（{len(items)} 档）")
        )
        timeline_bar = bar_cls()
        timeline_bar.TIME_BLEND = blend
        timeline_bar.set_dates(items)
        timeline_bar.set_current_index(len(items) - 1)
        layout.addWidget(timeline_bar)
        layout.addSpacing(4)
    container.resize(width, (bar_cls.HEIGHT + 24) * len(BLENDS) + 24)
    container.show()
    QtWidgets.QApplication.processEvents()
    container.grab().save(str(path))
    container.close()
    print("输出", path)


def main():
    make_app()
    sources, bar_cls = load_timeline_modules()
    render(
        bar_cls,
        sources.build_source("江苏").items(),
        HERE / "blend_jiangsu.png",
        "江苏固定档期",
    )
    render(bar_cls, dense_dates(), HERE / "blend_dense.png", "山东式动态档期")


if __name__ == "__main__":
    main()
