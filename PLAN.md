# OptiCalc 1.2
1. 无界面核心和独立数值基准。基础量统一为 mm、mm⁻¹、°。
2. 受限表达式、DMS 和单位映射。原始值和展示值分离。
3. 注册表驱动 Qt 三栏框架，同一编辑器在主窗和悬浮窗之间迁移。
4. 初版八个模块与逆解约束，几何和函数图。
5. 本地持久化、快捷键、主题与精度。
6. Windows 下运行 pytest、检查截图、修正、onedir 构建和解压验证。
1.1 已落地镜片加工、可用导航与本地发布。使用 validate.py 验证源码，构建后执行 package_release.py 检查压缩包。

## 1.2 交付范围

- P0 完成陡度、单片、间隔、双组与消色差的 35 组模式。
- P1 完成衍射、平板与波前的 19 组模式。
- 共用预设、无穷值快照、八幅图解和两种函数曲线。保留 1.1 模块键与模式序号。
- 使用项目虚拟环境依次执行 validate.py、screens.py、PyInstaller 清洁构建与 package_release.py，结果见 docs/tests.txt 和 docs/release.txt。
