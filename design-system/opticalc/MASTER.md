# OptiCalc Design System (UI/UX Pro Max)

> Source of truth for OptiCalc desktop UI (PySide6 / Windows 10–11).
> Style: **Minimalism & Swiss Style + Data-Dense Engineering Workbench**
> Mode: **Precision Optical Cobalt Light** (default) + **Slate Precision Dark**

## 1. Design Principles
- **Scan speed & hierarchy**: Separate editable inputs from calculated outputs using crisp elevated cards, distinct borders, and tabular monospace digits.
- **4-tier control clarity**: Keep navigation rail, underline module tabs, task/model switches, and quick preset chips unmistakably distinct.
- **Accessible precision**: Maintain ≥4.5:1 text contrast in both themes, visible 2px keyboard focus rings, icon/text pairing alongside semantic colors (never color alone), and non-blocking copy confirmation feedback.
- **Compact engineering density**: Minimize vertical scrolling while guaranteeing zero horizontal overflow at logical widths `730 / 1020 / 1280 px` and Qt scaling `100%–200%`.

## 2. Semantic Color Tokens (`ui/tokens.py`)

| Token | Light | Dark | Role |
|---|---|---|---|
| `canvas` | `#F3F6FA` | `#0F172A` | App background behind elevated cards |
| `surface` | `#FFFFFF` | `#1E293B` | Primary cards, rail, input controls, sketch/plot canvas |
| `surface_alt` | `#F8FAFC` | `#162032` | Read-only output fields, formula card, quiet chips |
| `surface_tint` | `#EFF6FF` | `#172554` | Hero readout card, subtle hover surfaces |
| `ink` | `#0F172A` | `#F1F5F9` | Primary headings, labels, numeric values |
| `ink_muted` | `#475569` | `#94A3B8` | Secondary captions, inactive nav/tabs, helper notes |
| `ink_subtle` | `#64748B` | `#8294AC` | Tertiary annotations, axis ticks |
| `border` | `#DDE5F0` | `#334155` | Card hairlines, dividers, read-only borders |
| `border_strong` | `#CBD5E1` | `#475569` | Editable input & task button borders |
| `primary` | `#1D4ED8` | `#60A5FA` | Active states, primary CTA, focus ring, primary plot curve |
| `primary_hover` | `#1E40AF` | `#3B82F6` | Primary hover & dark-mode solid button fill |
| `primary_soft` | `#DBEAFE` | `#1E3A5F` | Active nav/pill background |
| `on_primary` | `#FFFFFF` | `#0F172A` | Foreground on primary tone |
| `accent` | `#0D9488` | `#2DD4BF` | Optical teal geometry/secondary plot curve/ISO callouts |
| `accent_soft` | `#CCFBF1` | `#134E4A` | Accent tint fill |
| `warn` | `#D97706` | `#FBBF24` | Reference lines, focal points, caution states |
| `danger` | `#DC2626` | `#F87171` | Validation errors, out-of-range states |
| `danger_soft` | `#FEF2F2` | `#3B181E` | Error banner & invalid input fill |
| `success` | `#059669` | `#34D399` | Copy confirmation feedback |
| `success_soft` | `#ECFDF5` | `#064E3B` | Copy confirmation fill |
| `grid` | `#E8EEF6` | `#263449` | Schematic background grid lines |

## 3. Typography
- **CJK / UI body**: `Source Han Sans SC` → `Noto Sans SC` → `Microsoft YaHei UI` → `Microsoft YaHei`
- **Display numbers**: `Segoe UI` (fallback to body font)
- **Monospace + CJK fallback (`mono_font`)**: `JetBrains Mono` → `Cascadia Mono` → `Consolas` with explicit CJK fallback (`faces()[0]`) via `QFont.setFamilies([...])` — prevents `SimSun` fallback on Chinese text inside numeric fields (e.g. `无定义`).
- **Scale**: Brand `21px` (700) · Title `22px` (600) · Hero Reading `16–26px` (600) · Card Head `15px` (600) · Group/Input `14–15px` · Sub/Caption/Preset `13px` · Field Error `12px`.

## 4. Layout & Component Hierarchy
- **Left Rail (`186px`)**: Elevated `#rail` card with dividers grouping (Home / Favorites) | (5 optical business categories) | (History / Settings). Active item carries a `3px` left primary indicator bar.
- **Underline Module Tabs**: Bottom-border underline tabs inside each category, keeping top-level navigation calm.
- **Task Buttons (`#choice`) vs Model Pills (`#modelBtn`) vs Presets (`#preset`)**:
  - Task grid: bordered cards with solid primary fill when checked.
  - Model toggles (e.g. `国标 N / ΔN`, `ISO 3/A(B)`): subtle segmented soft-blue pills.
  - Presets: compact rounded quiet chips.
- **Middle Workspace**: Hero `#readout` card (with `3px` primary left accent bar) → Alert `#error` banner → Elevated `#card` for **输入参数** and elevated `#card` for **计算结果** (in structured mode) → Bottom action strip (`清空`, `恢复默认`, `复制整组`).
- **Right Detail Panel**: 3 clean cards — **实时图解** (`Sketch` / `Plot` synced to `tok["surface"]`), **计算公式** (nested `#formulaCard` with `mono_font`), **参数与适用条件**.
- **Home & Favorites**: Live search input + 5-category grouped 2-column `#homeCard` grid with quick reorder/favorite/open controls.

## 5. Interaction & Pre-Delivery Checklist
- Copy action synchronously writes clipboard text first, then displays a non-blocking `1.1s` confirmation (`已复制 ✓` / green check icon).
- Failed validation preserves user input and highlights only the offending field (`2px` danger ring + soft danger fill) and top alert banner.
- Every visible interactive control shows a distinct `2px` focus ring and clear hover state.
- Zero `SimSun` fallback, zero clipped text, and zero horizontal scrolling across widths `730 / 1020 / 1280 px` in both Light and Dark themes.
