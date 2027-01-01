from qgis.PyQt.QtWidgets import QAction, QMenu

from ..icons import icons
from .dock import close_timeline_dock, open_timeline_dock
from .sources import available_provinces


class TimelineAction(QAction):
    """工具栏入口：下拉选择省份，打开画布底部的历史影像时间轴"""

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setIcon(icons["timeline"])
        self.setText("历史影像时间轴")

        menu = QMenu(parent)
        for province in available_provinces():
            action = menu.addAction(icons["map"], province)
            action.triggered.connect(
                lambda checked=False, p=province: self.open_timeline(p)
            )
        self.setMenu(menu)

    def open_timeline(self, province):
        open_timeline_dock(self.iface, province)

    def unload(self):
        close_timeline_dock(self.iface)
