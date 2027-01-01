from qgis.PyQt.QtWidgets import QAction, QMenu

from ..icons import icons
from .dock import TimelineDock, open_timeline_dock
from .sources import PROVINCES


class TimelineAction(QAction):
    """工具栏入口：下拉选择省份，打开画布底部的历史影像时间轴"""

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        # 图标后期再定，先用地图图标占位
        self.setIcon(icons["map"])
        self.setText("历史影像时间轴")

        menu = QMenu(parent)
        for province in PROVINCES:
            action = menu.addAction(province)
            action.triggered.connect(
                lambda checked=False, p=province: self.open_timeline(p)
            )
        self.setMenu(menu)

    def open_timeline(self, province):
        open_timeline_dock(self.iface, province)

    def unload(self):
        dock = self.iface.mainWindow().findChild(TimelineDock)
        if dock is None:
            return
        dock.close()
        self.iface.removeDockWidget(dock)
        dock.setParent(None)
        dock.deleteLater()
