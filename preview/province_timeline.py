# pylint: disable=c-extension-no-member,no-name-in-module
"""渲染指定省份的固定档期时间轴，并打印所有省份的解析覆盖情况。

用法：
    uv run python preview/province_timeline.py 浙江
输出：
    preview/浙江_timeline_1580.png
    preview/浙江_timeline_900.png
"""

import json
import sys

from common import HERE, PKG, load_timeline_dock_ui, load_timeline_modules, make_app
from PyQt6 import QtWidgets


def report(sources):
    data = json.loads(
        (PKG / "maps" / "tianditu_province.json").read_text(encoding="utf-8")
    )
    for key, entries in data.items():
        province = key.replace("天地图-", "")
        items = sources.build_source(province).items()
        print(f"{province:<4} 图层 {len(entries):>2} / 影像条目 {len(items):>2}")
    print("菜单顺序:", sources.available_provinces())


def main():
    province = sys.argv[1] if len(sys.argv) > 1 else "江苏"
    make_app()
    sources, bar_cls = load_timeline_modules()
    dock_ui = load_timeline_dock_ui()
    report(sources)

    source = sources.build_source(province)
    items = source.items()
    print(f"\n{province} 档期 {len(items)} 档")
    for item in items:
        print(" ", item["date"].toString("yyyy-MM-dd"), item["name"])

    dock = QtWidgets.QDockWidget()
    ui = dock_ui.Ui_TimelineDock()
    ui.setupUi(dock)
    timeline_bar = bar_cls()
    timeline_bar.set_dates(items)
    timeline_bar.set_current_index(len(items) - 1)
    ui.verticalLayout_timeline.addWidget(timeline_bar)
    ui.label_timeline_current.setStyleSheet("color: #1a73e8;")
    ui.label_timeline_status.setText(source.status(len(items)))
    ui.label_timeline_current.setText(f"当前：{source.describe(timeline_bar.current_item())}")

    for width in (1580, 900):
        dock.resize(width, 86)
        dock.show()
        QtWidgets.QApplication.processEvents()
        path = HERE / f"{province}_timeline_{width}.png"
        dock.grab().save(str(path))
        dock.close()
        print("输出", path)


if __name__ == "__main__":
    main()
