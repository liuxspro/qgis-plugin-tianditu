# AGENTS.md

面向在本仓库工作的编码代理的项目说明。写代码前先读本文件，尤其是「通用坑」和「历史影像时间轴」两节。

## 项目概览

`TianDiTu Tools` 是一个 QGIS 插件（包名 `tianditu_tools`），要求 Python 3.12+，同时兼容 **QGIS 3（Qt5）与 QGIS 4（Qt6）**。

主要功能：

- 添加天地图底图（矢量 / 影像 / 地形 / 山体阴影）、EPSG:4490 图层、第三方在线地图
- 省级节点历史影像（山东为动态查询，其余省份为固定档期）
- 地名搜索 / 地理编码 / 逆地理编码（天地图 Web 服务 API）
- 设置面板（多 Key 管理、服务节点、地图源管理）
- 历史影像时间轴（底部 dock，见下文）

入口：`tianditu_tools/__init__.py` 的 `classFactory` → `plugin.py` 的 `TianDiTu`，挂载 `widgets/toolbar.py` 的 `TiandituToolbar` 并注册 Locator Filter。

## 目录结构

```
tianditu_tools/
  plugin.py         插件生命周期（initGui / unload）
  compat.py         Qt5 / Qt6 差异集中处：Ui_* 导入、枚举、exec_dialog
  qgis_utils.py     通用 QGIS 工具（图层创建、消息栏、画布中心/层级）
  utils.py          PluginConfig（QgsSettings）、URL 构造、常量
  locator/          地名搜索的 Locator Filter
  widgets/
    toolbar.py      插件专属工具栏
    icons.py        图标表（SVG 在 images/）
    AddMap/         底图菜单、山东面板（sd.py）、Token 对话框
    Timeline/       历史影像时间轴（见下文）
    Search/ Setting/ MapManager/ FitZoom/
  ui/               Qt Designer 的 .ui 与生成的 .py（Qt5 与 Qt6 各一份）
  maps/             tianditu_province.json（省级图层）、extra.json
  images/           SVG 图标
scripts/            update_ui.py / pack.py / version.py / get_maps.py / scan.py
justfile            主要命令入口
```

## 常用命令

```sh
just build        # 用 pyuic5 / pyuic6 重新生成所有 ui/*.py，并跑 scripts/update_ui.py
just lint         # pylint（排除 tianditu_tools/ui/）
just scan         # 本地复现 plugins.qgis.org 的安全扫描
just pack         # 打包正式 zip（依赖 build）
just pack-dev     # 打包开发版 zip（依赖 build）
just bump X.Y.Z   # 同步 pyproject.toml / metadata.txt / uv.lock 版本号
just version-check
```

`uv run …` 使用仓库的 `.venv`；环境里同时装了 PyQt5 与 PyQt6，`pyuic5` / `pyuic6` 分别对应两个 Qt 版本。

## 通用约定

### UI 文件

- `.ui` 是源文件，`ui/*.py` 是**提交进仓库的生成物**（`xxx.py` 给 Qt6，`xxx_5.py` 给 Qt5）。
- 改 `.ui` 后必须 `just build`（至少用 `pyuic5`/`pyuic6` 各生成一次 + 跑 `scripts/update_ui.py`），并把生成文件一起提交。
- **不要手改 `ui/*.py`**。
- **`.ui` 里的枚举必须用 Qt5 非作用域写法**：`Qt::Horizontal`、`QListView::Adjust`、`QAbstractItemView::SelectRows`。
  Qt Designer 6 保存文件时会把它改写成作用域形式（`QListView::ResizeMode::Adjust`），而 pyuic5 5.15 解析不了，会原样吐出 `QtCore.Qt.QListView::ResizeMode::Adjust` 这种**语法错误的 Python**，Qt5 下插件直接导入失败。
  使用 Designer 编辑后自查：
  ```sh
  grep -rn "<enum>" tianditu_tools/ui/*.ui | grep -v "Qt::"
  ```
  出现 `::…::…` 就说明被改坏了。
- 新控件若要跑在 Qt5/Qt6 上，都要在 `compat.py` 里补 `Ui_*` 导入与所需枚举，别在 widget 里写版本判断。

### 代码风格

- `just lint` 必须满分（pylint 10.00/10），`.pylintrc` 已关闭少数规则。
- pylint 默认限制实例属性数（`R0902`，7 个），超了就想想能不能用属性（`@property`）或把状态拆到数据源对象里，别急着加 disable。
- 注释、文档字符串、界面文案统一用中文；提交信息用英文祈使句，主题行尽量 ≤ 50 字符，正文按 72 列换行。

### QGIS / PyQt 通用坑（都踩过）

1. **Python 子类的 QObject 必须保留强引用**。PyQt 中 Python 继承的 `QWidget`/`QObject` 一旦被 GC，对应 C++ 对象会被一起销毁（即使已经 `setParent`）。打开 dock/对话框的函数如果只返回不保存，控件会"闪一下就消失"。现有解法见 `Timeline/dock.py` 的 `_DOCKS`。
2. `QgsMapCanvas` 的画布范围变化信号是 **`extentsChanged`**（复数），不是 `extentChanged`。
3. 收发网络请求两套 API 取数据的方式不同：
   - 同步 `QgsNetworkAccessManager.instance().blockingGet(req)` 返回 `QgsNetworkReplyContent` → `.content().data()`
   - 异步 `.get(req)` 返回 `QNetworkReply` → 只能 `readAll()`（且必须在 `deleteLater()` 之前读）
   - 推荐写法：`json.loads(str(reply.readAll(), "utf-8", "ignore"))`
4. `setItemVisibilityChecked()` 在 **`QgsLayerTreeNode`** 上（`QgsProject.instance().layerTreeRoot().findLayer(layer.id())`），`QgsMapLayer` 没有这个方法。
5. 配置读写统一走 `utils.PluginConfig`（`QgsSettings` 前缀 `tianditu-tools/`）。山东 Token 存在 `Other/sd_tk`。
6. 用户可能在图层树里删掉我们创建的图层，对缓存的图层对象操作前要留意 `RuntimeError`。

## 历史影像时间轴（Timeline）

### 功能

- 工具栏第 4 个按钮 `历史影像时间轴`（`action.py`，图标 `images/timeline.svg`），点击弹出省份菜单，选择后打开/复用**画布底部**的 dock。
- 山东面板里的「时间轴」按钮是同一个 dock 的快捷方式（固定打开山东）。
- dock 内容：时间轴控件 + 状态行（左）+ 「◀ 当前档期 ▶」（右）。
- 时间轴交互：圆点按档期分布、年份标签自动抽稀、当前档期实心大圆点 + 主色加粗标签、鼠标悬停 tooltip、点击圆点切换、键盘 `←/→/Home/End`、`<` / `>` 上一期/下一期（到头自动禁用）。
- 切档期始终**只保留一个影像图层**：旧图层 `removeMapLayer`，新图层 `addMapLayer`（不放进图层组，直接顶层）。同一档期重复选中时只确保可见，不重建。

### 两种数据源

|              | 山东 `SdDynamicSource`                                                                                        | 其他省 `StaticSource`                                                       |
| ------------ | ------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `dynamic`    | `True`                                                                                                        | `False`                                                                     |
| 档期来源     | `imgmeta?wktpoint=POINT(lon lat)&level=N&tk=…` 按画布中心 + 层级查询                                          | `maps/tianditu_province.json` 里 `天地图-<省>` 的条目，从**图层名**解析日期 |
| 档期数量     | 随位置/层级变化（可达上百档）                                                                                 | 固定（江苏 24、浙江 23 …）                                                  |
| 触发         | dock 可见 + 画布 `extentsChanged` → 800ms 防抖                                                                | 只有 `set_source` 时加载一次                                                |
| Token        | 需要 `Other/sd_tk`                                                                                            | 不需要                                                                      |
| 图层 uri     | `get_sd_his_uri(tk, mapid, el)`（走 `wmts.liuxs.pro` 的 capabilities 生成服务，矩阵集 `CGCS2000QuadF3T{el}`） | json 里现成的 uri                                                           |
| 状态行       | `画布中心 119.4506, 36.9449 · 15 级 · 98 档影像`                                                              | `固定档期 24 档，点击圆点切换`                                              |
| 当前档期文案 | `2013-04 · 0.5 m`                                                                                             | 图层原名，如 `江苏 2024年4季度 影像地图`                                    |

数据源需要实现的成员（`dock.py` 按这些调用）：

| 成员                                                      | 说明                                                                                  |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `dynamic`                                                 | 是否需要在画布变化时查询                                                              |
| `title`                                                   | 省份名，拼进 dock 标题 `历史影像时间轴 - 江苏`                                        |
| `items()`                                                 | 静态源返回档期 dict 列表；动态源返回 `[]`                                             |
| `prepare(iface)`                                          | 仅动态源：返回 `(key, url)`；无法查询时返回 `(None, 提示文案)`（无 Token、层级 > 18） |
| `parse(data, key)`                                        | 仅动态源：返回 `(items, 状态文案)`                                                    |
| `layer_uri(item)` / `layer_name(item)` / `describe(item)` | 图层 uri、图层名、当前档期文案                                                        |
| `status(count)`                                           | 仅静态源：状态行文案                                                                  |

### 文件与职责

| 文件                               | 职责                                                                                                                                                                                                                           |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `widgets/Timeline/timeline_bar.py` | `TimelineBar(QWidget)`，纯 `QPainter` 自绘，只依赖 PyQt（枚举走 `compat`，不依赖 `qgis.core`，可单独渲染预览）。`set_dates(items)` / `step(±1)` / `current_index()` / `current_item()` / `clear()`，信号 `dateChanged(object)` |
| `widgets/Timeline/sources.py`      | `available_provinces()`、`build_source(province)`、`StaticSource`、`SdDynamicSource`、`parse_province_date()`、`get_sd_his_uri()`                                                                                              |
| `widgets/Timeline/dock.py`         | `TimelineDock`（UI + 调度 + 图层替换）、`open_timeline_dock(iface, province)`、`refresh_timeline_dock(iface)`、`close_timeline_dock(iface)`，以及 `_DOCKS` 强引用                                                              |
| `widgets/Timeline/action.py`       | `TimelineAction(QAction)`：工具栏按钮 + 省份菜单 + `unload()` 清理                                                                                                                                                             |
| `ui/timeline_dock.ui`              | dock 布局；`verticalLayout_timeline`、`widget_timeline`、`label_timeline_status`、`label_timeline_current`、`pushButton_prev`、`pushButton_next` 被代码引用，改名要同步                                                        |

### 关键实现细节

- **`TimelineBar` 输入**：`set_dates(items)` 接受 `QDate` / `datetime.date` / `"201304"`、`"2013-04"` 等字符串，或带 `date|st`、`name`、`reso` 的 dict（dict 会原样通过信号回传）。`imgmeta` 的 `st` 是**整数**，`_to_qdate` 里已兼容。
- **重新 `set_dates` 时保持选中**：同日期优先保留，否则选"最近且不晚于原选中"的档期；首次加载默认选最新一档。
- **非线性横坐标**（`TIME_BLEND`，默认 `0.5`）：
  `ratio = TIME_BLEND * (距最早档期天数/总天数) + (1-TIME_BLEND) * (序号/(档期数-1))`。
  取 1 = 纯日期比例（久远稀疏、近年扎堆）；取 0 = 每档等距。默认 0.5 兼顾年代感与可点击性。
  **横坐标距离不代表真实时间间隔**，这是有意为之。
- **防抖与去重**：`REFRESH_DELAY_MS = 800`，`extentsChanged` → 启动单次定时器；`_last_key = (lon 4 位小数, lat 4 位小数, level)` 相同则跳过；`refresh(force=True)` 可强制。
- **异步请求**：`QgsNetworkAccessManager.instance().get(...)`，用 `self._reply` 引用比较丢弃过期响应；`set_source` 里把 `_reply` / `_last_key` 置空可作废旧请求。
- **图层替换**：`create_raster_layer(uri, name)` → 若旧图层存在且 `old_layer.source() == uri` 则只调用 `_set_layer_visible`；否则建新层、`removeMapLayer(old.id())`、`addMapLayer(new)`。用户删掉图层会在 `source()` 上抛 `RuntimeError`，已兜住并重建。
- **省份列表是动态生成的**：`available_provinces()` = `山东` + json 里至少能解析出 1 个档期的省。不要在别处硬编码省份列表。

### 日期解析规则（`parse_province_date`）

按顺序匹配图层名，**解析不出返回 `None`，该条目被跳过**：

| 写法                                          | 定位到      | 示例                                                          |
| --------------------------------------------- | ----------- | ------------------------------------------------------------- |
| `YYYY年M-N月`                                 | 该年 M 月   | `江苏 2024年1-4月 影像地图` → 2024-01                         |
| `YYYY年(第)Q季度`，Q 支持 `1-4` 和 `一二三四` | 季度首月    | `江苏 2024年4季度` → 2024-10；`湖南 2021年第一季度` → 2021-01 |
| `YYYY-YYYY` / `YYYY_YYYY`                     | 起始年      | `浙江 浙江省1998_2003年遥感影像` → 1998                       |
| `XX年代`                                      | `1900 + XX` | `浙江 60年代影像服务` → 1960                                  |
| 裸 `YYYY`                                     | 该年 1 月   | `江苏 2008 影像地图` → 2008                                   |

另外还有一层过滤：图层名必须包含 `IMAGERY_KEYWORDS`（`影像` / `遥感`）才会进时间轴，地质图、三区三线、基本农田等会被排除。

### 扩展指南：接入新省份 / 新数据源

1. 优先改数据：把条目加到 `maps/tianditu_province.json`（key 形如 `天地图-<省>`，条目含 `name` + 完整 WMTS `uri`）。只要 `name` 含「影像 / 遥感」且能被 `parse_province_date` 解析出日期，`available_provinces()` 会自动把该省加进菜单，无需改代码。
2. 名字写法超出了上表 → 在 `parse_province_date` 里加一条正则（注意顺序：带月份的规则要排在裸年份前面）。
3. 全新的数据源类型（比如另一个省的动态接口）→ 参照 `SdDynamicSource` 实现上表中的成员，再在 `build_source()` 里分派；`TimelineDock` 不需要改。
4. 想让某省不出现在菜单里 → 不用改代码，改 json 或让它的条目解析不出日期即可。

### 注意事项与已知限制

1. **`_DOCKS` 强引用不能删**（见「通用坑」第 1 条）。重写 `open_timeline_dock` 时务必继续保存引用；卸载走 `close_timeline_dock`，它会 stop 定时器、`removeDockWidget`、`deleteLater`。
2. **显示名 vs 轴标签**：当前档期行和 tooltip 用**原始图层名**（用户要求，长期打算统一命名规则）；时间轴上的年份标签与粗体小标签用紧凑日期（`date_str = yyyy-MM`），否则长名字会挤在一起。
3. **档期密集时圆点会重叠**：曾实现过「像素级合并成胶囊」，但用户选择保留逐档圆点。密集时段请用 `◀ ▶` / 键盘逐档切换。
4. **同一天多个档期**（如江苏 `2025年1季度` 与 `2025年1-4月` 都落在 2025-01）：靠 `TIME_BLEND` 的序号分量错开，完全去掉混合会重新重合。
5. **静态省份不需要山东 Token**；动态源无 Token 时状态行提示「未配置 Token，请先在「天地图·山东」面板中设置」，不弹错误。
6. `MAX_QUERY_LEVEL = 18`：超过时提示放大，不清空当前时间轴。
7. **改 `ui/timeline_dock.ui` 后要 `just build`**，并确认 `ui/timeline_dock.py`、`ui/timeline_dock_5.py` 都重新生成且语法正确。
8. 时间轴 dock 没有进图层组，切换档期会删除旧图层 —— 用户如果把该图层手动加到别处，下次切档会被删除，这是预期行为。
9. 动态源每次切档会重建 `QgsRasterLayer`（各触发一次 capabilities 请求）。连续快速翻档时略慢，属于已知取舍；若要优化可考虑 `setDataSource()` 复用图层，但未验证过 WMTS 上的行为。

### 手动验证（QGIS 里）

1. 设置面板填好天地图 Key，工具栏点 `历史影像时间轴` → 菜单应列出 `山东 + 9 个省`（江苏、广东、北京、上海、湖南、河南、浙江、河北、新疆）。
2. 选 **山东**：dock 出现在画布底部，状态行先「正在查询历史影像…」，约 0.8s 后变成「画布中心 … · N 档影像」；平移/缩放后自动刷新。
3. 选 **江苏**（或浙江）：不填山东 Token 也应显示「固定档期 24 档，点击圆点切换」；点圆点或 `◀ ▶` 切换，图层树里始终只有一个时间轴图层。
4. 切换省份：复用同一个 dock，标题随之变成 `历史影像时间轴 - 江苏` 等。
5. 山东面板里的「时间轴」按钮应打开同一个 dock 并选中山东。

### 无 QGIS 时的预览方式

`preview/` 里是现成的预览脚本（只用 PyQt6 渲染，不依赖 QGIS）：把 `qgis.PyQt` 桩成 PyQt6、伪造 `compat` / `utils` / `qgis_utils`，再加载 `timeline_bar.py` / `sources.py` 与 `pyuic6` 生成的 UI，`QWidget.grab().save(...)` 出图。

```sh
uv run python preview/province_timeline.py 浙江   # 打印各省解析覆盖 + 渲染该省时间轴
uv run python preview/time_blend.py                # 对比不同 TIME_BLEND 的坐标排布
```

生成的 `*.png` 与 `preview/ui_timeline_dock.py` 已在 `.gitignore` 忽略，不要提交。
临时脚本可以放在被忽略的 `_*/` 目录里，用完删掉。
