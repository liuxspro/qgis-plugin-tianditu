# pylint: disable=c-extension-no-member,no-name-in-module
"""预览脚本的公共部分：把 qgis 相关依赖桩成 PyQt6，加载 Timeline 模块。

这些脚本不依赖 QGIS，只用 PyQt6 渲染控件并保存截图，方便在没有 QGIS 的环境里
检查时间轴排版。生成的 `*.png` 与 `ui_timeline_dock.py` 已在 `.gitignore` 忽略。
"""

import importlib.util
import subprocess
import sys
import types
from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PKG = ROOT / "tianditu_tools"
UI_SOURCE = PKG / "ui" / "timeline_dock.ui"
UI_WRAPPER = HERE / "ui_timeline_dock.py"

_APPS = []


def _fake_center(_iface):
    return 0.0, 0.0


def _fake_level(_iface):
    return 0


def _install_stubs():
    qgis = types.ModuleType("qgis")
    qgis.__path__ = []
    pyqt = types.ModuleType("qgis.PyQt")
    pyqt.__path__ = []
    pyqt.QtCore = QtCore
    pyqt.QtGui = QtGui
    pyqt.QtWidgets = QtWidgets
    qgis.PyQt = pyqt
    sys.modules.update(
        {
            "qgis": qgis,
            "qgis.PyQt": pyqt,
            "qgis.PyQt.QtCore": QtCore,
            "qgis.PyQt.QtGui": QtGui,
            "qgis.PyQt.QtWidgets": QtWidgets,
        }
    )

    compat = types.ModuleType("tianditu_tools.compat")
    compat.AlignCenter = Qt.AlignmentFlag.AlignCenter
    compat.AlignVCenter = Qt.AlignmentFlag.AlignVCenter
    compat.Antialiasing = QtGui.QPainter.RenderHint.Antialiasing
    compat.KeyHome = Qt.Key.Key_Home
    compat.KeyEnd = Qt.Key.Key_End
    compat.KeyLeft = Qt.Key.Key_Left
    compat.KeyRight = Qt.Key.Key_Right
    compat.LeftButton = Qt.MouseButton.LeftButton
    compat.NoPen = Qt.PenStyle.NoPen
    compat.StrongFocus = Qt.FocusPolicy.StrongFocus

    utils = types.ModuleType("tianditu_tools.utils")
    utils.PluginConfig = object
    utils.PluginDir = PKG

    qgis_utils = types.ModuleType("tianditu_tools.qgis_utils")
    qgis_utils.canvas_center_lonlat = _fake_center
    qgis_utils.canvas_zoom_level = _fake_level

    for name, path in (
        ("tianditu_tools", PKG),
        ("tianditu_tools.widgets", PKG / "widgets"),
        ("tianditu_tools.widgets.Timeline", PKG / "widgets" / "Timeline"),
    ):
        package = types.ModuleType(name)
        package.__path__ = [str(path)]
        sys.modules[name] = package

    sys.modules["tianditu_tools.compat"] = compat
    sys.modules["tianditu_tools.utils"] = utils
    sys.modules["tianditu_tools.qgis_utils"] = qgis_utils


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_timeline_modules():
    """返回 (sources 模块, TimelineBar 类)"""
    _install_stubs()
    bar_module = _load_module(
        "tianditu_tools.widgets.Timeline.timeline_bar",
        PKG / "widgets" / "Timeline" / "timeline_bar.py",
    )
    sources = _load_module(
        "tianditu_tools.widgets.Timeline.sources",
        PKG / "widgets" / "Timeline" / "sources.py",
    )
    return sources, bar_module.TimelineBar


def load_timeline_dock_ui():
    """用 pyuic6 生成 Qt6 版 timeline_dock UI 模块并加载"""
    if not UI_WRAPPER.exists():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyQt6.uic.pyuic",
                str(UI_SOURCE),
                "-o",
                str(UI_WRAPPER),
            ],
            check=True,
        )
    return _load_module("ui_timeline_dock", UI_WRAPPER)


def make_app():
    """创建（或复用）QApplication；必须保留引用，否则会被回收"""
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
        _APPS.append(app)
    app.setStyle("Fusion")
    return app
