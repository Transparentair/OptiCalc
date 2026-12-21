"""Semantic design tokens for OptiCalc Light & Dark precision themes."""

LIGHT: dict[str, str] = {
    "canvas": "#F3F6FA",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "surface_tint": "#EFF6FF",
    "ink": "#0F172A",
    "ink_muted": "#475569",
    "ink_subtle": "#64748B",
    "border": "#DDE5F0",
    "border_strong": "#CBD5E1",
    "primary": "#1D4ED8",
    "primary_hover": "#1E40AF",
    "primary_soft": "#DBEAFE",
    "on_primary": "#FFFFFF",
    "accent": "#0D9488",
    "accent_soft": "#CCFBF1",
    "warn": "#D97706",
    "danger": "#DC2626",
    "danger_soft": "#FEF2F2",
    "success": "#059669",
    "success_soft": "#ECFDF5",
    "grid": "#E8EEF6",
}

DARK: dict[str, str] = {
    "canvas": "#0F172A",
    "surface": "#1E293B",
    "surface_alt": "#162032",
    "surface_tint": "#172554",
    "ink": "#F1F5F9",
    "ink_muted": "#94A3B8",
    "ink_subtle": "#8294AC",
    "border": "#334155",
    "border_strong": "#475569",
    "primary": "#60A5FA",
    "primary_hover": "#3B82F6",
    "primary_soft": "#1E3A5F",
    "on_primary": "#0F172A",
    "accent": "#2DD4BF",
    "accent_soft": "#134E4A",
    "warn": "#FBBF24",
    "danger": "#F87171",
    "danger_soft": "#3B181E",
    "success": "#34D399",
    "success_soft": "#064E3B",
    "grid": "#263449",
}


def palette(dark: bool) -> dict[str, str]:
    """Return the active semantic token dictionary."""
    return DARK if dark else LIGHT
