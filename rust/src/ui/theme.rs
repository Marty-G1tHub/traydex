//! 纸、墨、留白。14 色与五层令牌与原 app/theme.py 严格对齐。

use iced::border::Radius;
use iced::font::Weight;
use iced::widget::{button, container, text_input};
use iced::{Background, Border, Color, Font, Shadow, Theme};

use traydex::core::model::Presence;

const fn hex(rgb: u32) -> Color {
    Color::from_rgb(
        ((rgb >> 16) & 0xFF) as f32 / 255.0,
        ((rgb >> 8) & 0xFF) as f32 / 255.0,
        (rgb & 0xFF) as f32 / 255.0,
    )
}

pub const BG: Color = hex(0xEBE8E1);
pub const SURFACE: Color = hex(0xF6F4EE);
pub const INK: Color = hex(0x161513);
pub const MUTED: Color = hex(0x7A756C);
pub const FAINT: Color = hex(0xA8A398);
pub const LINE: Color = hex(0xD4CFC5);
pub const HAIR: Color = hex(0xC9C3B8);
pub const ACCENT: Color = hex(0x243F38);
pub const ACCENT_SOFT: Color = hex(0xE3E8E5);
pub const ON_ACCENT: Color = hex(0xF4F1EA);
pub const ACCENT_HOVER: Color = hex(0x1B322C);
pub const UPDATE: Color = hex(0x8C4620);
pub const OK: Color = hex(0x3A5A47);
pub const SELECT: Color = hex(0xE4E7E1);

pub const CONTROL_H: f32 = 44.0;
pub const RADIUS_CONTROL: f32 = 6.0;
pub const RADIUS_CARD: f32 = 12.0;
pub const WINDOW_W: f32 = 1220.0;
pub const WINDOW_H: f32 = 760.0;
pub const WINDOW_MIN_W: f32 = 980.0;
pub const WINDOW_MIN_H: f32 = 600.0;
pub const DETAIL_W: f32 = 300.0;
pub const DETAIL_PAD: f32 = 24.0;
pub const ROW_H: f32 = 56.0;
pub const HAIRLINE: f32 = 1.0;

pub const PAGE_PAD: f32 = 32.0;
pub const HEAD_TOP: f32 = 24.0;
pub const HEAD_BOTTOM: f32 = 12.0;
pub const TOOL_GAP: f32 = 8.0;
pub const LAYER_GAP: f32 = 12.0;
pub const CHIP_GAP: f32 = 12.0;
pub const SECONDARY_GAP: f32 = 16.0;
pub const ERROR_MAX: usize = 90;

pub const TYPE_DISPLAY: f32 = 32.0;
pub const TYPE_TITLE: f32 = 19.0;
pub const TYPE_ROW_NAME: f32 = 14.0;
pub const TYPE_BODY: f32 = 13.0;
pub const TYPE_CAPTION: f32 = 12.0;
pub const TYPE_MONO_DETAIL: f32 = 12.5;

pub const FONT_UI: Font = Font::with_name("Segoe UI");
pub const FONT_CJK: Font = Font::with_name("Microsoft YaHei UI");
pub const FONT_CJK_BOLD: Font = Font {
    weight: Weight::Semibold,
    ..FONT_CJK
};
pub const FONT_MONO: Font = Font::with_name("Cascadia Mono");

pub fn paper_ink_theme() -> Theme {
    Theme::custom(
        "PaperInk".to_string(),
        iced::theme::Palette {
            background: BG,
            text: INK,
            primary: ACCENT,
            success: OK,
            danger: UPDATE,
        },
    )
}

pub fn state_color(state: Presence) -> Color {
    match state {
        Presence::Gone => UPDATE,
        Presence::Present => OK,
        Presence::Unknown => MUTED,
    }
}

pub fn bg_container(_theme: &Theme) -> container::Style {
    container::Style {
        background: Some(Background::Color(BG)),
        text_color: Some(INK),
        border: Border::default(),
        shadow: Shadow::default(),
    }
}

pub fn book_card(_theme: &Theme) -> container::Style {
    container::Style {
        background: Some(Background::Color(SURFACE)),
        text_color: Some(INK),
        border: Border {
            color: LINE,
            width: HAIRLINE,
            radius: Radius::from(RADIUS_CARD),
        },
        shadow: Shadow::default(),
    }
}

pub fn hairline_style(busy: bool) -> impl Fn(&Theme) -> container::Style {
    move |_theme: &Theme| container::Style {
        background: Some(Background::Color(if busy { ACCENT } else { LINE })),
        text_color: None,
        border: Border::default(),
        shadow: Shadow::default(),
    }
}

pub fn accent_button(_theme: &Theme, status: button::Status) -> button::Style {
    let bg = match status {
        button::Status::Hovered | button::Status::Pressed => ACCENT_HOVER,
        button::Status::Disabled => HAIR,
        button::Status::Active => ACCENT,
    };
    button::Style {
        background: Some(Background::Color(bg)),
        text_color: ON_ACCENT,
        border: Border {
            color: bg,
            width: HAIRLINE,
            radius: Radius::from(RADIUS_CONTROL),
        },
        shadow: Shadow::default(),
    }
}

pub fn chip_button(active: bool) -> impl Fn(&Theme, button::Status) -> button::Style {
    move |_theme: &Theme, status: button::Status| {
        let (bg, border_c, text_c) = if active {
            (ACCENT_SOFT, ACCENT, ACCENT)
        } else {
            match status {
                button::Status::Hovered | button::Status::Pressed => (SELECT, HAIR, INK),
                _ => (SURFACE, LINE, MUTED),
            }
        };
        button::Style {
            background: Some(Background::Color(bg)),
            text_color: text_c,
            border: Border {
                color: border_c,
                width: HAIRLINE,
                radius: Radius::from(RADIUS_CONTROL),
            },
            shadow: Shadow::default(),
        }
    }
}

pub fn ghost_button(
    danger_hover: bool,
    enabled: bool,
) -> impl Fn(&Theme, button::Status) -> button::Style {
    move |_theme: &Theme, status: button::Status| {
        let text_color = if !enabled {
            FAINT
        } else {
            match status {
                button::Status::Hovered | button::Status::Pressed => {
                    if danger_hover {
                        UPDATE
                    } else {
                        ACCENT
                    }
                }
                _ => INK,
            }
        };
        button::Style {
            background: Some(Background::Color(SURFACE)),
            text_color,
            border: Border::default(),
            shadow: Shadow::default(),
        }
    }
}

pub fn catalog_row_button(selected: bool) -> impl Fn(&Theme, button::Status) -> button::Style {
    move |_theme: &Theme, status: button::Status| {
        let bg = if selected {
            SELECT
        } else {
            match status {
                button::Status::Hovered | button::Status::Pressed => ACCENT_SOFT,
                _ => SURFACE,
            }
        };
        button::Style {
            background: Some(Background::Color(bg)),
            text_color: INK,
            border: Border::default(),
            shadow: Shadow::default(),
        }
    }
}

pub fn search_input_style(_theme: &Theme, status: text_input::Status) -> text_input::Style {
    let border_color = match status {
        text_input::Status::Focused => ACCENT,
        text_input::Status::Hovered => HAIR,
        _ => LINE,
    };
    text_input::Style {
        background: Background::Color(SURFACE),
        border: Border {
            color: border_color,
            width: HAIRLINE,
            radius: Radius::from(RADIUS_CONTROL),
        },
        icon: MUTED,
        placeholder: FAINT,
        value: INK,
        selection: SELECT,
    }
}
