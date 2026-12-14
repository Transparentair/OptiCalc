# OptiCalc v1.2 开发与发布交接提示词（交付 GPT6.3ASTRA）

请作为资深光学工程软件工程师，在工作目录 `c:\DEV\optictoolkits` 中基于 `OptiCalc 1.1` 完成 **P0 + P1 全部光学设计计算能力**、公共预设栏与图解扩展、完整回归与 GUI 测试，并完成 **v1.2 正式构建与发布验证**。

---

## 一、仓库基线与硬性约束（必读）

1. **项目现状**：
   - 工作目录：`c:\DEV\optictoolkits`（非 git 仓库）。
   - 当前版本：`v1.1`（`pytest` 115/115 全部通过，5 档 `QT_SCALE_FACTOR` 自检全部通过，日志在 `docs/tests.txt`）。
   - 模块分层：
     - `core/optics.py`：基础几何光学计算与 `require` / `reciprocal` / `sphere` 等公共函数；
     - `core/units.py`：单位换算倍率表（`L`、`C`、`A`、`S`、`TABLE`）、受限 AST 表达式解析 `parse` 与格式化 `show`；
     - `core/fabrication.py`：球面镜片加工与机械定心；
     - `core/catalog.py`：模块注册表 `REG`、模式合法性检查与 `calculate(key, values, model)`；
     - `ui/editor.py`：通用模块表单编辑器（含锁、单位切换、防抖提交、剪贴板复制）；
     - `ui/main_window.py`：主窗口、左侧导航、悬浮窗 `Mini`、历史与设置页；
     - `visualization/views.py`：`Sketch` 工程示意图与 `Plot` 函数曲线（基于 `pyqtgraph`）；
     - `services/`：持久化（`storage.py`）、剪贴板（`clipboard.py`）、全局快捷键（`hotkey.py`）。

2. **Python 环境红线（极其重要）**：
   - **必须全程使用项目独立虚拟环境 `.venv\Scripts\python.exe`**（Python 3.13.13，已按 `requirements.txt` 固定安装 `PySide6-Essentials==6.8.3`、`numpy==2.2.6`、`scipy==1.15.3`、`pyqtgraph==0.13.7`、`pytest==8.4.2`、`pyinstaller==6.16.0`）。
   - **严禁使用全局 `miniconda3` 的 `python` 执行 PyInstaller 打包**，否则会把无关的 `torch`/`cv2`/`transformers` 等大型依赖卷入 `dist\OptiCalc\_internal`，导致压缩包膨胀至 300+ MB 且隔离自检超时。

3. **向后兼容与架构红线**：
   - **禁止修改或删除任何既有注册键**（`curve`、`angle`、`trig`、`triangle`、`length`、`sag`、`fabrication`、`aperture`、`camera`）及其已有字段键名，确保旧用户的 `settings.json` 与 `history.sqlite` 可无缝恢复。
   - **内部基准单位**：长度统一为 `mm`、曲率与光焦度统一为 `mm⁻¹`、角度统一为 `°`。波长 $\lambda$、艾里斑、焦深、表面 PV、OPD 均直接复用 `core/units.py` 的长度组 `L`（天然支持 `nm`/`μm`/`mm` 切换与表达式输入，无需重复造轮子）。
   - **无穷大 `inf` 键白名单注意事项**：当前 `core/catalog.py:66,75` 与 `ui/editor.py:254` 仅允许 `("R", "R1", "R2")` 输入和输出 `math.inf`。本次新模块中，曲率半径（`Ra`, `Rb`, `Rmin`）、无穷远焦距（`f`, `f1`, `f2`）和平面标准镜 `fts` 可能为 `∞`，请同步统一扩展允许无穷大的键集合（例如在 `Module` 上定义或统一按物理含义扩展到 `("R", "R1", "R2", "Ra", "Rb", "Rmin", "f", "f1", "f2", "BFL", "FFL", "fts")`），并在 `calculate()`、`Editor._edit()`、`Editor._save()`、`Editor.restore()` 中保持一致。
   - **全模式往返铁律**：`tests/test_modes.py` 会自动遍历 `REG` 中每个模块的每种 `model` 与每组 `mode`，用 `seed` 计算出的结果反代回去核对所有输出。因此新增每个模块的每个 `mode` 都必须能唯一确定全部参数（误差 `< 1e-11`），且 `set(seed) == set(modes[0])`。

---

## 二、公共架构升级

1. **新增计算模块文件 `core/design.py`**：
   - 存放 P0 与 P1 的全部纯计算函数（复用 `core.optics.require`、`core.optics.reciprocal`、`core.optics.sphere`），不依赖 Qt。
   - 物理约束不满足时一律通过 `require(...)` 抛出中文 `ValueError`。

2. **通用快捷预设栏（`core/catalog.py` + `ui/editor.py`）**：
   - 在 `Module` 数据类中增加可选字段：
     ```python
     presets: tuple[tuple[str, str, str], ...] = ()
     ```
     每项为 `(target_field_key, button_label, expression_text)`。
   - 在 `ui/editor.py` 中移除原 `if key == "angle":` 硬编码，改为依据 `m.presets` 渲染快捷按钮行；点击按钮时将该预设文本填入 `target_field_key` 并调用 `self._edit(target_field_key, text)`（若目标字段已被锁定则先交由 `_edit` 提示解锁）。
   - 将原 `angle` 模块的 9 个快捷按钮（`0°`~`360°`）迁入 `angle` 的 `presets` 参数，保持原有行为 100% 一致。

3. **导航栏与版本升级（`ui/main_window.py`）**：
   - 在左侧导航栏中，于 `"探测器与视场"` 之后、`"历史记录"` 之前新增分类 **`"像质与公差"`**。
   - 左侧副标题版本号文案从 `"   光学工程工具箱   /   1.1"` 更新为 **`"   光学工程工具箱   /   1.2"`**。
   - 确认导航点击、首页排序、常用收藏、悬浮窗 `Mini` 下拉框均自动适配新增模块。

---

## 三、P0 阶段功能规格（5 个独立模块）

> 将原“双组组合焦距”与“消色差光焦度分配”拆分为 `doublet` 与 `achromat` 两个纯净模块，保证全模式正逆往返无歧义。

### P0-1：`steepness`（陡度与曲率控制边界）
- **分类**：`镜片几何`
- **工程用途**：由口径和加工/镀膜陡度上限直接导出优化约束 $|R|_{\min}$ 与曲率范围 $C \in [-|C|_{\max}, +|C|_{\max}]$，并直接给出干涉仪球面标准镜 $F/\#_{\text{TS}}$ 极限。
- **字段**（`fields`）：
  - `D:口径_D:mm`
  - `r:半口径_r:mm`
  - `u:陡度比_r/|R|:`
  - `theta:边缘法线角_θ:°`
  - `slope:边缘斜率_|z′|:`
  - `fts:标准镜上限_F#TS:`
  - `Rmin:最小半径_|R|min:mm`
  - `Cmax:最大曲率_|C|max:mm⁻¹`
  - `zmax:最大矢高_|z|max:mm`
- **数学公式与边界**：
  - 要求 $D > 0, r = D/2 > 0$；陡度比 $u \in [0, 1]$（支持 $u=0$ 平面极限和 $u=1$ 半球赤道极限）。
  - $u = r / |R|_{\min} = |C|_{\max} r = \sin\theta$
  - 当 $u = 0$（或 $R_{\min}=\infty$ / $C_{\max}=0$）：`Rmin = inf`, `Cmax = 0.0`, `theta = 0.0`, `slope = 0.0`, `zmax = 0.0`, `fts = inf`
  - 当 $0 < u \le 1$：
    - `Rmin = r / u`，`Cmax = u / r`
    - `theta = degrees(asin(u))`
    - `fts = 0.5 / u`（即 $|R|_{\min} / D$）
    - `zmax = r * u / (1 + sqrt((1 - u) * (1 + u)))`
    - `slope = None` if `u == 1` else `u / sqrt((1 - u) * (1 + u))`
  - 由 `slope` 反求：$u = \text{slope} / \text{hypot}(1, \text{slope})$（要求 `slope >= 0`）；由 `theta` 反求：$0^\circ \le \theta \le 90^\circ$；由 `fts` 反求：要求 `fts >= 0.5`（允许 `inf`）。
- **模式 `modes`**（共 20 组）：
  - `("D", k)` 与 `("r", k)`，其中 `k` 遍历 `("u", "theta", "slope", "fts", "Rmin", "Cmax")`（12 组）
  - `("Rmin", k)` 与 `("Cmax", k)`，其中 `k` 遍历 `("u", "theta", "slope", "fts")`（8 组，反求最大允许口径，注意仅 `u > 0` 时有效；$u=0$ 平面无法定口径，需报错）
- **`seed`**：`dict(D=50.0, u=0.55)`
- **快捷 `presets`（作用于 `u`）**：
  `(("u", "0.45 DUV", "0.45"), ("u", "0.55 常规", "0.55"), ("u", "0.60 CaF2", "0.6"), ("u", "0.667 f/0.75", "1/1.5"), ("u", "0.70 红线", "0.7"))`
- **图解与曲线**：
  - `Sketch`：绘制球冠法线角示意 + 三色陡度区间指示条（$\le 0.55$ 绿、$0.55\text{–}0.65$ 橙、$> 0.70$ 红）。
  - `Plot`：绘制随 $u \in (0.05, 1]$ 变化的 $|R|_{\min}(u)$ 曲线，并标出当前工作点。

---

### P0-2：`lens_power`（单片光焦度与弯曲因子）
- **分类**：`几何光学`
- **工程用途**：单透镜初始光焦度分配、$BFL/FFL$ 核算、Coddington 弯曲因子与表面光焦度对消敏感度评估。
- **字段**（`fields`）：
  - `n:折射率_n:`
  - `R1:前表面_R1:mm`
  - `R2:后表面_R2:mm`
  - `CT:中心厚度_CT:mm`
  - `f:有效焦距_f:mm`
  - `phi:总光焦度_φ:mm⁻¹`
  - `q:弯曲因子_q:`
  - `BFL:后截距_BFL:mm`
  - `FFL:前截距_FFL:mm`
  - `H1:物方主面_H1:mm`
  - `H2:像方主面_H2:mm`
  - `phi1:前表面光焦度:mm⁻¹`
  - `phi2:后表面光焦度:mm⁻¹`
  - `bendRatio:弯曲强度比:`
- **数学公式与边界**（+Z 向右，空气中 $n > 1$，$CT \ge 0$，$CT = 0$ 为薄透镜）：
  - $C_1 = 1/R_1, C_2 = 1/R_2$（允许平面 `inf` $\to 0$）
  - $\phi_1 = (n - 1) C_1,\quad \phi_2 = -(n - 1) C_2$
  - $\phi = \phi_1 + \phi_2 - \dfrac{CT}{n}\phi_1\phi_2$
  - 若 $|\phi| = 0$（如等曲率弯月薄透镜或平行平板）：`f = inf, BFL = inf, FFL = inf, H1 = None, H2 = None, bendRatio = None`；否则 `f = 1 / phi`，`H1 = f * (CT / n) * phi2`，`H2 = -f * (CT / n) * phi1`，`BFL = f + H2`，`FFL = -f + H1`，`bendRatio = max(abs(phi1), abs(phi2)) / abs(phi)`。
  - Coddington 弯曲因子：`q = (C1 + C2) / (C1 - C2)`（当 $C_1 == C_2$ 时 `q = None`，如等曲率弯月或平行平板）。
  - **反求支路**：
    1. 已知 `(n, CT, f, q)` 或 `(n, CT, phi, q)`：要求 $\phi \neq 0$。令 $B = n - 1$，$A = \dfrac{B^2 \cdot CT \cdot (q^2 - 1)}{4n}$，$D_q = B^2 + 4A\phi$，要求 $D_q \ge 0$。用数值稳定根公式：
       $$\Delta = \frac{2\phi}{B + \sqrt{D_q}}, \quad C_1 = \frac{1 + q}{2}\Delta,\quad C_2 = \frac{q - 1}{2}\Delta$$
       由 `reciprocal(C1)`、`reciprocal(C2)` 得 $R_1, R_2$。
    2. 已知 `(n, CT, f, R1)`：要求 $\phi \neq 0$ 且分母 $1 - \frac{CT}{n}\phi_1 \neq 0$，求 $\phi_2 = \dfrac{\phi - \phi_1}{1 - \frac{CT}{n}\phi_1}$，$R_2 = \text{reciprocal}(-\phi_2 / (n - 1))$。
    3. 已知 `(n, CT, f, R2)`：要求 $\phi \neq 0$ 且分母 $1 - \frac{CT}{n}\phi_2 \neq 0$，求 $\phi_1 = \dfrac{\phi - \phi_2}{1 - \frac{CT}{n}\phi_2}$，$R_1 = \text{reciprocal}(\phi_1 / (n - 1))$。
- **模式 `modes`**：
  `[("n", "CT", "R1", "R2"), ("n", "CT", "f", "q"), ("n", "CT", "phi", "q"), ("n", "CT", "f", "R1"), ("n", "CT", "f", "R2")]`
- **`seed`**：`dict(n=1.5168, CT=6.0, R1=80.0, R2=-120.0)`
- **快捷 `presets`**：
  `(("q", "q=0 等双凸", "0"), ("q", "q=1 前凸平", "1"), ("q", "q=-1 后平凸", "-1"), ("CT", "CT=0 薄透镜", "0"))`
- **图解**：在 `Sketch` 中画出镜片前后弯曲轮廓、主面 $H, H'$ 与焦点 $F'$ 相对位置（`f < 0` 发散时清晰示意）。

---

### P0-3：`airgap`（镜片间空气间隔与隔圈高度）
- **分类**：`镜片几何`
- **工程用途**：双片透镜之间的防撞边最小空气间隔核算（Zemax `MNEA`/`MNCA`）与机械隔圈轴向高度计算。
- **字段**（`fields`）：
  - `Ra:前片后表面_Ra:mm`
  - `Rb:后片前表面_Rb:mm`
  - `D:检查口径_D:mm`
  - `ds:隔圈直径_ds:mm`
  - `t0:轴上间隔_t0:mm`
  - `gEdge:边缘间隙:mm`
  - `gMin:全口径最小间隙:mm`
  - `hSpacer:隔圈高度:mm`
  - `za:前表面边缘矢高:mm`
  - `zb:后表面边缘矢高:mm`
- **数学公式与边界**：
  - 要求 $D > 0$，$0 < d_s \le D$，$|R_a| \ge D/2$ 且 $R_a \neq 0$，$|R_b| \ge D/2$ 且 $R_b \neq 0$（支持 `inf` 平面）。
  - 利用 `sphere({"R": R, "D": D})["z"]` 计算边缘矢高 $z_a, z_b$；隔圈直径处的矢高 $z_{sa}, z_{sb}$ 同理。
  - $g_{\text{edge}} = t_0 + z_b - z_a$，$h_{\text{spacer}} = t_0 + z_{sb} - z_{sa}$，$g_{\min} = \min(t_0, g_{\text{edge}})$。
  - 物理约束：要求轴上与全口径不碰撞，即 `t0 > 0` 且 `gEdge > 0`（亦要求 `hSpacer > 0`）。
  - 支持 `t0`、`gEdge`、`hSpacer` 三向互推（例如已知安全边缘间隙 `gEdge` 反求最小轴上间隔 `t0`）。
- **模式 `modes`**：
  `[("Ra", "Rb", "D", "ds", "t0"), ("Ra", "Rb", "D", "ds", "gEdge"), ("Ra", "Rb", "D", "ds", "hSpacer")]`
- **`seed`**：`dict(Ra=-80.0, Rb=100.0, D=50.0, ds=46.0, t0=5.0)`
- **图解**：在 `Sketch` 中画出两相对球面、轴上间隔 $t_0$、边缘间隙 $g_{\text{edge}}$ 与橙色隔圈接触点 $d_s$。

---

### P0-4：`doublet`（双组组合焦距 · Gullstrand）
- **分类**：`几何光学`
- **工程用途**：两组元光学系统的组合焦距、后截距 $BFL$、光学总长 $TTL$ 及远摄比快速推演。
- **字段**（`fields`）：
  - `f1:前组焦距_f1:mm`
  - `f2:后组焦距_f2:mm`
  - `d:组间主面距_d:mm`
  - `f:组合焦距_f:mm`
  - `phi:组合光焦度:mm⁻¹`
  - `BFL:后截距_BFL:mm`
  - `FFL:前截距_FFL:mm`
  - `TTL:总长_TTL:mm`
  - `tele:远摄比_TTL/f:`
  - `mag:无焦放大率:`
- **数学公式与边界**：
  - 要求 $f_1 \neq 0, f_2 \neq 0$（支持有限正负焦距，禁止 `d < 0` 还是允许负主面距？建议要求 `d >= 0` 对物理间隔更合理，若允许共轭主面交叉请在 `note` 写明；建议常规取 `d >= 0`），$f$ 允许 `inf`（无焦条件：$f_1 + f_2 - d = 0$）。
  - $\phi_1 = 1/f_1, \phi_2 = 1/f_2, \phi = \phi_1 + \phi_2 - d\phi_1\phi_2$。
  - 若 $|\phi| = 0$（无焦）：`f = inf, BFL = inf, FFL = inf, TTL = inf, tele = None, mag = -f1 / f2`；否则 `f = 1 / phi`, `BFL = f * (1 - d / f1)`, `FFL = -f * (1 - d / f2)`, `TTL = d + BFL`, `tele = TTL / f`, `mag = None`。
  - **反求支路**：
    - 已知 `(f, f1, d)`：要求 `1 - d / f1 != 0`，求 $\phi_2 = (\phi - \phi_1) / (1 - d\phi_1)$（若 $\phi_2 = 0$ 报错焦距无穷或不允许），$f_2 = 1/\phi_2$。
    - 已知 `(f, f2, d)`：要求 `1 - d / f2 != 0`，求 $\phi_1 = (\phi - \phi_2) / (1 - d\phi_2)$。
    - 已知 `(f, f1, f2)`：要求 $\phi_1 \phi_2 \neq 0$ 且算得 $d = (\phi_1 + \phi_2 - \phi)/(\phi_1\phi_2) \ge 0$。
- **模式 `modes`**：`[("f1", "f2", "d"), ("f", "f1", "d"), ("f", "f2", "d"), ("f", "f1", "f2")]`
- **`seed`**：`dict(f1=100.0, f2=-150.0, d=40.0)`
- **图解**：在 `Sketch` 中绘制双组主面、间隔 $d$ 与像方焦点及 $BFL$。

---

### P0-5：`achromat`（消色差双胶合光焦度分配）
- **分类**：`几何光学`
- **工程用途**：根据两片玻璃的阿贝数 $V_1, V_2$ 分配双胶合/密接双分离光焦度 $\phi_1, \phi_2$，并评估阿贝数差过小带来的强曲率对消风险。
- **字段**（`fields`）：
  - `f:目标焦距_f:mm`
  - `V1:正镜阿贝数_V1:`
  - `V2:负镜阿贝数_V2:`
  - `f1:前片焦距_f1:mm`
  - `f2:后片焦距_f2:mm`
  - `phi1:前片光焦度:mm⁻¹`
  - `phi2:后片光焦度:mm⁻¹`
  - `dV:阿贝数差_|V1-V2|:`
  - `powerRatio:光焦度放大比:`
- **数学公式与边界**：
  - 要求 $V_1 > 0, V_2 > 0, V_1 \neq V_2$，以及有效焦距 $f, f_1, f_2 \neq 0$。
  - $\phi = 1/f$，$\phi_1 = \dfrac{V_1}{V_1 - V_2}\phi$，$\phi_2 = -\dfrac{V_2}{V_1 - V_2}\phi$，$f_1 = 1/\phi_1$，$f_2 = 1/\phi_2$，`dV = abs(V1 - V2)`，`powerRatio = max(abs(phi1), abs(phi2)) / abs(phi)`。
  - 由 `f1` 反求：$\phi = \phi_1 (V_1 - V_2) / V_1$；由 `f2` 反求：$\phi = -\phi_2 (V_1 - V_2) / V_2$。
- **模式 `modes`**：`[("f", "V1", "V2"), ("f1", "V1", "V2"), ("f2", "V1", "V2")]`
- **`seed`**：`dict(f=100.0, V1=64.17, V2=36.37)`（经典 N-BK7 / N-F2，注意在 `note` 中提示常规要求 $|V_1 - V_2| \ge 15\text{–}20$，否则光焦度放大比过大导致高公差敏感度）。

---

## 四、P1 阶段功能规格（3 个模块）

### P1-1：`diffraction`（衍射极限与采样匹配）
- **分类**：`像质与公差`
- **工程用途**：系统工作 $F/\#$、NA、艾里斑、瑞利焦深、光学截止频率、探测器采样比 $Q$、理想圆孔径 MTF 及 Maréchal Strehl 波前预算一体化核算。
- **字段**（`fields`）：
  - `wl:波长_λ:nm`（长度组 `L`，默认显示 `nm`）
  - `W:工作_F#:`
  - `NA:像方_NA:`
  - `p:像元尺寸_p:μm`（长度组 `L`，默认显示 `μm`）
  - `nu:评价频率_ν:lp/mm`
  - `wrms:波前_RMS:λ`（单位 `""`；注：在表格单位列为 `—` 或新增纯符号单位 `λ`？为简洁可直接用单位 `""` 并在字段中文名标明 `波前_RMS_(λ):`）
  - `rAiry:艾里斑半径:μm`
  - `dAiry:艾里斑直径:μm`
  - `fc:衍射截止_fc:lp/mm`
  - `fNyq:Nyquist_fN:lp/mm`
  - `Q:采样因子_Q:`
  - `dofHalf:瑞利半焦深:μm`
  - `dof:全焦深_DOF:μm`
  - `mtf:理想衍射_MTF:`
  - `strehl:Strehl_比:`
- **数学公式与边界**（空气中 $n' = 1$）：
  - 要求 $\lambda > 0, p > 0, \nu \ge 0, w_{\text{rms}} \ge 0, W \ge 0.5$（对应 $0 < \text{NA} \le 1$）。
  - $\text{NA} = \dfrac{1}{2W}$
  - $r_{\text{Airy}} = 1.22 \lambda W,\quad d_{\text{Airy}} = 2.44 \lambda W$
  - $f_c = \dfrac{1}{\lambda W}\ (\text{lp/mm}),\quad f_{\text{Nyq}} = \dfrac{0.5}{p}\ (\text{lp/mm}),\quad Q = \dfrac{\lambda W}{p}$
  - $\text{DOF}_{\text{half}} = 2 \lambda W^2,\quad \text{DOF} = 4 \lambda W^2$
  - 评价频率 $\nu$ 处理想圆孔径非相干 MTF：令 $\tilde{\nu} = \nu / f_c$，若 $\tilde{\nu} < 1$ 则 $\text{MTF} = \dfrac{2}{\pi}\left(\arccos\tilde{\nu} - \tilde{\nu}\sqrt{1 - \tilde{\nu}^2}\right)$，否则 `0.0`。
  - Maréchal Strehl 比：$S = \exp\!\left(-(2\pi w_{\text{rms}})^2\right)$；由 $S \in (0, 1]$ 反算 $w_{\text{rms}} = \dfrac{\sqrt{-\ln S}}{2\pi}$。
- **模式 `modes`**：
  - 固定 `("wl", "p", "nu", "wrms")` 分别配合 `"W"`, `"NA"`, `"rAiry"`, `"dAiry"`, `"fc"`, `"Q"`, `"dof"`（7 组，均反求 `W` 后正算全部量）
  - `("wl", "W", "p", "nu", "strehl")`（反求 `wrms`）
  - `("wl", "W", "Q", "nu", "wrms")`（反求 `p`）
- **`seed`**：`dict(wl=0.000532, W=4.0, p=0.005, nu=50.0, wrms=0.07)`
- **快捷 `presets`（作用于 `wl`）**：
  `(("wl", "248nm", "248nm"), ("wl", "355nm", "355nm"), ("wl", "532nm", "532nm"), ("wl", "587.6nm", "587.6nm"), ("wl", "632.8nm", "632.8nm"), ("wl", "1064nm", "1064nm"))`
- **图解与曲线**：
  - `Sketch`：绘制中心艾里斑圆（按 $d_{\text{Airy}} / p$ 比例对比 $3\times 3$ 像元网格），直观展示欠采样（$Q < 1$）、Nyquist 匹配（$Q = 2$）与过采样。
  - `Plot`：绘制理想衍射 $\text{MTF}(\nu)$ 曲线（$\nu \in [0, f_c]$），并标注 `fNyq` 与评价频率 `nu` 两条垂直参照线。

---

### P1-2：`plate`（平行平板焦移与横移）
- **分类**：`几何光学`
- **工程用途**：窗口片、滤光片、分光平片插入会聚或倾斜光路后的轴向焦移与光束侧向横移核算。
- **字段**（`fields`）：
  - `d:平板厚度_d:mm`
  - `n:折射率_n:`
  - `theta1:入射角_θ1:°`
  - `theta2:折射角_θ2:°`
  - `dz:轴向焦移_Δz:mm`
  - `dy:光束横移_Δy:mm`
  - `lray:板内斜程_L:mm`
  - `opl:板内光程_OPL:mm`
- **数学公式与边界**：
  - 要求 $d > 0, n > 1, 0^\circ \le \theta_1 < 90^\circ$。
  - $\Delta z = d(1 - 1/n)$
  - $\theta_2 = \arcsin(\sin\theta_1 / n)$
  - $\Delta y = d \dfrac{\sin(\theta_1 - \theta_2)}{\cos\theta_2}$
  - $L_{\text{ray}} = d / \cos\theta_2,\quad \text{OPL} = n L_{\text{ray}}$
  - 注意：`theta1 == 0` 时 `dy == 0`，由 `dy` 反求 `d` 需报 `ValueError("零度入射时横移为零，无法反求厚度")`，并在 `test_modes.py` 中对 `seed`（`theta1 = 30.0`）天然全通过。
- **模式 `modes`**：`[("d", "n", "theta1"), ("dz", "n", "theta1"), ("dy", "n", "theta1"), ("d", "dz", "theta1")]`（最后一组由 `d, dz` 反求 `n = d / (d - dz)`，要求 `0 < dz < d`）。
- **`seed`**：`dict(d=5.0, n=1.5168, theta1=30.0)`
- **图解**：绘制平行平板、入射光线、折射光线、$\Delta y$ 横移及法线与 $\Delta z$ 标注。

---

### P1-3：`wavefront`（光圈、PV/RMS 与波前换算）
- **分类**：`像质与公差`
- **工程用途**：光学图纸牛顿环光圈数 $N$（通常在 632.8 nm 检测）与面形 PV、反射/透射 OPD、实际工作波长（如 248 nm DUV 或 1064 nm）波前预算及 Strehl 比的快速换算。
- **字段**（`fields`）：
  - `wlTest:检测波长_λ0:nm`（长度组 `L`，默认 `nm`）
  - `wlUse:工作波长_λ:nm`（长度组 `L`，默认 `nm`）
  - `n:材料折射率_n:`
  - `kpr:PV/RMS_比值:`
  - `N:光圈数_N:`
  - `hPV:表面矢高_PV:nm`（长度组 `L`，默认 `nm`）
  - `opdTrans:透射_OPD:nm`（长度组 `L`，默认 `nm`）
  - `opdRefl:反射_OPD:nm`（长度组 `L`，默认 `nm`）
  - `wTrans:透射波数_λ:`
  - `wRefl:反射波数_λ:`
  - `rmsTrans:透射_RMS_(λ):`
  - `rmsRefl:反射_RMS_(λ):`
  - `sTrans:透射_Strehl:`
  - `sRefl:反射_Strehl:`
- **数学公式与边界**：
  - 要求 $\lambda_0 > 0, \lambda > 0, n > 1, k_{pr} > 0, N \ge 0$（或 $> 0$，建议所有物理参数 $> 0$ 保持统一）。
  - $h_{\text{PV}} = \dfrac{N \lambda_0}{2}$
  - $\text{OPD}_r = 2 h_{\text{PV}} = N \lambda_0,\quad \text{OPD}_t = (n - 1) h_{\text{PV}}$
  - $W_t = \text{OPD}_t / \lambda,\quad W_r = \text{OPD}_r / \lambda$
  - $\text{rms}_t = W_t / k_{pr},\quad \text{rms}_r = W_r / k_{pr}$
  - $S_t = \exp(-(2\pi \cdot \text{rms}_t)^2),\quad S_r = \exp(-(2\pi \cdot \text{rms}_r)^2)$
- **模式 `modes`**：
  固定 `("wlTest", "wlUse", "n", "kpr")` 分别配合 `N`, `hPV`, `opdTrans`, `opdRefl`, `wTrans`, `wRefl`（6 组）。
- **`seed`**：`dict(wlTest=0.0006328, wlUse=0.000248, n=1.508, kpr=4.0, N=1.0)`
- **快捷 `presets`（作用于 `wlUse`）**：
  `(("wlUse", "248nm", "248nm"), ("wlUse", "355nm", "355nm"), ("wlUse", "532nm", "532nm"), ("wlUse", "632.8nm", "632.8nm"), ("wlUse", "1064nm", "1064nm"))`
- **图解**：绘制参考平晶/样板与被检球面间空气楔条纹（按光圈数 $N$ 示意条纹弯曲数）与透射/反射对比标注。

---

## 五、GUI、可视化与验证要求

1. **实时图解与函数曲线**：
   - 在 `visualization/views.py` 的 `Sketch.paintEvent` 中为 `steepness`、`lens_power`、`airgap`、`doublet`、`achromat`、`diffraction`、`plate`、`wavefront` 分别添加清晰、比例适配且支持深浅主题的工程示意图。
   - 在 `Plot.render_values` 中增加 `steepness`（$|R|_{\min}(u)$ 曲线）与 `diffraction`（理想 $\text{MTF}(\nu)$ 曲线）支持，并在 `ui/main_window.py` 的 `self.plotbtn.setVisible(...)` 中加入 `"steepness"` 和 `"diffraction"`。
2. **测试覆盖**：
   - 保持 `tests/test_modes.py`、`tests/test_gui.py`、`tests/test_optics.py`、`tests/test_units.py`、`tests/test_fabrication.py`、`tests/test_more.py` 全量通过。
   - 新增 `tests/test_design.py`，覆盖：
     - P0/P1 共 8 个新模块的独立数值基准（含厚透镜/薄透镜切换、`q` 反求 $R_1, R_2$ 无焦校验、间隔碰撞拦截、消色差、衍射艾里斑与理想 MTF/Strehl 反算、平板零度入射拦截、632.8→248 nm 波前换算）；
     - 所有新模块的非法输入与边界 `ValueError` 测试；
     - GUI 集成测试：验证新分类 `"像质与公差"` 导航、快捷 `presets` 按钮点击行为、`diffraction` 与 `steepness` 的函数曲线切换、以及旧版 `v1.1` 快照在新版下的无损恢复。
   - 同步更新 `main.py` 中的 `--verify` 自检，增加新模块的关键断言及 `diffraction` 曲线校验。
3. **文档与发布脚本更新**：
   - 更新 `docs/formulas.md`、`docs/roadmap.md`、`README.md`、`PLAN.md` 至 **v1.2**。
   - 更新 `package_release.py`：
     - 将产物名由 `OptiCalc-1.1-Win64.zip`、`OptiCalc-1.1-Source.zip` 升级为 **`OptiCalc-1.2-Win64.zip`** 与 **`OptiCalc-1.2-Source.zip`**；
     - 在源码压缩包过滤规则中排除 `"PROMPT_v1.2.md"`（且不打入 `Win64.zip`）。

---

## 六、Release v1.2 构建与验收流程（严格按顺序执行）

所有 Python 命令均使用 `.venv\Scripts\python.exe`：

1. **全量测试与 5 档 DPI 验证**：
   ```powershell
   .venv\Scripts\python.exe validate.py
   ```
   - 检查 `docs/tests.txt`：全部 pytest 用例（含 `test_design.py`）须 **0 failed**，且 `QT_SCALE_FACTOR` = `1`, `1.25`, `1.5`, `1.75`, `2` 全部退出码 `0`。
2. **刷新文档截图**：
   ```powershell
   .venv\Scripts\python.exe screens.py
   ```
   - 如有必要可在 `screens.py` 中补充新核心模块截图并同步更新 `README.md` 展示。
3. **PyInstaller 干净构建**：
   ```powershell
   .venv\Scripts\python.exe -m PyInstaller -y --clean OptiCalc.spec
   ```
   - 确认 `dist\OptiCalc\_internal` 仅包含精简运行时依赖（无 `torch`、`cv2`、`transformers` 等无关包）。
4. **打包与独立路径隔离自检**：
   ```powershell
   .venv\Scripts\python.exe package_release.py
   ```
   - 确认 `releases\OptiCalc-1.2-Win64.zip` 与 `releases\OptiCalc-1.2-Source.zip` 生成且 ZIP CRC 校验通过；
   - 确认在独立中文临时路径 + 极简 `PATH=C:\Windows\System32;C:\Windows` 下运行 `OptiCalc.exe --verify` 返回 **Exit code = 0**，且 `docs/release.txt` 已更新为 v1.2 的 SHA256 与验证结果。

---

## 七、最终汇报要求

完成全部工作后，请在回复中给出实测核验清单：
1. 新增模块列表（模块键名、分类、模式数）及公共能力改动；
2. `docs/tests.txt` 实测结果（pytest 总通过数/跳过数、5 档 DPI 自检状态）；
3. `OptiCalc-1.2-Win64.zip` 与 `OptiCalc-1.2-Source.zip` 的文件大小、SHA256、CRC 校验及隔离中文路径下 `OptiCalc.exe --verify` 的退出码与耗时。
