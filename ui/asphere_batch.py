"""Export selected prescriptions with independent radial ranges and air sides."""

import csv
import io
import math
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from PySide6.QtCore import Qt, QBuffer, QIODevice
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QCheckBox,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QLineEdit,
    QComboBox,
    QHeaderView,
    QMessageBox,
    QProgressDialog,
    QVBoxLayout,
)
from core.asphere import fit, MODES, WEIGHTS
from core.zemax_paste import prescription, surface_choices
from ui.editor import label
from ui.asphere_export import double_chart
from ui.asphere_layout import SectionView


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream).writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def png(image):
    stream = QBuffer()
    stream.open(QIODevice.WriteOnly)
    if not image.save(stream, "PNG"):
        raise OSError("图片编码失败")
    return bytes(stream.data())


def compute_one(text, mode, side, weight, step, a=0.0, b=None):
    _, surface = prescription(text)
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        f = fit(
            surface,
            a=a,
            b=b,
            mode=mode,
            side=side,
            weighted=weight == 0 or (weight == 2 and mode == 2),
        )
        stats, slopes, depth = f.summary(reference=weight == 2)
        if step is None:
            r = np.linspace(f.a, f.b, 101)
        else:
            if not 0 < step or not math.isfinite(step) or (f.b - f.a) / step > 100000:
                raise ValueError("步长无效或超出十万段")
            r = f.a + np.arange(math.ceil((f.b - f.a) / step)) * step
            r = np.unique(np.r_[f.a, r[r < f.b * (1 - 2e-15)], f.b])
        data = f.rows(r)
    info = [
        surface.R,
        surface.D,
        surface.K,
        *surface.coeff,
        MODES[mode],
        WEIGHTS[weight],
        ("+Z" if side == 1 else "−Z") if mode == 2 else "",
        f.a,
        f.b,
        f.radius,
        f.h * 1000,
        data[-1, 1],
        *(stats[0] or [""] * 5),
        *stats[1],
        *slopes,
        depth if mode == 2 else "",
        f.volume,
    ]
    return f, info, data


def export_zip(
    path, items, mode, side, weight, step=None, images=False, progress=lambda n: True
):
    titles = [
        "序号",
        "来源",
        "状态",
        "R mm",
        "D mm",
        "K",
        *[f"A{i}" for i in range(2, 17, 2)],
        "准则",
        "权重",
        "空气侧",
        "内半径 mm",
        "外半径 mm",
        "最佳拟合球面半径 mm",
        "顶点偏移 µm",
        "外缘矢高 mm",
    ]
    for ref in ["基础偏离", "拟合残差"]:
        titles += [
            ref + key
            for key in ["外缘 µm", "最大绝对值 µm", "位置 mm", "PV µm", "RMS µm"]
        ]
    titles += ["最大斜率差", "RMS斜率差", "去除深度RMS µm", "去除体积 mm³"]
    summary = [titles]
    header = [
        "半径 mm",
        "非球面矢高 mm",
        "共顶点拟合球矢高 mm",
        "共顶点偏离 mm",
        "去除量 mm",
        "斜率",
        "拟合球斜率",
        "斜率差绝对值",
        "基础球面 mm",
        "基础偏离 mm",
        "含偏移拟合球 mm",
        "拟合残差 mm",
    ]
    section = SectionView(None) if images else None
    ok = 0
    try:
        with tempfile.TemporaryDirectory(dir=Path(path).parent) as tmp:
            archive = Path(tmp) / "batch.zip"
            with ZipFile(archive, "w", ZIP_DEFLATED) as z:
                for i, entry in enumerate(items, 1):
                    name, text = entry[:2]
                    a, b, direction = entry[2:] if len(entry) > 2 else (0.0, None, side)
                    if not progress(i - 1):
                        return None
                    prefix = f"{i:03d}"
                    try:
                        f, info, data = compute_one(
                            text, mode, direction, weight, step, a, b
                        )
                    except (ValueError, ArithmeticError, RuntimeError) as exc:
                        summary.append([prefix, name, "失败 · " + str(exc)])
                        continue
                    summary.append(
                        [
                            prefix,
                            name,
                            "成功",
                            *[
                                "" if isinstance(x, float) and math.isnan(x) else x
                                for x in info
                            ],
                        ]
                    )

                    def rows():
                        yield header
                        for row in data:
                            yield [float(v) if np.isfinite(v) else "" for v in row]

                    z.writestr(prefix + "-矢高表.csv", csv_bytes(rows()))
                    if images:
                        section.set_fit(f)
                        z.writestr(prefix + "-侧视图.png", png(section.image()))
                        z.writestr(
                            prefix + "-双图.png",
                            png(double_chart(f, MODES[mode], WEIGHTS[weight])),
                        )
                    ok += 1
                z.writestr("汇总.csv", csv_bytes(summary))
            if not progress(len(items)):
                return None
            archive.replace(path)
    finally:
        if section is not None:
            section.deleteLater()
    return ok


def run_batch(page, *, notify_only=False, preselected=None):
    try:
        options = preselected if preselected is not None else surface_choices(QApplication.clipboard().text())
        raw = page.fields["step"].text().strip()
        step = float(raw) if raw else None
        if step is not None and (not math.isfinite(step) or step <= 0):
            raise ValueError("请输入正的表格步长。")
    except ValueError as exc:
        QMessageBox.warning(page, "批量计算", str(exc))
        return
    options = [(name or f"面 {i}", text) for i, (name, text) in enumerate(options, 1)]
    parsed = []
    for _, text in options:
        try:
            parsed.append((prescription(text)[1].D / 2, ""))
        except (ValueError, ArithmeticError) as exc:
            parsed.append((None, str(exc)))
    if not any(limit is not None for limit, _ in parsed):
        msg = parsed[0][1] if len(parsed) == 1 else "剪贴板中没有有效的偶次非球面处方。"
        QMessageBox.warning(page, "批量计算", msg)
        return
    mode = page.mode.currentIndex()
    side = 2 * page.side.currentIndex() - 1
    weight = page.weights.currentIndex()
    dialog = QDialog(page)
    dialog.setWindowTitle("批量计算与导出")
    dialog.resize(870, 500)
    box = QVBoxLayout(dialog)
    from PySide6.QtWidgets import QHBoxLayout

    opt_row = QHBoxLayout()
    box.addLayout(opt_row)
    opt_row.addWidget(label("拟合准则", "caption"))
    mode_box = QComboBox()
    mode_box.addItems(MODES)
    mode_box.setCurrentIndex(mode)
    opt_row.addWidget(mode_box)
    opt_row.addWidget(label("权重", "caption"))
    weight_box = QComboBox()
    weight_box.addItems(WEIGHTS)
    weight_box.setCurrentIndex(weight)
    opt_row.addWidget(weight_box)
    opt_row.addWidget(label("步长 mm", "caption"))
    step_edit = QLineEdit("" if step is None else f"{step:g}")
    step_edit.setPlaceholderText("自动 100 段")
    step_edit.setFixedWidth(100)
    step_edit.setAlignment(Qt.AlignRight)
    opt_row.addWidget(step_edit)
    opt_row.addStretch()

    hint_lbl = label("", "sub")
    box.addWidget(hint_lbl)
    all_rows = QCheckBox(f"全选（{len(options)} 个候选面）")
    all_rows.setChecked(True)
    box.addWidget(all_rows)
    listing = QTableWidget(len(options), 5)
    t = page.colors
    listing.setStyleSheet(
        f"QTableWidget {{background:{t['surface']};gridline-color:{t['border']};border:1px solid {t['border']}}}"
        f"QHeaderView::section {{background:{t['surface_alt']};color:{t['ink_muted']};border:none;padding:7px}}"
    )
    listing.setHorizontalHeaderLabels(
        ["光学面", "半口径 mm", "内半径 mm", "外半径 mm", "空气侧"]
    )
    listing.verticalHeader().hide()
    listing.verticalHeader().setDefaultSectionSize(42)
    listing.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for col in (1, 2, 3):
        listing.setColumnWidth(col, 115)
    listing.setColumnWidth(4, 130)
    listing.setEditTriggers(QTableWidget.NoEditTriggers)
    box.addWidget(listing)

    def sync_mode_ui(*_):
        m = mode_box.currentIndex()
        listing.setColumnHidden(4, m != 2)
        hint_lbl.setText(
            "外半径留空取各面半口径。"
            + (
                "环带只约束所选区域，中心可能穿透。"
                if m == 2
                else "空气侧仅用于最小去除体积。"
            )
        )

    mode_box.currentIndexChanged.connect(sync_mode_ui)
    sync_mode_ui()

    limits = []
    for i, ((title, text), (limit, err)) in enumerate(zip(options, parsed)):
        item = QTableWidgetItem(title)
        item.setToolTip(title)
        listing.setItem(i, 0, item)
        item.setCheckState(Qt.Checked if limit is not None else Qt.Unchecked)
        if limit is not None:
            value = QTableWidgetItem(f"{limit:.9g}")
            value.setToolTip(repr(limit))
        else:
            value = QTableWidgetItem("处方无效")
            value.setToolTip(err)
        limits.append(limit)
        listing.setItem(i, 1, value)
        for col, placeholder in ((2, "0"), (3, "半口径")):
            edit = QLineEdit()
            edit.setPlaceholderText(placeholder)
            edit.setAlignment(Qt.AlignRight)
            listing.setCellWidget(i, col, edit)
        air = QComboBox()
        air.addItems(["−Z  负向", "+Z  正向"])
        air.setCurrentIndex(int(side == 1))
        listing.setCellWidget(i, 4, air)

    def select_all(on):
        listing.blockSignals(True)
        for i in range(listing.rowCount()):
            listing.item(i, 0).setCheckState(Qt.Checked if on else Qt.Unchecked)
        listing.blockSignals(False)
        update_selection()

    def update_selection():
        n = sum(
            listing.item(i, 0).checkState() == Qt.Checked
            for i in range(listing.rowCount())
        )
        all_rows.setChecked(n == len(options))
        all_rows.setText(f"全选（已选 {n} / {len(options)} 面）")
        buttons.button(QDialogButtonBox.Ok).setEnabled(n > 0)

    all_rows.clicked.connect(select_all)
    images = QCheckBox("同时导出各面的双图和自动倍率侧视图 PNG")
    box.addWidget(images)
    box.addWidget(
        label("ZIP 包含汇总和逐面矢高表。失败原因记入汇总，当前处方保持不变。", "sub")
    )
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    listing.itemChanged.connect(update_selection)
    update_selection()
    buttons.button(QDialogButtonBox.Ok).setText("计算并导出 ZIP")
    buttons.button(QDialogButtonBox.Cancel).setText("取消")

    def collect():
        raw_step = step_edit.text().strip()
        try:
            chosen_step = float(raw_step) if raw_step else None
            if chosen_step is not None and (not math.isfinite(chosen_step) or chosen_step <= 0):
                raise ValueError
        except ValueError:
            QMessageBox.warning(dialog, "步长无效", "请输入正的表格步长或留空自动。")
            return None
        items = []
        for i, pair in enumerate(options):
            if listing.item(i, 0).checkState() != Qt.Checked:
                continue
            try:
                a = float(listing.cellWidget(i, 2).text().strip() or "0")
                raw_b = listing.cellWidget(i, 3).text().strip()
                b = float(raw_b) if raw_b else limits[i]
                if limits[i] is not None and not 0 <= a < b <= limits[i]:
                    raise ValueError
            except ValueError:
                listing.scrollToItem(listing.item(i, 0))
                listing.cellWidget(i, 2).setFocus()
                QMessageBox.warning(
                    dialog,
                    "环带范围无效",
                    f"{pair[0]}\n请填写毫米数值，满足 0 ≤ 内半径 < 外半径 ≤ 半口径。",
                )
                return None
            items.append((*pair, a, b, 2 * listing.cellWidget(i, 4).currentIndex() - 1))
        return items, chosen_step

    chosen_pack = []

    def accept():
        res = collect()
        if res:
            chosen_pack.append(res)
            dialog.accept()

    buttons.accepted.connect(accept)
    buttons.rejected.connect(dialog.reject)
    box.addWidget(buttons)
    if not dialog.exec():
        dialog.deleteLater()
        return
    mode = mode_box.currentIndex()
    weight = weight_box.currentIndex()
    include_images = images.isChecked()
    dialog.deleteLater()
    if not chosen_pack:
        return
    items, step = chosen_pack[0]
    if not items:
        return
    path, _ = QFileDialog.getSaveFileName(
        page, "批量导出", "非球面批量计算.zip", "ZIP (*.zip)"
    )
    if not path:
        return
    if not path.lower().endswith(".zip"):
        path += ".zip"
    bar = QProgressDialog("正在计算", "取消", 0, len(items), page)
    bar.setWindowModality(Qt.WindowModal)
    bar.setAutoReset(False)
    bar.setMinimumDuration(0)

    def progress(n):
        bar.setValue(n)
        return not bar.wasCanceled()

    try:
        count = export_zip(
            path, items, mode, side, weight, step, include_images, progress
        )
    except OSError as exc:
        QMessageBox.warning(page, "导出失败", str(exc))
        return
    finally:
        bar.close()
        bar.deleteLater()
    if count is not None:
        msg = f"成功 {count} 面，失败 {len(items) - count} 面。详见汇总.csv：{path}"
        if notify_only and hasattr(page, "owner") and hasattr(page.owner, "_notify"):
            page.owner._notify(msg)
        else:
            QMessageBox.information(
                page,
                "批量计算完成",
                f"成功 {count} 面，失败 {len(items) - count} 面。详见汇总.csv。\n{path}",
            )
