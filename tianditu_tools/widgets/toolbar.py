from qgis.PyQt.QtWidgets import QToolBar

from ..utils import PluginConfig
from .AddMap import AddMapBtn
from .AddMap.sd import SdDock
from .icons import icons
from .Search import SearchAction
from .Setting import SettingAction
from .Timeline import TimelineAction


class TiandituToolbar(QToolBar):
    def __init__(self, iface, parent=None) -> None:
        super().__init__("Tianditu Tools 工具栏", parent)
        self.iface = iface
        self.icons = icons
        self.conf = PluginConfig()
        self.setObjectName("TiandituToolBar")
        self.setToolTip("天地图 Tools 工具栏")
        self.add_button = None

        self.init_config()
        self.setup_action()

    def setup_action(self):
        self.add_button = AddMapBtn(iface=self.iface, parent=self)
        self.addWidget(self.add_button)
        # 添加 Action
        action_setting = SettingAction(toolbar=self, parent=self)
        action_search = SearchAction(iface=self.iface, parent=self)
        action_timeline = TimelineAction(iface=self.iface, parent=self)
        # action_fitzoom = FitZoomAction(iface=self.iface, parent=self)

        self.addAction(action_setting)
        self.addAction(action_search)
        self.addAction(action_timeline)

    def init_config(self):
        self.conf.init_config()

    def remove_dock(self):
        for action in self.actions():
            if hasattr(action, "unload"):
                action.unload()
        self.remove_plugin_docks()

    def remove_plugin_docks(self):
        """移除由主窗口托管的插件 DockWidget（如「天地图·山东」）"""
        main_window = self.iface.mainWindow()
        for dock in main_window.findChildren(SdDock):
            dock.close()
            dock.setParent(None)
            self.iface.removeDockWidget(dock)
            dock.deleteLater()

    def refresh_add_map_menu(self):
        """地图源开关变化后刷新「添加地图」菜单"""
        if self.add_button is not None:
            self.add_button.refresh_menu()
