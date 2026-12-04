from __future__ import annotations

from dataclasses import dataclass

from app.schemas.page import (
    CodeStyleToken,
    FontFamily,
    ImageShapeToken,
    MaxWidthToken,
    QuoteStyleToken,
    TextAlignToken,
    ThemeConfig,
)

FONT_STACKS: dict[FontFamily, str] = {
    "sans": 'system-ui, -apple-system, "Segoe UI", sans-serif',
    "serif": 'Georgia, "Times New Roman", serif',
    "humanist": '"Trebuchet MS", "Gill Sans", Verdana, sans-serif',
    "classic": '"Palatino Linotype", "Book Antiqua", Palatino, "Times New Roman", serif',
    "mono": "ui-monospace, Consolas, monospace",
}

MAX_WIDTHS: dict[MaxWidthToken, str] = {
    "narrow": "640px",
    "medium": "760px",
    "wide": "960px",
}

TEXT_ALIGNS: dict[TextAlignToken, str] = {
    "left": "left",
    "justify": "justify",
    "center": "center",
}

IMAGE_SHAPE_RULES: dict[ImageShapeToken, str] = {
    "rounded": ".article-content img { border-radius: 0.6rem; }",
    "square": ".article-content img { border-radius: 0; }",
    "framed": (
        ".article-content img { border-radius: 0.45rem; padding: 0.45rem; "
        "background: #fff; border: 1px solid #dfe3ec; "
        "box-shadow: 0 2px 10px rgba(29, 36, 51, 0.06); }"
    ),
    "pill": ".article-content img { border-radius: 1.35rem; }",
}

QUOTE_STYLE_RULES: dict[QuoteStyleToken, str] = {
    "line": ".article-content blockquote { padding-left: 1rem; border-left: 3px solid var(--secondary); }",
    "card": (
        ".article-content blockquote { border-left: 0; padding: 1rem 1.25rem; "
        "border-radius: 0.65rem; background: #f6f7fb; border: 1px solid #dfe3ec; }"
    ),
    "editorial": (
        ".article-content blockquote { border-left: 0; border-top: 2px solid var(--secondary); "
        "border-bottom: 1px solid #dfe3ec; padding: 1rem 1.5rem; text-align: center; }"
    ),
}

CODE_STYLE_RULES: dict[CodeStyleToken, str] = {
    "light": ".article-content pre { background: #f6f7fb; border: 1px solid #dfe3ec; color: #1d2433; }",
    "dark": ".article-content pre { background: #181d29; border: 0; color: #eef1f8; }",
    "bordered": (
        ".article-content pre { background: #ffffff; border: 1px solid #dfe3ec; "
        "border-left: 4px solid var(--accent); color: #1d2433; }"
    ),
}


@dataclass(frozen=True)
class ThemeCssVars:
    accent: str
    secondary: str
    font_key: FontFamily
    font: str
    max_width: str
    text_align: str
    image_shape_css: str
    quote_style_css: str
    code_style_css: str


def resolve_theme_vars(theme: ThemeConfig) -> ThemeCssVars:
    return ThemeCssVars(
        accent=theme.accent,
        secondary=theme.secondary_color or theme.accent,
        font_key=theme.font,
        font=FONT_STACKS[theme.font],
        max_width=MAX_WIDTHS[theme.max_width],
        text_align=TEXT_ALIGNS[theme.text_align],
        image_shape_css=IMAGE_SHAPE_RULES[theme.image_shape],
        quote_style_css=QUOTE_STYLE_RULES[theme.quote_style],
        code_style_css=CODE_STYLE_RULES[theme.code_style],
    )
