import json

from qgis.core import QgsNetworkAccessManager, QgsProject
from qgis.PyQt import QtWidgets
from qgis.PyQt.QtCore import QTimer

from ...compat import BottomDockWidgetArea, NoError, Ui_TimelineDock
from ...qgis_utils import create_raster_layer
from ...utils import make_request
from .sources import build_source
from .timeline_bar import TimelineBar

REFRESH_DELAY_MS = 800

# Python 子类的 QWidget 如果被 GC，对应的 Qt 对象也会被销毁，这里保存强引用
_DOCKS = {}


class TimelineDock(QtWidgets.QDockWidget, Ui_TimelineDock):
    """历史影像时间轴，数据源按省份切换（动态查询 / 固定档期）"""

    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self.source = None
        self._reply = None
        self._last_key = None
        self._layer = None

        self.setupUi(self)
        self.timeline_bar = TimelineBar()
        self.verticalLayout_timeline.addWidget(self.timeline_bar)
        self.label_timeline_current.setStyleSheet(
            f"color: {TimelineBar.ACCENT_COLOR.name()};"
        )

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(REFRESH_DELAY_MS)
        self._timer.timeout.connect(self.refresh)

        self.timeline_bar.dateChanged.connect(self._apply_item)
        self.pushButton_prev.clicked.connect(self._step_prev)
        self.pushButton_next.clicked.connect(self._step_next)
        iface.mapCanvas().extentsChanged.connect(self._schedule_refresh)
        self.visibilityChanged.connect(self._on_visibility_changed)
        self._update_step_buttons()

    # ---------- 数据源 ----------

    def set_source(self, source):
        self.source = source
        self.setWindowTitle(f"历史影像时间轴 - {source.title}")
        self._reply = None
        self._last_key = None
        self.timeline_bar.clear()
        self._apply_item(None)
        if source.dynamic:
            self.refresh(force=True)
        else:
            self._load_static()

    def _load_static(self):
        items = self.source.items()
        self.timeline_bar.set_dates(items)
        if items:
            self.set_status(self.source.status(len(items)))
        else:
            self.set_status("该省份没有可解析的固定档期")
        self._apply_item(self.timeline_bar.current_item())

    # ---------- 查询调度（仅动态源） ----------

    def _on_visibility_changed(self, visible):
        if visible:
            self.refresh()
        else:
            self._timer.stop()

    def _schedule_refresh(self):
        if self.source is not None and self.source.dynamic and self.isVisible():
            self._timer.start()

    def refresh(self, force=False):
        if self.source is None or not self.source.dynamic:
            return
        key, url_or_message = self.source.prepare(self.iface)
        if key is None:
            self.set_status(url_or_message)
            self.timeline_bar.clear()
            self._apply_item(None)
            self._last_key = None
            return
        if not force and key == self._last_key:
            return

        self._last_key = key
        self.set_status("正在查询历史影像…")
        reply = QgsNetworkAccessManager.instance().get(make_request(url_or_message))
        self._reply = reply
        reply.finished.connect(self._on_reply_finished)

    def _on_reply_finished(self):
        reply = self.sender()
        if reply is not self._reply:
            reply.deleteLater()
            return
        self._reply = None

        if reply.error() != NoError:
            self.set_status(f"查询失败：{reply.errorString()}")
            reply.deleteLater()
            return

        try:
            data = json.loads(str(reply.readAll(), "utf-8", "ignore"))
        except json.decoder.JSONDecodeError:
            data = None
        reply.deleteLater()

        if self._last_key is None:
            return
        items, status = self.source.parse(data, self._last_key)
        self.timeline_bar.set_dates(items)
        self.set_status(status)
        self._apply_item(self.timeline_bar.current_item())

    # ---------- 档期与图层 ----------

    def _apply_item(self, item):
        self._update_step_buttons()
        if not item or self.source is None:
            self.label_timeline_current.clear()
            return
        self.label_timeline_current.setText(f"当前：{self.source.describe(item)}")
        self._show_layer(item)

    def _step_prev(self):
        self.timeline_bar.step(-1)

    def _step_next(self):
        self.timeline_bar.step(1)

    def _update_step_buttons(self):
        index = self.timeline_bar.current_index()
        count = self.timeline_bar.count()
        self.pushButton_prev.setEnabled(index > 0)
        self.pushButton_next.setEnabled(0 <= index < count - 1)

    def _show_layer(self, item):
        """只保留一个影像图层，切换档期时替换它，避免图层树越堆越多"""
        uri = self.source.layer_uri(item)
        if not uri:
            return

        old_layer = self._layer
        if old_layer is not None:
            try:
                if old_layer.source() == uri:
                    _set_layer_visible(old_layer)
                    return
            except RuntimeError:  # 用户已在图层树中删除该图层
                self._layer = None
                old_layer = None

        layer = create_raster_layer(uri, self.source.layer_name(item))
        if layer is None:
            self.set_status("图层加载失败，请检查网络连接或图层配置")
            return
        if old_layer is not None:
            QgsProject.instance().removeMapLayer(old_layer.id())
        QgsProject.instance().addMapLayer(layer)
        self._layer = layer

    def set_status(self, text):
        self.label_timeline_status.setText(text)

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)


def open_timeline_dock(iface, province):
    """打开（或复用）底部时间轴 dock 并切到指定省份"""
    dock = _DOCKS.get("current")
    if dock is None:
        dock = iface.mainWindow().findChild(TimelineDock)
    if dock is None:
        dock = TimelineDock(iface)
        iface.addDockWidget(BottomDockWidgetArea, dock)
    _DOCKS["current"] = dock
    dock.set_source(build_source(province))
    dock.show()
    dock.raise_()
    return dock


def refresh_timeline_dock(iface):
    dock = _DOCKS.get("current")
    if dock is None:
        dock = iface.mainWindow().findChild(TimelineDock)
    if dock is not None and dock.isVisible():
        dock.refresh(force=True)


def close_timeline_dock(iface):
    dock = _DOCKS.pop("current", None)
    if dock is None:
        dock = iface.mainWindow().findChild(TimelineDock)
    if dock is None:
        return
    dock.close()
    iface.removeDockWidget(dock)
    dock.setParent(None)
    dock.deleteLater()


def _set_layer_visible(layer):
    """setItemVisibilityChecked 在 QgsLayerTreeNode 上，而不是 QgsMapLayer 上"""
    node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
    if node is not None:
        node.setItemVisibilityChecked(True)
