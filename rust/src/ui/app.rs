use std::collections::{HashMap, HashSet};

use iced::alignment::{Horizontal, Vertical};
use iced::keyboard;
use iced::widget::{
    button, column, container, image, row, scrollable, text, text_input, Space,
};
use iced::{Element, Length, Padding, Subscription, Task, Theme};

use traydex::core::model::{DeletePlan, DeleteResult, Presence, TrayRecord};
use traydex::core::ops::{delete_keys, load_records, plan_deletes};
use traydex::core::png_meta::png_size;
use traydex::core::ports::ShellControl;
use traydex::core::query::{matches, selection_index};
use traydex::identity::{APP_NAME, APP_NAME_ZH, APP_TAGLINE, APP_TITLE, VERSION};
use traydex::win::{confirm_yes_no, WinRegistry, WinShell, WinSysEnv};

use super::theme;

const EMPTY_READY: &str = "尚未读取，点击「刷新」";
const EMPTY_NONE: &str = "没有记住的图标";
const EMPTY_FILTER: &str = "没有符合条件的图标";

fn search_id() -> text_input::Id {
    text_input::Id::new("traydex-search")
}

fn clip_chars(s: &str, max_chars: usize) -> String {
    let mut chars = s.chars();
    let taken: String = chars.by_ref().take(max_chars).collect();
    if chars.next().is_some() {
        format!("{taken}…")
    } else {
        taken
    }
}

#[derive(Debug, Clone)]
pub enum Message {
    Refresh,
    Refreshed(u64, Result<Vec<TrayRecord>, String>),
    FilterChanged(String),
    ToggleOnlyGone,
    FocusSearch,
    ResetFilter,
    SelectKey(String),
    DeleteSelected,
    DeleteGone,
    Deleted(
        u64,
        Result<(DeletePlan, DeleteResult, Option<Vec<TrayRecord>>, Option<String>), String>,
    ),
    RestartExplorer,
    ExplorerRestarted(u64, Result<(), String>),
}

pub struct App {
    items: Vec<TrayRecord>,
    icon_handles: HashMap<String, image::Handle>,
    filtered_indices: Vec<usize>,
    selected_key: Option<String>,
    filter_text: String,
    only_gone: bool,
    status: String,
    busy: bool,
    generation: u64,
    loaded: bool,
}

impl App {
    pub fn new() -> (Self, Task<Message>) {
        let mut app = Self {
            items: Vec::new(),
            icon_handles: HashMap::new(),
            filtered_indices: Vec::new(),
            selected_key: None,
            filter_text: String::new(),
            only_gone: false,
            status: "正在准备…".to_string(),
            busy: false,
            generation: 0,
            loaded: false,
        };
        let task = app.start_refresh();
        (app, task)
    }

    pub fn title(&self) -> String {
        APP_TITLE.to_string()
    }

    pub fn theme(&self) -> Theme {
        theme::paper_ink_theme()
    }

    pub fn subscription(&self) -> Subscription<Message> {
        keyboard::on_key_press(|key, modifiers| {
            if modifiers.control() {
                if let keyboard::Key::Character(ref ch) = key {
                    if ch.eq_ignore_ascii_case("f") {
                        return Some(Message::FocusSearch);
                    }
                }
            }
            if key == keyboard::Key::Named(keyboard::key::Named::Escape) {
                return Some(Message::ResetFilter);
            }
            None
        })
    }

    fn begin(&mut self) -> Option<u64> {
        if self.busy {
            return None;
        }
        self.busy = true;
        self.generation += 1;
        Some(self.generation)
    }

    fn end(&mut self, gen: u64) {
        if gen == self.generation {
            self.busy = false;
        }
    }

    fn fail(&mut self, msg: &str) {
        let first = msg.trim().lines().next().unwrap_or("出错");
        let clipped = clip_chars(first, theme::ERROR_MAX);
        self.status = format!("出错：{clipped}");
    }

    fn rebuild_icon_cache(&mut self) {
        self.icon_handles.clear();
        for item in &self.items {
            if png_size(&item.snapshot).is_some() {
                self.icon_handles.insert(
                    item.key.clone(),
                    image::Handle::from_bytes(item.snapshot.clone()),
                );
            }
        }
    }

    fn apply_filter(&mut self) {
        let query = self.filter_text.trim();
        self.filtered_indices = self
            .items
            .iter()
            .enumerate()
            .filter(|(_, item)| matches(item, query, self.only_gone))
            .map(|(i, _)| i)
            .collect();

        let keys: Vec<String> = self
            .filtered_indices
            .iter()
            .map(|&i| self.items[i].key.clone())
            .collect();
        let keep = self.selected_key.as_deref().unwrap_or("");
        self.selected_key = selection_index(&keys, keep).map(|idx| keys[idx].clone());

        let gone = self.gone_count();
        self.status = format!(
            "{} / {}    已消失 {}",
            self.filtered_indices.len(),
            self.items.len(),
            gone
        );
    }

    fn gone_count(&self) -> usize {
        self.items
            .iter()
            .filter(|i| i.state == Presence::Gone)
            .count()
    }

    fn current_item(&self) -> Option<&TrayRecord> {
        let key = self.selected_key.as_deref()?;
        self.filtered_indices
            .iter()
            .map(|&i| &self.items[i])
            .find(|item| item.key == key)
    }

    fn start_refresh(&mut self) -> Task<Message> {
        let Some(gen) = self.begin() else {
            return Task::none();
        };
        self.status = "正在读取…".to_string();
        Task::perform(
            async move { load_records(&WinRegistry, &WinSysEnv).map_err(|e| e.to_string()) },
            move |res| Message::Refreshed(gen, res),
        )
    }

    fn start_delete(&mut self, keys: Vec<String>) -> Task<Message> {
        let Some(gen) = self.begin() else {
            return Task::none();
        };
        self.status = "正在复核…".to_string();
        Task::perform(
            async move {
                let plan = plan_deletes(&keys, &WinRegistry, &WinSysEnv)
                    .map_err(|e| e.to_string())?;
                let result = if plan.delete.is_empty() {
                    DeleteResult {
                        removed: 0,
                        failed: Vec::new(),
                    }
                } else {
                    delete_keys(&plan.delete, &WinRegistry).map_err(|e| e.to_string())?
                };
                match load_records(&WinRegistry, &WinSysEnv) {
                    Ok(items) => Ok((plan, result, Some(items), None)),
                    Err(err) => Ok((plan, result, None, Some(err.to_string()))),
                }
            },
            move |res| Message::Deleted(gen, res),
        )
    }

    fn report_delete(&mut self, plan: &DeletePlan, result: &DeleteResult) {
        if plan.skipped.len() == 1 && plan.delete.is_empty() && result.failed.is_empty() {
            self.status = format!(
                "没有删除：复核后是「{}」，已跳过。",
                plan.skipped[0].1.label()
            );
            return;
        }
        let mut bits = Vec::new();
        if result.removed > 0 {
            bits.push(format!("已删除 {} 条", result.removed));
        }
        if !plan.skipped.is_empty() {
            bits.push(format!("跳过 {} 条（已恢复或无法确认）", plan.skipped.len()));
        }
        if !result.failed.is_empty() {
            bits.push(format!("{} 条没删掉", result.failed.len()));
        }
        let text = if bits.is_empty() {
            "没有删除。".to_string()
        } else {
            bits.join("，")
        };
        if let Some((_, err)) = result.failed.first() {
            self.fail(&format!("{text}\n{err}"));
        } else {
            self.status = text;
        }
    }

    fn delete_gone_confirm_text(&self, keys: &[String]) -> String {
        let query = self.filter_text.trim();
        if query.is_empty() {
            return format!("删除 {} 条已消失的记录？", keys.len());
        }
        let visible: HashSet<&str> = self
            .items
            .iter()
            .filter(|item| item.state == Presence::Gone && matches(item, query, false))
            .map(|item| item.key.as_str())
            .collect();
        let hidden = keys.iter().filter(|k| !visible.contains(k.as_str())).count();
        if hidden > 0 {
            format!(
                "删除全部 {} 条已消失记录（包含当前筛选外的 {} 条）？",
                keys.len(),
                hidden
            )
        } else {
            format!("删除 {} 条已消失的记录？", keys.len())
        }
    }

    pub fn update(&mut self, message: Message) -> Task<Message> {
        match message {
            Message::Refresh => self.start_refresh(),
            Message::Refreshed(gen, res) => {
                if gen != self.generation {
                    return Task::none();
                }
                match res {
                    Ok(items) => {
                        self.items = items;
                        self.rebuild_icon_cache();
                        self.loaded = true;
                        self.apply_filter();
                    }
                    Err(err) => self.fail(&err),
                }
                self.end(gen);
                Task::none()
            }
            Message::FilterChanged(value) => {
                self.filter_text = value;
                self.apply_filter();
                Task::none()
            }
            Message::ToggleOnlyGone => {
                self.only_gone = !self.only_gone;
                self.apply_filter();
                Task::none()
            }
            Message::FocusSearch => text_input::focus(search_id()),
            Message::ResetFilter => {
                self.filter_text.clear();
                self.only_gone = false;
                self.apply_filter();
                text_input::focus(search_id())
            }
            Message::SelectKey(key) => {
                self.selected_key = Some(key);
                Task::none()
            }
            Message::DeleteSelected => {
                if self.busy {
                    return Task::none();
                }
                let Some(item) = self.current_item().cloned() else {
                    self.status = "先在左侧点一项。".to_string();
                    return Task::none();
                };
                if !item.can_delete() {
                    self.status = "只有确认文件已消失的记录才可删除".to_string();
                    return Task::none();
                }
                let prompt = format!(
                    "删除「{}」这条记录？\n\n只去掉 Windows 记住的、文件已经不在的图标。",
                    item.confirm_name()
                );
                if !confirm_yes_no(APP_TITLE, &prompt) {
                    return Task::none();
                }
                self.start_delete(vec![item.key])
            }
            Message::DeleteGone => {
                if self.busy {
                    return Task::none();
                }
                let keys: Vec<String> = self
                    .items
                    .iter()
                    .filter(|i| i.state == Presence::Gone)
                    .map(|i| i.key.clone())
                    .collect();
                if keys.is_empty() {
                    self.status = "没有已消失的记录。".to_string();
                    return Task::none();
                }
                let prompt = self.delete_gone_confirm_text(&keys);
                if !confirm_yes_no(APP_TITLE, &prompt) {
                    return Task::none();
                }
                self.start_delete(keys)
            }
            Message::Deleted(gen, res) => {
                if gen != self.generation {
                    return Task::none();
                }
                match res {
                    Ok((plan, result, maybe_items, load_err)) => {
                        if let Some(items) = maybe_items {
                            self.items = items;
                            self.rebuild_icon_cache();
                            self.loaded = true;
                            self.apply_filter();
                        }
                        self.report_delete(&plan, &result);
                        if let Some(err) = load_err {
                            let prefix = self.status.clone();
                            self.fail(&format!("{prefix} 重新读取失败。\n{err}"));
                        }
                    }
                    Err(err) => self.fail(&format!("没有删掉。\n{err}")),
                }
                self.end(gen);
                Task::none()
            }
            Message::RestartExplorer => {
                if self.busy {
                    return Task::none();
                }
                let prompt =
                    "重开资源管理器后，任务栏才会丢掉已删的图标。打开的文件夹窗口会关掉。";
                if !confirm_yes_no(APP_TITLE, prompt) {
                    return Task::none();
                }
                let Some(gen) = self.begin() else {
                    return Task::none();
                };
                self.status = "正在重开资源管理器…".to_string();
                Task::perform(
                    async move { WinShell.restart_explorer().map_err(|e| e.to_string()) },
                    move |res| Message::ExplorerRestarted(gen, res),
                )
            }
            Message::ExplorerRestarted(gen, res) => {
                if gen != self.generation {
                    return Task::none();
                }
                match res {
                    Ok(()) => self.status = "已重开资源管理器".to_string(),
                    Err(err) => self.fail(&err),
                }
                self.end(gen);
                Task::none()
            }
        }
    }

    pub fn view(&self) -> Element<'_, Message> {
        let header = row![
            text(APP_NAME)
                .font(theme::FONT_UI)
                .size(theme::TYPE_DISPLAY)
                .color(theme::INK),
            Space::with_width(theme::CHIP_GAP),
            text(APP_NAME_ZH)
                .font(theme::FONT_CJK)
                .size(theme::TYPE_ROW_NAME)
                .color(theme::MUTED)
                .shaping(text::Shaping::Advanced),
            Space::with_width(Length::Fill),
            text(format!("v{VERSION}  ·  {APP_TAGLINE}"))
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .color(theme::FAINT)
                .shaping(text::Shaping::Advanced),
        ]
        .align_y(Vertical::Bottom)
        .padding(Padding {
            top: theme::HEAD_TOP,
            right: 0.0,
            bottom: theme::HEAD_BOTTOM,
            left: 0.0,
        });

        let top_hairline = container(Space::with_height(theme::HAIRLINE))
            .width(Length::Fill)
            .style(theme::hairline_style(false));

        let gone_count = self.gone_count();
        let refresh_btn = button(
            container(
                text("刷新")
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_BODY)
                    .shaping(text::Shaping::Advanced),
            )
            .align_x(Horizontal::Center)
            .align_y(Vertical::Center)
            .height(Length::Fill),
        )
        .height(theme::CONTROL_H)
        .padding([0.0, 16.0])
        .style(theme::accent_button)
        .on_press_maybe((!self.busy).then_some(Message::Refresh));

        let gone_chip = button(
            container(
                text(format!("已消失 · {gone_count}"))
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_CAPTION)
                    .shaping(text::Shaping::Advanced),
            )
            .align_x(Horizontal::Center)
            .align_y(Vertical::Center)
            .height(Length::Fill),
        )
        .height(theme::CONTROL_H)
        .padding([0.0, 12.0])
        .style(theme::chip_button(self.only_gone, gone_count == 0))
        .on_press(Message::ToggleOnlyGone);

        let search = container(
            text_input("筛选名称、路径或标识…", &self.filter_text)
                .id(search_id())
                .on_input(Message::FilterChanged)
                .font(theme::FONT_CJK)
                .size(theme::TYPE_BODY)
                .padding([7.0, 10.0])
                .width(236.0)
                .style(theme::search_input_style),
        )
        .height(theme::CONTROL_H)
        .align_y(Vertical::Center);

        let toolbar = row![
            refresh_btn,
            Space::with_width(Length::Fill),
            gone_chip,
            Space::with_width(theme::CHIP_GAP),
            search,
        ]
        .align_y(Vertical::Center)
        .padding([theme::TOOL_Y, 0.0]);

        let catalog = self.view_catalog();
        let spine = container(Space::with_width(theme::HAIRLINE))
            .height(Length::Fill)
            .style(theme::hairline_style(false));
        let detail = self.view_detail(gone_count);

        let book = container(
            row![
                container(catalog).width(Length::Fill).height(Length::Fill),
                spine,
                container(detail)
                    .width(theme::DETAIL_W)
                    .height(Length::Fill)
                    .padding(theme::DETAIL_PAD),
            ]
            .height(Length::Fill),
        )
        .width(Length::Fill)
        .height(Length::Fill)
        .style(theme::book_card);

        let busy_rule = container(Space::with_height(theme::HAIRLINE))
            .width(Length::Fill)
            .style(theme::hairline_style(self.busy));

        let footer = container(
            text(&self.status)
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .color(theme::FAINT)
                .shaping(text::Shaping::Advanced),
        )
        .padding(Padding {
            top: 4.0,
            right: 0.0,
            bottom: 16.0,
            left: 0.0,
        });

        let root = column![
            header,
            top_hairline,
            toolbar,
            book,
            Space::with_height(theme::LAYER_GAP),
            busy_rule,
            footer,
        ]
        .padding([0.0, theme::PAGE_PAD])
        .height(Length::Fill);

        container(root)
            .width(Length::Fill)
            .height(Length::Fill)
            .style(theme::bg_container)
            .into()
    }

    fn view_catalog(&self) -> Element<'_, Message> {
        if self.filtered_indices.is_empty() {
            let empty_msg = if !self.loaded {
                EMPTY_READY
            } else if self.items.is_empty() {
                EMPTY_NONE
            } else {
                EMPTY_FILTER
            };
            return container(
                text(empty_msg)
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_BODY)
                    .color(theme::FAINT)
                    .shaping(text::Shaping::Advanced),
            )
            .width(Length::Fill)
            .height(Length::Fill)
            .align_x(Horizontal::Center)
            .align_y(Vertical::Center)
            .into();
        }

        let mut rows_col = column![].width(Length::Fill);
        for &idx in &self.filtered_indices {
            let item = &self.items[idx];
            let is_selected = self.selected_key.as_deref() == Some(item.key.as_str());

            let indicator = container(Space::with_width(if is_selected { 3.0 } else { 0.0 }))
                .height(Length::Fill)
                .style(theme::hairline_style(is_selected));

            let name_display = clip_chars(&item.name, 72);
            let pair_display = clip_chars(&item.list_pair(), 96);

            let left_text = container(
                column![
                    text(name_display)
                        .font(if is_selected {
                            theme::FONT_CJK_BOLD
                        } else {
                            theme::FONT_CJK
                        })
                        .size(theme::TYPE_ROW_NAME)
                        .color(theme::INK)
                        .wrapping(text::Wrapping::None)
                        .shaping(text::Shaping::Advanced),
                    text(pair_display)
                        .font(theme::FONT_MONO)
                        .size(theme::TYPE_MONO)
                        .color(theme::MUTED)
                        .wrapping(text::Wrapping::None)
                        .shaping(text::Shaping::Advanced),
                ]
                .spacing(3.0)
                .width(Length::Fill),
            )
            .width(Length::Fill)
            .clip(true);

            let state_label = container(
                text(item.state.label())
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_CAPTION)
                    .color(theme::state_color(item.state))
                    .wrapping(text::Wrapping::None)
                    .shaping(text::Shaping::Advanced),
            )
            .width(theme::STATE_COL_W)
            .align_x(Horizontal::Right)
            .align_y(Vertical::Center);

            let left_pad = if is_selected { 17.0 } else { 20.0 };
            let row_content = row![
                indicator,
                Space::with_width(left_pad),
                left_text,
                Space::with_width(12.0),
                state_label,
                Space::with_width(16.0),
            ]
            .align_y(Vertical::Center)
            .height(theme::ROW_H);

            let row_btn = button(row_content)
                .width(Length::Fill)
                .padding(0)
                .style(theme::catalog_row_button(is_selected))
                .on_press(Message::SelectKey(item.key.clone()));

            rows_col = rows_col.push(row_btn);
            if !is_selected {
                rows_col = rows_col.push(
                    container(
                        container(Space::with_height(theme::HAIRLINE))
                            .width(Length::Fill)
                            .style(theme::hairline_style(false)),
                    )
                    .padding(Padding {
                        top: 0.0,
                        right: 16.0,
                        bottom: 0.0,
                        left: 20.0,
                    })
                    .width(Length::Fill),
                );
            }
        }

        scrollable(rows_col)
            .direction(scrollable::Direction::Vertical(
                scrollable::Scrollbar::new()
                    .width(theme::SCROLLBAR_W)
                    .scroller_width(theme::SCROLLBAR_W),
            ))
            .style(theme::quiet_scrollable)
            .width(Length::Fill)
            .height(Length::Fill)
            .into()
    }

    fn view_detail(&self, gone_count: usize) -> Element<'_, Message> {
        let Some(item) = self.current_item() else {
            return column![
                text("未选择")
                    .font(theme::FONT_CJK_BOLD)
                    .size(theme::TYPE_TITLE)
                    .color(theme::INK)
                    .shaping(text::Shaping::Advanced),
                Space::with_height(8.0),
                text("从左侧点选一项")
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_CAPTION)
                    .color(theme::FAINT)
                    .shaping(text::Shaping::Advanced),
            ]
            .width(Length::Fill)
            .height(Length::Fill)
            .into();
        };

        let mut title_row = row![
            text(&item.name)
                .font(theme::FONT_CJK_BOLD)
                .size(theme::TYPE_TITLE)
                .color(theme::INK)
                .width(Length::Fill)
                .wrapping(text::Wrapping::WordOrGlyph)
                .shaping(text::Shaping::Advanced),
        ]
        .align_y(Vertical::Top)
        .spacing(theme::TOOL_GAP);

        if let Some(handle) = self.icon_handles.get(&item.key) {
            title_row = title_row.push(
                image(handle.clone())
                    .width(Length::Fixed(36.0))
                    .height(Length::Fixed(36.0)),
            );
        }

        let path_display = if item.path.is_empty() {
            "路径未知"
        } else {
            item.path.as_str()
        };

        let info_block = column![
            title_row,
            Space::with_height(theme::TOOL_GAP),
            text("通知区图标")
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .color(theme::FAINT)
                .shaping(text::Shaping::Advanced),
            Space::with_height(4.0),
            text(path_display)
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .color(theme::MUTED)
                .wrapping(text::Wrapping::WordOrGlyph)
                .shaping(text::Shaping::Advanced),
            Space::with_height(theme::LAYER_GAP),
            container(Space::with_height(theme::HAIRLINE))
                .width(Length::Fill)
                .style(theme::hairline_style(false)),
            Space::with_height(theme::LAYER_GAP),
            row![
                text("状态")
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_CAPTION)
                    .color(theme::FAINT)
                    .width(40.0)
                    .shaping(text::Shaping::Advanced),
                text(item.state.label())
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_BODY)
                    .color(theme::state_color(item.state))
                    .shaping(text::Shaping::Advanced),
            ]
            .align_y(Vertical::Center),
            Space::with_height(theme::TOOL_GAP),
            row![
                text("标识")
                    .font(theme::FONT_CJK)
                    .size(theme::TYPE_CAPTION)
                    .color(theme::FAINT)
                    .width(40.0)
                    .shaping(text::Shaping::Advanced),
                text(item.identity_text())
                    .font(theme::FONT_MONO)
                    .size(theme::TYPE_MONO_DETAIL)
                    .color(theme::INK)
                    .width(Length::Fill)
                    .wrapping(text::Wrapping::WordOrGlyph)
                    .shaping(text::Shaping::Advanced),
            ]
            .align_y(Vertical::Top),
        ]
        .width(Length::Fill);

        let info_scroll = scrollable(info_block)
            .direction(scrollable::Direction::Vertical(
                scrollable::Scrollbar::new()
                    .width(theme::SCROLLBAR_W)
                    .scroller_width(theme::SCROLLBAR_W),
            ))
            .style(theme::quiet_scrollable)
            .width(Length::Fill)
            .height(Length::Fill);

        let can_del = item.can_delete() && !self.busy;
        let can_del_gone = gone_count > 0 && !self.busy;

        let btn_gone = button(
            text("删除已消失")
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .shaping(text::Shaping::Advanced),
        )
        .padding([6.0, 0.0])
        .style(theme::ghost_button(false, can_del_gone))
        .on_press_maybe(can_del_gone.then_some(Message::DeleteGone));

        let btn_restart = button(
            text("重开资源管理器")
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .shaping(text::Shaping::Advanced),
        )
        .padding([6.0, 0.0])
        .style(theme::ghost_button(false, !self.busy))
        .on_press_maybe((!self.busy).then_some(Message::RestartExplorer));

        let btn_delete = button(
            text("删除记录")
                .font(theme::FONT_CJK)
                .size(theme::TYPE_CAPTION)
                .shaping(text::Shaping::Advanced),
        )
        .padding([6.0, 0.0])
        .style(theme::ghost_button(true, can_del))
        .on_press_maybe(can_del.then_some(Message::DeleteSelected));

        let actions = column![
            Space::with_height(theme::LAYER_GAP),
            container(Space::with_height(theme::HAIRLINE))
                .width(Length::Fill)
                .style(theme::hairline_style(false)),
            Space::with_height(theme::TOOL_GAP),
            row![btn_gone, Space::with_width(theme::SECONDARY_GAP), btn_restart],
            Space::with_height(4.0),
            row![Space::with_width(Length::Fill), btn_delete],
        ]
        .width(Length::Fill);

        column![info_scroll, actions]
            .width(Length::Fill)
            .height(Length::Fill)
            .into()
    }
}
