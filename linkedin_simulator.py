"""
LinkedIn System Architecture & Data Structures (DSA) Simulator  v3.0
GPU-Accelerated 240 FPS Desktop Application powered by Python + Flet.


Tabs:
  1. Network   — Undirected Graph (Adjacency List + Hash Sets)
  2. Feed      — Max-Heap Priority Queue (Complete Binary Tree)
  3. Messaging — FIFO Queue (Doubly-Linked List / collections.deque)
  4. Search    — Trie / Prefix Tree (Typeahead Auto-Complete)
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import flet as ft

from dsa_engine import (
    COLOR_BLUE,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_PURPLE,
    COLOR_YELLOW,
    ENGINE_BG,
    ENGINE_BORDER,
    ENGINE_CARD,
    ENGINE_CARD_ALT,
    LI_BG,
    LI_BLUE,
    LI_BORDER,
    LI_BORDER_SUBTLE,
    LI_CARD_BG,
    LI_DARK_BLUE,
    LI_GREEN,
    LI_INPUT_BORDER,
    LI_LIGHT_BLUE,
    LI_SECTION_BG,
    LI_TEXT_MAIN,
    LI_TEXT_MUTED,
    TEXT_BRIGHT,
    TEXT_DIM,
    GraphNetwork,
    HighResTimerScope,
    MaxHeapFeed,
    MessagingQueue,
    SearchTrie,
    with_alpha,
)
from visualizer_canvas import VisualizerEngine


def _resolve_assets_dir() -> Path:
    """Resolve the bundled or local assets directory across source and PyInstaller runs."""
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base_dir / "assets"


class LinkedInDSASimulatorApp:
    """Split-screen LinkedIn Product UI + 240 FPS Cyber Visualizer Engine."""

    TAB_KEYS = ("network", "feed", "messaging", "search")
    FPS_OPTIONS = (240, 144, 120, 60)

    def __init__(self, page: ft.Page):
        self.page = page
        self._timer_scope = HighResTimerScope(period_ms=1)
        self._timer_scope.enable()

        # Core DSA Engines
        self.graph_engine = GraphNetwork()
        self.feed_engine = MaxHeapFeed()
        self.messaging_engine = MessagingQueue()
        self.trie_engine = SearchTrie()

        self.current_tab: str = "network"
        self.op_counter: int = 0
        self._fps_idx: int = 0
        self._left_panel_width: float = 475.0
        self._selected_heap_idx: int | None = None

        self._configure_page()
        self._init_shared_hud_refs()

        self.visualizer = VisualizerEngine(
            page=self.page,
            graph_engine=self.graph_engine,
            feed_engine=self.feed_engine,
            messaging_engine=self.messaging_engine,
            trie_engine=self.trie_engine,
            on_status=self._set_status,
            on_fps_sample=self._on_fps_sample,
            on_hitbox_click=self._on_hitbox_click,
        )
        self._build_layout()
        self._switch_tab_view("network")

    # --------------------------------------------------------------------------
    # Page Setup & Lifecycle
    # --------------------------------------------------------------------------
    def _configure_page(self):
        self.page.title = "LinkedIn System Architecture & Data Structures Simulator  v3.0"
        self.page.bgcolor = LI_BG
        self.page.padding = 0
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.theme = ft.Theme(
            color_scheme_seed=LI_BLUE,
            font_family="Segoe UI",
        )
        self.page.window.width = 1280
        self.page.window.height = 780
        self.page.window.min_width = 1080
        self.page.window.min_height = 660
        icon_path = _resolve_assets_dir() / "logo.ico"
        if icon_path.is_file():
            self.page.window.icon = str(icon_path)
        self.page.on_keyboard_event = self._on_keyboard_event
        self.page.on_close = self._on_close

    def _on_close(self, _e=None):
        self.visualizer.dispose()
        self._timer_scope.disable()

    def _on_keyboard_event(self, e: ft.KeyboardEvent):
        self.visualizer.set_shift_down(bool(e.shift))

    # --------------------------------------------------------------------------
    # UI Component Factories (Consistent LinkedIn Design Language)
    # --------------------------------------------------------------------------
    def _make_pill(self, text: str, bg: str, fg: str, border: str | None = None) -> ft.Container:
        return ft.Container(
            content=ft.Text(text, size=11, weight=ft.FontWeight.BOLD, color=fg),
            bgcolor=bg,
            border=ft.Border.all(1, border) if border else None,
            border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.symmetric(horizontal=9, vertical=3),
            animate=ft.Animation(180, ft.AnimationCurve.EASE_OUT_CUBIC),
        )

    def _make_card_section(
        self,
        title: str,
        controls: list[ft.Control],
        accent_color: str = LI_TEXT_MAIN,
        right_badge: ft.Control | None = None,
    ) -> ft.Container:
        header_row = [
            ft.Text(title, size=12.5, weight=ft.FontWeight.BOLD, color=accent_color, expand=True)
        ]
        if right_badge is not None:
            header_row.append(right_badge)

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(controls=header_row, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Divider(height=1, thickness=1, color=LI_BORDER_SUBTLE),
                    *controls,
                ],
                spacing=8,
                tight=True,
            ),
            bgcolor=LI_CARD_BG,
            border=ft.Border.all(1, LI_BORDER),
            border_radius=ft.BorderRadius.all(10),
            padding=ft.Padding.all(12),
            shadow=ft.BoxShadow(
                blur_radius=6,
                color=with_alpha("#0F172A", 0.04),
                offset=(0, 2),
            ),
        )

    def _make_dsa_card(self, title: str, lines: list[str], accent: str = LI_BLUE) -> ft.Container:
        border_map = {
            COLOR_PURPLE: "#E9D5FF",
            LI_GREEN: "#BBF7D0",
            LI_BLUE: "#DBEAFE",
        }

        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(width=4, bgcolor=accent, border_radius=ft.BorderRadius.all(2)),
                    ft.Column(
                        controls=[
                            ft.Text(f"◆  {title}", size=12, weight=ft.FontWeight.BOLD, color=accent),
                            ft.Text("\n".join(lines), size=11, color=LI_TEXT_MUTED),
                        ],
                        spacing=3,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            bgcolor=LI_SECTION_BG,
            border=ft.Border.all(1, border_map.get(accent, "#DBEAFE")),
            border_radius=ft.BorderRadius.all(8),
            padding=ft.Padding.all(10),
        )

    @staticmethod
    def _outline_borders() -> dict[ft.ControlState, ft.OutlineInputBorder]:
        return {
            ft.ControlState.DEFAULT: ft.OutlineInputBorder(
                border_radius=ft.BorderRadius.all(8),
                side=ft.BorderSide(1.0, LI_INPUT_BORDER),
            ),
            ft.ControlState.FOCUSED: ft.OutlineInputBorder(
                border_radius=ft.BorderRadius.all(8),
                side=ft.BorderSide(1.5, LI_BLUE),
            ),
        }

    def _make_textfield(
        self,
        hint: str = "",
        value: str = "",
        multiline: bool = False,
        min_lines: int = 1,
        max_lines: int = 1,
        on_submit=None,
        on_change=None,
        expand: bool = False,
        width: float | None = None,
        shift_enter: bool = False,
    ) -> ft.TextField:
        return ft.TextField(
            value=value,
            hint_text=hint,
            hint_style=ft.TextStyle(size=12.5, color="#94A3B8"),
            text_style=ft.TextStyle(size=13, color=LI_TEXT_MAIN),
            multiline=multiline,
            min_lines=min_lines,
            max_lines=max_lines,
            shift_enter=shift_enter,
            dense=True,
            filled=True,
            fill_color="#FFFFFF",
            border=self._outline_borders(),
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=9),
            on_submit=on_submit,
            on_change=on_change,
            expand=expand,
            width=width,
        )

    def _make_dropdown(self, options: list[str], value: str, on_select=None, expand: bool = True) -> ft.Dropdown:
        return ft.Dropdown(
            value=value,
            options=[ft.DropdownOption(key=o, text=o) for o in options],
            on_select=on_select,
            dense=True,
            filled=True,
            fill_color="#FFFFFF",
            border=self._outline_borders(),
            text_size=12.5,
            color=LI_TEXT_MAIN,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            expand=expand,
        )

    def _make_btn(self, label: str, bg: str, fg: str = "#FFFFFF", on_click=None, icon=None, expand: bool = False) -> ft.FilledButton:
        return ft.FilledButton(
            content=label,
            icon=icon,
            bgcolor=bg,
            color=fg,
            on_click=on_click,
            expand=expand,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=12, vertical=10),
                text_style=ft.TextStyle(size=12, weight=ft.FontWeight.BOLD),
            ),
        )

    def _show_toast(self, message: str, color: str = LI_TEXT_MAIN):
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color="#FFFFFF", weight=ft.FontWeight.W_600),
                bgcolor=color,
                duration=2200,
            )
        )

    # --------------------------------------------------------------------------
    # Shared HUD & Layout Assembly
    # --------------------------------------------------------------------------
    def _init_shared_hud_refs(self):
        self.hud_title = ft.Text(
            "GRAPH  ·  ADJACENCY LIST",
            size=13,
            weight=ft.FontWeight.BOLD,
            font_family="Consolas",
            color=COLOR_BLUE,
            expand=True,
        )
        self.hud_complexity = ft.Text(
            "Mutuals: O(min(deg(u), deg(v)))",
            size=11.5,
            weight=ft.FontWeight.BOLD,
            font_family="Consolas",
            color=TEXT_BRIGHT,
        )
        self.hud_stats_lbl = ft.Text(
            "V=8  ·  E=14  ·  ops=0",
            size=11.5,
            weight=ft.FontWeight.BOLD,
            font_family="Consolas",
            color=COLOR_CYAN,
            expand=True,
        )
        self.hud_struct_lbl = ft.Text(
            "dict[str, set[str]]  |  Space O(V + E)",
            size=11,
            font_family="Consolas",
            color=TEXT_DIM,
        )
        self.fps_text = ft.Text(
            "240 Hz  ·  4.2ms",
            size=11,
            weight=ft.FontWeight.BOLD,
            font_family="Consolas",
            color=COLOR_GREEN,
        )
        self.fps_pill = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.BOLT, size=14, color=COLOR_GREEN),
                    self.fps_text,
                ],
                spacing=4,
                tight=True,
            ),
            bgcolor="#052E16",
            border=ft.Border.all(1, with_alpha(COLOR_GREEN, 0.6)),
            border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.symmetric(horizontal=9, vertical=3),
            tooltip="Click to cycle frame-rate cap (240 / 144 / 120 / 60 Hz)",
            on_click=self._cycle_fps_cap,
            ink=True,
        )
        self.status_lbl = ft.Text(
            "▸  Engine ready (240 FPS GPU pipeline). Awaiting interaction.",
            size=12,
            color="#E2E8F0",
            expand=True,
        )

    def _cycle_fps_cap(self, _e=None):
        self._fps_idx = (self._fps_idx + 1) % len(self.FPS_OPTIONS)
        target = self.FPS_OPTIONS[self._fps_idx]
        self.visualizer.set_target_fps(target)
        self.fps_text.value = f"{target} Hz  ·  {1000.0 / target:.1f}ms"
        self.fps_pill.update()
        self._set_status(f"▸  Render target set to {target} FPS ({1000.0 / target:.2f}ms frame budget).")

    def _on_fps_sample(self, fps: float, avg_ms: float):
        target = self.FPS_OPTIONS[self._fps_idx]
        self.fps_text.value = f"{fps:0.0f}/{target} FPS · {avg_ms:.2f}ms"
        try:
            self.fps_pill.update()
        except Exception:
            pass

    def _set_status(self, msg: str):
        if self.status_lbl.value == msg:
            return
        self.status_lbl.value = msg
        try:
            self.status_lbl.update()
        except Exception:
            pass
    def _inc_ops(self):
        self.op_counter += 1

    def _update_hud_metadata(self, tab: str):
        if tab == "network":
            v = len(self.graph_engine.adj)
            e = self.graph_engine.edge_count()
            self.hud_title.value = "GRAPH  ·  ADJACENCY LIST"
            self.hud_title.color = COLOR_BLUE
            self.hud_complexity.value = "Mutuals: O(min(deg(u), deg(v)))"
            self.hud_stats_lbl.value = f"V={v}  ·  E={e}  ·  ops={self.op_counter}"
            self.hud_struct_lbl.value = "dict[str, set[str]]  |  Space O(V + E)"
        elif tab == "feed":
            n = len(self.feed_engine.tree_nodes)
            d = self.feed_engine.depth()
            self.hud_title.value = "MAX-HEAP  ·  PRIORITY QUEUE"
            self.hud_title.color = COLOR_PURPLE
            self.hud_complexity.value = "Push/Pop: O(log N)  ·  Peek: O(1)"
            self.hud_stats_lbl.value = f"N={n}  ·  depth={d}  ·  ops={self.op_counter}"
            self.hud_struct_lbl.value = "heapq (inverted) + tree_nodes[]"
        elif tab == "messaging":
            q = len(self.messaging_engine.queue)
            d_cnt = len(self.messaging_engine.delivered_history)
            self.hud_title.value = "FIFO QUEUE  ·  DOUBLY-LINKED DEQUE"
            self.hud_title.color = COLOR_GREEN
            self.hud_complexity.value = "Enqueue/Dequeue: O(1)"
            self.hud_stats_lbl.value = f"buffered={q}  ·  delivered={d_cnt}  ·  ops={self.op_counter}"
            self.hud_struct_lbl.value = "collections.deque (block linked list)"
        elif tab == "search":
            tn = self.trie_engine.total_nodes()
            md = self.trie_engine.max_depth()
            self.hud_title.value = "TRIE  ·  PREFIX TREE TYPEAHEAD"
            self.hud_title.color = COLOR_YELLOW
            self.hud_complexity.value = "Lookup: O(L)  ·  L = len(query)"
            self.hud_stats_lbl.value = f"nodes={tn}  ·  max_depth={md}  ·  ops={self.op_counter}"
            self.hud_struct_lbl.value = "TrieNode { children: dict[str, TrieNode] }"

        for ctrl in (self.hud_title, self.hud_complexity, self.hud_stats_lbl, self.hud_struct_lbl):
            try:
                ctrl.update()
            except Exception:
                pass

    def _build_brand_mark(self) -> ft.Control:
        fallback_badge = ft.Container(
            content=ft.Text("in", size=17, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
            width=36,
            height=36,
            bgcolor=LI_BLUE,
            border_radius=ft.BorderRadius.all(8),
            alignment=ft.Alignment.CENTER,
        )
        logo_path = _resolve_assets_dir() / "logo.png"
        if not logo_path.is_file():
            return fallback_badge
        return ft.Container(
            content=ft.Image(
                src="logo.png",
                width=36,
                height=36,
                fit=ft.BoxFit.COVER,
                border_radius=ft.BorderRadius.all(8),
                semantics_label="LinkStructure DSA Visualizer Logo",
                error_content=fallback_badge,
            ),
            width=36,
            height=36,
            border_radius=ft.BorderRadius.all(8),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )

    def _build_layout(self):
        header_card = ft.Container(
            content=ft.Row(
                controls=[
                    self._build_brand_mark(),
                    ft.Column(
                        controls=[
                            ft.Text("LinkedIn System Architecture", size=15, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN),
                            ft.Text("GPU-Accelerated 240 FPS DSA Demonstrator", size=11, color=LI_TEXT_MUTED),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    self._make_pill("v3.0 · 240Hz", LI_LIGHT_BLUE, LI_BLUE),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=LI_CARD_BG,
            border=ft.Border.all(1, LI_BORDER),
            border_radius=ft.BorderRadius.all(10),
            padding=ft.Padding.symmetric(horizontal=12, vertical=9),
        )

        self.tabs_ctrl = ft.Tabs(
            length=4,
            selected_index=0,
            animation_duration=180,
            on_change=self._on_tab_changed,
            expand=True,
            content=ft.Column(
                expand=True,
                spacing=6,
                controls=[
                    ft.TabBar(
                        scrollable=False,
                        indicator_color=LI_BLUE,
                        indicator_thickness=3.0,
                        label_color=LI_BLUE,
                        unselected_label_color=LI_TEXT_MUTED,
                        divider_color=LI_BORDER,
                        tabs=[
                            ft.Tab(label="Network", icon=ft.Icons.HUB),
                            ft.Tab(label="Feed", icon=ft.Icons.DYNAMIC_FEED),
                            ft.Tab(label="Messaging", icon=ft.Icons.CHAT_BUBBLE_OUTLINE),
                            ft.Tab(label="Search", icon=ft.Icons.SEARCH),
                        ],
                    ),
                    ft.TabBarView(
                        expand=True,
                        controls=[
                            self._build_network_tab(),
                            self._build_feed_tab(),
                            self._build_messaging_tab(),
                            self._build_search_tab(),
                        ],
                    ),
                ],
            ),
        )

        self.left_panel = ft.Container(
            content=ft.Column(
                controls=[header_card, self.tabs_ctrl],
                spacing=8,
                expand=True,
            ),
            width=self._left_panel_width,
            padding=ft.Padding.only(left=10, top=10, bottom=10),
        )

        self._splitter_grip = ft.Container(
            width=3,
            height=42,
            bgcolor="#CBD5E1",
            border_radius=ft.BorderRadius.all(3),
            animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT_CUBIC),
        )
        splitter = ft.GestureDetector(
            content=ft.Container(
                content=self._splitter_grip,
                width=10,
                alignment=ft.Alignment.CENTER,
            ),
            mouse_cursor=ft.MouseCursor.RESIZE_LEFT_RIGHT,
            on_enter=self._on_splitter_enter,
            on_exit=self._on_splitter_exit,
            on_horizontal_drag_update=self._on_splitter_drag,
        )

        right_panel = ft.Container(
            content=ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                self.hud_title,
                                self.fps_pill,
                                ft.Container(
                                    content=self.hud_complexity,
                                    bgcolor="#0F172A",
                                    border=ft.Border.all(1, ENGINE_BORDER),
                                    border_radius=ft.BorderRadius.all(8),
                                    padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                                ),
                            ],
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        bgcolor=ENGINE_CARD,
                        padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                    ),
                    ft.Divider(height=1, thickness=1, color=ENGINE_BORDER),
                    ft.Container(
                        content=ft.Row(
                            controls=[self.hud_stats_lbl, self.hud_struct_lbl],
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        bgcolor=ENGINE_CARD_ALT,
                        padding=ft.Padding.symmetric(horizontal=14, vertical=5),
                    ),
                    ft.Divider(height=1, thickness=1, color=ENGINE_BORDER),
                    ft.Container(
                        content=self.visualizer.gesture,
                        bgcolor=ENGINE_BG,
                        expand=True,
                    ),
                    ft.Divider(height=1, thickness=1, color=ENGINE_BORDER),
                    ft.Container(
                        content=self.status_lbl,
                        bgcolor=ENGINE_CARD,
                        padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                    ),
                ],
            ),
            bgcolor=ENGINE_BG,
            border=ft.Border.all(1, ENGINE_BORDER),
            border_radius=ft.BorderRadius.all(10),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            margin=ft.Margin.only(right=10, top=10, bottom=10),
            expand=True,
        )

        self.page.add(
            ft.Row(
                controls=[self.left_panel, splitter, right_panel],
                spacing=0,
                expand=True,
            )
        )

    def _on_splitter_enter(self, _e):
        self._splitter_grip.bgcolor = LI_BLUE
        self._splitter_grip.update()

    def _on_splitter_exit(self, _e):
        self._splitter_grip.bgcolor = "#CBD5E1"
        self._splitter_grip.update()

    def _on_splitter_drag(self, e: ft.DragUpdateEvent):
        total_w = float(self.page.width or 1280.0)
        delta = float(e.local_delta.x if e.local_delta else (e.primary_delta or 0.0))
        min_w = 420.0
        max_w = max(min_w + 40.0, total_w - 460.0)
        self._left_panel_width = max(min_w, min(max_w, self._left_panel_width + delta))
        self.left_panel.width = self._left_panel_width
        self.left_panel.update()

    def _on_tab_changed(self, e):
        idx = int(e.control.selected_index)
        self._switch_tab_view(self.TAB_KEYS[idx])

    def _switch_tab_view(self, tab: str):
        self.current_tab = tab
        self.visualizer.current_tab = tab
        self.visualizer.cancel_active_animation(run_finalize=False)
        self.visualizer.stop_pulse()
        self.visualizer.last_mutual_data = None
        self.visualizer.last_trie_data = None
        self._selected_heap_idx = None
        self.visualizer.selected_heap_idx = None
        self._update_hud_metadata(tab)

        if tab == "network":
            self._set_status("▸  Graph view active. Click nodes or select two members to inspect mutuals.")
            self.visualizer.draw_graph()
        elif tab == "feed":
            self._refresh_top_post_card()
            self._set_status("▸  Complete binary tree + array view. Root = max engagement score.")
            self.visualizer.draw_heap_tree()
        elif tab == "messaging":
            self._set_status("▸  Horizontal FIFO pipeline. First in, first out in strict O(1).")
            self.visualizer.draw_messaging_pipeline()
        elif tab == "search":
            self._set_status("▸  Tidy Trie view. Type to trace O(L) prefix traversal in real time.")
            raw = (self.search_entry.value or "") if hasattr(self, "search_entry") else ""
            q = "" if not raw.strip() else raw.lstrip()
            self.visualizer.draw_trie_tree(query=q)

    def _on_hitbox_click(self, kind: str, payload, shift: bool):
        if kind == "graph_node" and self.current_tab == "network":
            cur_a = self.combo_user_a.value or ""
            cur_b = self.combo_user_b.value or ""
            if shift:
                if payload == cur_a and cur_b:
                    self.combo_user_a.value = cur_b
                    self.conn_user_a.value = cur_b
                self.combo_user_b.value = payload
                self.conn_user_b.value = payload
            else:
                if payload == cur_b and cur_a:
                    self.combo_user_a.value = payload
                    self.combo_user_b.value = cur_a
                    self.conn_user_a.value = payload
                    self.conn_user_b.value = cur_a
                else:
                    self.combo_user_a.value = payload
                    self.conn_user_a.value = payload
            self._safe_update_controls(self.combo_user_a, self.combo_user_b, self.conn_user_a, self.conn_user_b)
            self._update_connection_badge()
            self._refresh_network_inspector()
            self.on_check_mutuals()
        elif kind == "heap_node" and self.current_tab == "feed":
            idx, post = payload
            self._selected_heap_idx = idx
            self.visualizer.selected_heap_idx = idx
            self.served_lbl.value = f"Selected [#{idx}] {post.author}  ·  Score {post.score}\n\"{post.content}\""
            self._refresh_top_post_card(update_ui=True, keep_served=True)
            self._set_status(f"▸  Inspecting Heap index [{idx}]: {post.author} (Score {post.score}).")
            if not self.visualizer.is_animating:
                self.visualizer.draw_heap_tree(highlight_idx=idx, highlight_color=COLOR_CYAN)
        elif kind == "msg_card" and self.current_tab == "messaging":
            msg = payload
            self._set_status(f"▸  Packet #{msg.msg_id} ({msg.sender}, {msg.timestamp}): \"{msg.text}\"")
        elif kind == "trie_node" and self.current_tab == "search":
            prefix = payload
            if prefix == "":
                self.on_clear_search()
            elif prefix is not None:
                self._set_search(prefix)

    @staticmethod
    def _safe_update_controls(*controls):
        for c in controls:
            try:
                c.update()
            except Exception:
                pass

    # ==========================================================================
    # 1. NETWORK TAB
    # ==========================================================================
    def _build_network_tab(self) -> ft.Control:
        users = self.graph_engine.get_users()
        default_a = "Satya Nadella" if "Satya Nadella" in users else (users[0] if users else "")
        default_b = "Demis Hassabis" if "Demis Hassabis" in users else (users[1] if len(users) > 1 else "")

        self.new_user_entry = self._make_textfield("e.g. Ada Lovelace", on_submit=lambda _: self.on_add_user(), expand=True)
        self.new_role_entry = self._make_textfield("e.g. AI Researcher", on_submit=lambda _: self.on_add_user(), expand=True)

        add_card = self._make_card_section(
            "+  Add Network Member",
            accent_color=LI_BLUE,
            controls=[
                ft.Row(
                    controls=[
                        ft.Column([ft.Text("Member Name", size=11, weight=ft.FontWeight.BOLD, color=LI_TEXT_MUTED), self.new_user_entry], spacing=3, expand=True),
                        ft.Column([ft.Text("Headline / Role", size=11, weight=ft.FontWeight.BOLD, color=LI_TEXT_MUTED), self.new_role_entry], spacing=3, expand=True),
                    ],
                    spacing=8,
                ),
                self._make_btn("+ Add Member", LI_GREEN, on_click=lambda _: self.on_add_user(), icon=ft.Icons.ADD, expand=True),
            ],
        )

        self.conn_status_badge = self._make_pill("Connected ✓", "#DCFCE7", "#166534")
        self.conn_user_a = self._make_dropdown(users, default_a, on_select=lambda _: self._update_connection_badge())
        self.conn_user_b = self._make_dropdown(users, default_b, on_select=lambda _: self._update_connection_badge())

        conn_card = self._make_card_section(
            "Manage Connections",
            right_badge=self.conn_status_badge,
            controls=[
                ft.Row(
                    controls=[
                        self.conn_user_a,
                        ft.Text("↔", size=15, weight=ft.FontWeight.BOLD, color=LI_BLUE),
                        self.conn_user_b,
                    ],
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    controls=[
                        self._make_btn("Link", LI_BLUE, on_click=lambda _: self.on_add_connection(), icon=ft.Icons.LINK, expand=True),
                        self._make_btn("Unlink", "#E2E8F0", fg=LI_TEXT_MAIN, on_click=lambda _: self.on_remove_connection(), icon=ft.Icons.LINK_OFF, expand=True),
                        self._make_btn("Remove", "#DC2626", on_click=lambda _: self.on_remove_user(), icon=ft.Icons.DELETE_OUTLINE, expand=True),
                    ],
                    spacing=6,
                ),
            ],
        )

        self.combo_user_a = self._make_dropdown(users, default_a, on_select=lambda _: self._refresh_network_inspector())
        self.combo_user_b = self._make_dropdown(users, default_b, on_select=lambda _: self._refresh_network_inspector())

        quick_chips = []
        for u1, u2 in [("Satya Nadella", "Demis Hassabis"), ("Sundar Pichai", "Sam Altman"), ("Geoffrey Hinton", "Yann LeCun")]:
            quick_chips.append(
                ft.Container(
                    content=ft.Text(f"{u1.split()[0]} & {u2.split()[0]}", size=11, weight=ft.FontWeight.BOLD, color=LI_DARK_BLUE),
                    bgcolor="#EFF6FF",
                    border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=9, vertical=5),
                    on_click=lambda _e, a=u1, b=u2: self._quick_pair(a, b),
                    ink=True,
                )
            )

        mut_card = self._make_card_section(
            "Inspect Mutual Connections",
            controls=[
                ft.Row([ft.Text("Member A", size=12, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN, width=68), self.combo_user_a], spacing=8),
                ft.Row([ft.Text("Member B", size=12, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN, width=68), self.combo_user_b], spacing=8),
                ft.Row(
                    controls=[
                        self._make_btn("Check Mutual Connections", LI_BLUE, on_click=lambda _: self.on_check_mutuals(), expand=True),
                        self._make_btn("Swap", "#E2E8F0", fg=LI_TEXT_MAIN, on_click=lambda _: self._swap_mutual_members(), icon=ft.Icons.SWAP_HORIZ),
                    ],
                    spacing=6,
                ),
                ft.Row([ft.Text("Quick:", size=11, weight=ft.FontWeight.BOLD, color=LI_TEXT_MUTED), *quick_chips], spacing=5, wrap=True),
            ],
        )

        self.mutual_count_badge = self._make_pill("Idle", "#F1F5F9", LI_TEXT_MUTED)
        self.mutual_result_lbl = ft.Text("", size=12, color=LI_TEXT_MAIN)
        self.mutual_tags_wrap = ft.Row(controls=[], wrap=True, spacing=6, run_spacing=6)

        res_card = self._make_card_section(
            "Inspector & Mutual Results",
            right_badge=self.mutual_count_badge,
            controls=[self.mutual_result_lbl, self.mutual_tags_wrap],
        )

        dsa_card = self._make_dsa_card(
            "Adjacency List with Hash Sets",
            [
                "• dict[str, set[str]]  ->  O(1) neighbor lookup",
                "• Mutuals: set intersection adj[A] & adj[B]",
                "• Time: O(min(deg(A), deg(B)))  |  Space: O(V + E)",
            ],
            accent=LI_BLUE,
        )

        self._update_connection_badge(update_ui=False)
        self._refresh_network_inspector(update_ui=False)

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("Manage Network & Mutual Connections", size=15, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN),
                    ft.Text("Add or remove members, link profiles, and inspect O(min(deg)) intersections.", size=12, color=LI_TEXT_MUTED),
                    add_card,
                    conn_card,
                    mut_card,
                    res_card,
                    dsa_card,
                ],
                spacing=10,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.only(right=4, top=4, bottom=8),
        )

    def _update_connection_badge(self, update_ui: bool = True):
        u = self.conn_user_a.value or ""
        v = self.conn_user_b.value or ""
        lbl = self.conn_status_badge.content
        if not u or not v or u == v:
            lbl.value = "Pick Pair"
            lbl.color = LI_TEXT_MUTED
            self.conn_status_badge.bgcolor = "#F1F5F9"
        elif self.graph_engine.has_connection(u, v):
            lbl.value = "Connected ✓"
            lbl.color = "#166534"
            self.conn_status_badge.bgcolor = "#DCFCE7"
        else:
            lbl.value = "Not Linked"
            lbl.color = "#92400E"
            self.conn_status_badge.bgcolor = "#FEF3C7"
        if update_ui:
            self._safe_update_controls(self.conn_status_badge)

    def _refresh_network_inspector(self, update_ui: bool = True):
        u1 = self.combo_user_a.value or ""
        u2 = self.combo_user_b.value or ""
        lines = []
        for tag, u in (("A", u1), ("B", u2)):
            if u and u in self.graph_engine.adj:
                role = self.graph_engine.roles.get(u, "LinkedIn Member")
                deg = len(self.graph_engine.adj[u])
                lines.append(f"{tag}: {u}  ·  {role} ({deg} links)")
        if not lines:
            lines.append("Select Member A and Member B or click nodes on the graph.")
        self.mutual_result_lbl.value = "\n".join(lines)
        self.mutual_count_badge.content.value = "Idle"
        self.mutual_count_badge.content.color = LI_TEXT_MUTED
        self.mutual_count_badge.bgcolor = "#F1F5F9"
        self.mutual_tags_wrap.controls = []
        if update_ui:
            self._safe_update_controls(self.mutual_result_lbl, self.mutual_count_badge, self.mutual_tags_wrap)

    def _refresh_user_combos(self):
        users = self.graph_engine.get_users()
        opts = [ft.DropdownOption(key=u, text=u) for u in users]
        for dd in (self.combo_user_a, self.combo_user_b, self.conn_user_a, self.conn_user_b):
            dd.options = list(opts)
            if dd.value not in users:
                dd.value = users[0] if users else ""

        if hasattr(self, "feed_author"):
            merged = list(dict.fromkeys(users + ["Alex Morgan", "Sarah Connor", "Indrajit (Student)"]))
            self.feed_author.options = [ft.DropdownOption(key=a, text=a) for a in merged]
            if self.feed_author.value not in merged:
                self.feed_author.value = merged[0] if merged else ""
        if hasattr(self, "msg_partner"):
            merged_m = list(dict.fromkeys(users + ["Google Recruiter", "Indrajit"]))
            self.msg_partner.options = [ft.DropdownOption(key=m, text=m) for m in merged_m]
            if self.msg_partner.value not in merged_m:
                self.msg_partner.value = merged_m[0] if merged_m else ""

        self._safe_update_controls(
            self.combo_user_a, self.combo_user_b, self.conn_user_a, self.conn_user_b,
            getattr(self, "feed_author", None), getattr(self, "msg_partner", None),
        )
        self._update_connection_badge()

    def _swap_mutual_members(self):
        a, b = self.combo_user_a.value, self.combo_user_b.value
        self.combo_user_a.value = b
        self.combo_user_b.value = a
        self._safe_update_controls(self.combo_user_a, self.combo_user_b)
        self.on_check_mutuals()

    def _quick_pair(self, a: str, b: str):
        users = self.graph_engine.get_users()
        if a in users and b in users:
            self.combo_user_a.value = a
            self.combo_user_b.value = b
            self.conn_user_a.value = a
            self.conn_user_b.value = b
            self._safe_update_controls(self.combo_user_a, self.combo_user_b, self.conn_user_a, self.conn_user_b)
            self._update_connection_badge()
            self.on_check_mutuals()

    def on_add_user(self):
        name = (self.new_user_entry.value or "").strip()
        role = (self.new_role_entry.value or "").strip() or "LinkedIn Member"
        if not name:
            self._show_toast("Please enter a member name.", "#D97706")
            return
        if self.graph_engine.add_user(name, role):
            self._inc_ops()
            self.visualizer.last_mutual_data = None
            self._refresh_user_combos()
            self.conn_user_a.value = name
            self.conn_user_a.update()
            self._update_connection_badge()
            self.new_user_entry.value = ""
            self.new_role_entry.value = ""
            self._safe_update_controls(self.new_user_entry, self.new_role_entry)
            self._update_hud_metadata("network")
            self._set_status(f"▸  Added member '{name}' ({role}). V={len(self.graph_engine.adj)}")
            self.visualizer.animate_node_spawn(name)
        else:
            self._show_toast(f"'{name}' already exists in the graph.", LI_BLUE)

    def on_remove_user(self):
        target = self.conn_user_a.value or ""
        if not target:
            self._show_toast("Choose a member in the left selector to remove.", "#D97706")
            return
        deg = len(self.graph_engine.adj.get(target, set()))
        if deg > 0:
            def _confirm(_e):
                self.page.pop_dialog()
                self._execute_remove_user(target)

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("Remove Member"),
                content=ft.Text(f"Remove '{target}' and all {deg} of their connection(s) from the graph?"),
                actions=[
                    ft.TextButton("Cancel", on_click=lambda _: self.page.pop_dialog()),
                    ft.FilledButton("Remove", bgcolor="#DC2626", color="#FFFFFF", on_click=_confirm),
                ],
            )
            self.page.show_dialog(dlg)
        else:
            self._execute_remove_user(target)

    def _execute_remove_user(self, target: str):
        self.visualizer.cancel_active_animation(run_finalize=False)
        self.visualizer.stop_pulse()
        if self.graph_engine.remove_user(target):
            self._inc_ops()
            self.visualizer.last_mutual_data = None
            self._refresh_user_combos()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self._set_status(f"▸  Removed '{target}'. V={len(self.graph_engine.adj)}, E={self.graph_engine.edge_count()}")
            self.visualizer.draw_graph()

    def on_add_connection(self):
        u = self.conn_user_a.value or ""
        v = self.conn_user_b.value or ""
        if not u or not v:
            self._show_toast("Pick two users to connect.", "#D97706")
            return
        if u == v:
            self._show_toast("Cannot connect a user to themselves.", LI_BLUE)
            return
        if self.graph_engine.add_connection(u, v):
            self._inc_ops()
            self.visualizer.last_mutual_data = None
            self._update_connection_badge()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self._set_status(f"▸  Connected '{u.split()[0]}' ↔ '{v.split()[0]}'. E={self.graph_engine.edge_count()}")
            self.visualizer.animate_edge_link(u, v)
        else:
            self._show_toast("Connection already exists or users not found.", LI_BLUE)

    def on_remove_connection(self):
        u = self.conn_user_a.value or ""
        v = self.conn_user_b.value or ""
        if not u or not v:
            self._show_toast("Pick two users to disconnect.", "#D97706")
            return
        if self.graph_engine.remove_connection(u, v):
            self._inc_ops()
            self.visualizer.last_mutual_data = None
            self._update_connection_badge()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self._set_status(f"▸  Unlinked '{u.split()[0]}' and '{v.split()[0]}'. E={self.graph_engine.edge_count()}")
            self.visualizer.animate_edge_unlink(u, v)
        else:
            self._show_toast("No connection exists between these users.", "#64748B")

    def on_check_mutuals(self):
        u1 = self.combo_user_a.value or ""
        u2 = self.combo_user_b.value or ""
        if not u1 or not u2:
            self._show_toast("Pick both Member A and Member B.", "#D97706")
            return
        self.mutual_tags_wrap.controls = []
        if u1 == u2:
            self.visualizer.last_mutual_data = None
            self.mutual_count_badge.content.value = "Same User"
            self.mutual_count_badge.content.color = "#92400E"
            self.mutual_count_badge.bgcolor = "#FEF3C7"
            self.mutual_result_lbl.value = f"Member A and B are both {u1}. Select two distinct members."
            self._safe_update_controls(self.mutual_count_badge, self.mutual_result_lbl, self.mutual_tags_wrap)
            self.visualizer.cancel_active_animation(run_finalize=False)
            self.visualizer.stop_pulse()
            self.visualizer.draw_graph(selected_a=u1, selected_b=u2, mutuals=set())
            return

        self._inc_ops()
        self._update_hud_metadata("network")
        mutuals = self.graph_engine.get_mutual_connections(u1, u2)
        if mutuals:
            self.mutual_count_badge.content.value = f"{len(mutuals)} Mutual"
            self.mutual_count_badge.content.color = "#166534"
            self.mutual_count_badge.bgcolor = "#DCFCE7"
            self.mutual_result_lbl.value = f"Shared connections between {u1} and {u2}:"
            self.mutual_tags_wrap.controls = [
                self._make_pill(f"✓ {m}", "#DCFCE7", "#166534", border="#86EFAC")
                for m in sorted(mutuals)
            ]
            self._set_status(f"▸  Intersection: {len(mutuals)} mutual(s) — {', '.join(sorted(mutuals))}")
        else:
            self.mutual_count_badge.content.value = "0 Mutuals"
            self.mutual_count_badge.content.color = "#991B1B"
            self.mutual_count_badge.bgcolor = "#FEE2E2"
            self.mutual_result_lbl.value = f"No mutual connections between {u1} and {u2} (disjoint neighbor sets)."
            self._set_status("▸  Intersection → ∅ (0 mutual connections)")

        self._safe_update_controls(self.mutual_count_badge, self.mutual_result_lbl, self.mutual_tags_wrap)
        self.visualizer.animate_mutual_discovery(u1, u2, mutuals)

    # ==========================================================================
    # 2. FEED TAB
    # ==========================================================================
    def _build_feed_tab(self) -> ft.Control:
        authors = list(dict.fromkeys(self.graph_engine.get_users() + ["Alex Morgan", "Sarah Connor", "Indrajit (Student)"]))
        self.feed_author = self._make_dropdown(authors, "Alex Morgan")
        self.feed_content = self._make_textfield(
            hint="Share an engineering milestone...",
            value="Excited to share our breakthrough in distributed graphs!",
            multiline=True,
            min_lines=2,
            max_lines=3,
            expand=True,
        )
        self.feed_score = self._make_textfield(value="880", width=110)

        form_card = self._make_card_section(
            "+  Submit New Post",
            accent_color=LI_BLUE,
            controls=[
                ft.Row([ft.Text("Author", size=12, weight=ft.FontWeight.BOLD, width=60), self.feed_author], spacing=8),
                ft.Row([ft.Text("Content", size=12, weight=ft.FontWeight.BOLD, width=60), self.feed_content], spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
                ft.Row(
                    controls=[
                        ft.Text("Score", size=12, weight=ft.FontWeight.BOLD, width=60),
                        self.feed_score,
                        ft.IconButton(ft.Icons.REMOVE_CIRCLE_OUTLINE, icon_size=18, icon_color=LI_TEXT_MUTED, on_click=lambda _: self._step_score(-25)),
                        ft.IconButton(ft.Icons.ADD_CIRCLE_OUTLINE, icon_size=18, icon_color=LI_BLUE, on_click=lambda _: self._step_score(25)),
                        ft.Text("Likes + Reposts", size=11, color=LI_TEXT_MUTED),
                    ],
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    controls=[
                        self._make_btn("Publish & Heapify-Up", LI_BLUE, on_click=lambda _: self.on_publish_post(), expand=True),
                        self._make_btn("★ Viral Post", COLOR_PURPLE, on_click=lambda _: self.on_random_post()),
                    ],
                    spacing=6,
                ),
            ],
        )

        self.feed_count_badge = self._make_pill(f"{len(self.feed_engine.tree_nodes)} posts", "#F3E8FF", "#6B21A8")
        self.served_lbl = ft.Text("", size=12, color=LI_TEXT_MAIN)

        top_banner = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(width=4, bgcolor="#16A34A", border_radius=ft.BorderRadius.all(2)),
                    ft.Column(
                        controls=[
                            ft.Text("CURRENT ROOT (PEEK MAX · O(1))", size=10.5, weight=ft.FontWeight.BOLD, color="#166534"),
                            self.served_lbl,
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            bgcolor="#F0FDF4",
            border=ft.Border.all(1, "#BBF7D0"),
            border_radius=ft.BorderRadius.all(8),
            padding=ft.Padding.all(8),
        )

        self.feed_list_col = ft.Column(spacing=3, scroll=ft.ScrollMode.AUTO, height=150)

        serve_card = self._make_card_section(
            "Served Top Post & Priority Queue",
            right_badge=self.feed_count_badge,
            controls=[
                top_banner,
                self._make_btn("★ Extract Top Post (Pop Max)", LI_BLUE, on_click=lambda _: self.on_extract_top(), expand=True),
                ft.Container(
                    content=self.feed_list_col,
                    bgcolor=LI_SECTION_BG,
                    border=ft.Border.all(1, LI_BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(8),
                    padding=ft.Padding.all(6),
                ),
            ],
        )

        dsa_card = self._make_dsa_card(
            "Max-Heap Priority Queue (Complete Binary Tree)",
            [
                "• Parent(i)=(i-1)//2  |  Left=2i+1  |  Right=2i+2",
                "• Heapify-Up: leaf bubbles up via O(log N) swaps",
                "• Heapify-Down: root sifts down to restore invariant",
            ],
            accent=COLOR_PURPLE,
        )

        self._refresh_top_post_card(update_ui=False)

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("Feed Ranking & Max-Heap Priority Queue", size=15, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN),
                    ft.Text("Posts ranked dynamically by engagement score in O(log N).", size=12, color=LI_TEXT_MUTED),
                    form_card,
                    serve_card,
                    dsa_card,
                ],
                spacing=10,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.only(right=4, top=4, bottom=8),
        )

    def _step_score(self, delta: int):
        try:
            cur = int((self.feed_score.value or "0").strip())
        except ValueError:
            cur = 500
        self.feed_score.value = str(max(0, min(5000, cur + delta)))
        self.feed_score.update()

    def _on_select_feed_row(self, idx: int):
        nodes = self.feed_engine.tree_nodes
        if 0 <= idx < len(nodes):
            self._selected_heap_idx = idx
            self.visualizer.selected_heap_idx = idx
            p = nodes[idx]
            self.served_lbl.value = f"[{idx}] {p.author}  ·  Score: {p.score}\n\"{p.content}\""
            self._refresh_top_post_card(update_ui=True, keep_served=True)
            if self.current_tab == "feed" and not self.visualizer.is_animating:
                self.visualizer.draw_heap_tree(highlight_idx=idx, highlight_color=COLOR_CYAN)

    def _refresh_top_post_card(self, popped=None, update_ui: bool = True, keep_served: bool = False):
        nodes = self.feed_engine.tree_nodes
        self.feed_count_badge.content.value = f"{len(nodes)} post{'s' if len(nodes) != 1 else ''}"
        if not keep_served:
            root = nodes[0] if nodes else None
            if popped and root:
                self.served_lbl.value = (
                    f"Popped: {popped.author} (Score {popped.score})\n"
                    f"New Root: {root.author} (Score {root.score}) — \"{root.content}\""
                )
            elif popped and not root:
                self.served_lbl.value = f"Popped: {popped.author} (Score {popped.score})\nFeed queue is now empty."
            elif root:
                self.served_lbl.value = f"Root [0]: {root.author}  ·  Score: {root.score}\n\"{root.content}\""
            else:
                self.served_lbl.value = "Feed priority queue is empty."

        rows = []
        for i, p in enumerate(nodes):
            snippet = p.content if len(p.content) <= 38 else p.content[:35] + "…"
            selected = i == self._selected_heap_idx
            rows.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Text(f"[{i}]", size=11, weight=ft.FontWeight.BOLD, font_family="Consolas", color=LI_BLUE, width=32),
                            ft.Text(str(p.score), size=11.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=LI_TEXT_MAIN, width=42),
                            ft.Text(p.author.split()[0], size=11.5, weight=ft.FontWeight.W_600, color=LI_TEXT_MAIN, width=72),
                            ft.Text(snippet, size=11, color=LI_TEXT_MUTED, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                        spacing=6,
                    ),
                    bgcolor=LI_LIGHT_BLUE if selected else "#FFFFFF",
                    border=ft.Border.all(1, LI_BLUE if selected else LI_BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=5),
                    on_click=lambda _e, idx=i: self._on_select_feed_row(idx),
                    ink=True,
                )
            )
        self.feed_list_col.controls = rows
        if update_ui:
            self._safe_update_controls(self.feed_count_badge, self.served_lbl, self.feed_list_col)

    def _insert_heap_post(self, author: str, content: str, score: int, status_label: str):
        self._selected_heap_idx = None
        self.visualizer.selected_heap_idx = None
        self.visualizer.cancel_active_animation(run_finalize=True)
        self._inc_ops()
        pre_nodes = list(self.feed_engine.tree_nodes)
        post, swaps = self.feed_engine.prepare_insert(author, content, score)
        for i, j in swaps:
            self.feed_engine.execute_single_swap(i, j)
        self._refresh_top_post_card()
        self._update_hud_metadata("feed")
        self._set_status(f"▸  {status_label} Heapify-Up: {len(swaps)} swap(s)…")

        def _settled():
            self._selected_heap_idx = None
            self.visualizer.selected_heap_idx = None
            self._refresh_top_post_card()

        self.visualizer.animate_heapify_up(
            post, swaps, pre_nodes + [post], on_settled=_settled
        )

    def on_publish_post(self):
        author = (self.feed_author.value or "").strip() or "Anonymous"
        content = (self.feed_content.value or "").strip() or "Update."
        try:
            score = int((self.feed_score.value or "").strip())
        except ValueError:
            self._show_toast("Score must be an integer.", "#DC2626")
            return
        self._insert_heap_post(author, content, score, f"New post at leaf (score={score}).")

    def on_random_post(self):
        authors = ["Satya Nadella", "Sundar Pichai", "Sam Altman", "Yann LeCun", "Demis Hassabis", "Mira Murati"]
        topics = [
            "Announcing our next-gen neural architecture for real-time reasoning!",
            "Honored to collaborate with our global distributed systems team.",
            "Scaling laws continue to unlock remarkable efficiency gains.",
            "Excited to open-source our high-throughput inference engine.",
        ]
        author = random.choice(authors)
        content = random.choice(topics)
        score = random.randint(850, 1350)
        self._insert_heap_post(author, content, score, f"Viral post by {author} (score={score})!")

    def on_extract_top(self):
        self._selected_heap_idx = None
        self.visualizer.selected_heap_idx = None
        self.visualizer.cancel_active_animation(run_finalize=True)
        pre_nodes = list(self.feed_engine.tree_nodes)
        top, swaps = self.feed_engine.prepare_extract()
        if not top:
            self._show_toast("Feed priority queue is empty.", LI_BLUE)
            return
        for i, j in swaps:
            self.feed_engine.execute_single_swap(i, j)
        self._inc_ops()
        self._update_hud_metadata("feed")
        self._refresh_top_post_card(popped=top)
        self._set_status(f"▸  Extracted max: {top.author} (score={top.score}). Heapify-down: {len(swaps)} swap(s)…")

        def _settled():
            self._selected_heap_idx = None
            self.visualizer.selected_heap_idx = None
            self._refresh_top_post_card(popped=top)

        self.visualizer.animate_heapify_down(
            top, swaps, pre_nodes, on_settled=_settled
        )

    # ==========================================================================
    # 3. MESSAGING TAB
    # ==========================================================================
    def _build_messaging_tab(self) -> ft.Control:
        partners = list(dict.fromkeys(self.graph_engine.get_users() + ["Google Recruiter", "Indrajit"]))
        default_p = "Satya Nadella" if "Satya Nadella" in partners else partners[0]
        self.msg_partner = self._make_dropdown(partners, default_p)
        self.msg_text = self._make_textfield(
            hint="Write a direct message (Enter to send, Shift+Enter for newline)...",
            value="Hi team, excited about the latest distributed AI integration!",
            multiline=True,
            min_lines=2,
            max_lines=3,
            shift_enter=True,
            on_submit=lambda _: self.on_send_msg(),
            expand=True,
        )

        send_card = self._make_card_section(
            "Enqueue Direct Message",
            accent_color=LI_BLUE,
            controls=[
                ft.Row([ft.Text("Sender", size=12, weight=ft.FontWeight.BOLD, width=60), self.msg_partner], spacing=8),
                ft.Row([ft.Text("Message", size=12, weight=ft.FontWeight.BOLD, width=60), self.msg_text], spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
                ft.Row(
                    controls=[
                        self._make_btn("Send (Enqueue Tail)", LI_BLUE, on_click=lambda _: self.on_send_msg(), icon=ft.Icons.SEND, expand=True),
                        self._make_btn("Deliver Next (Dequeue)", LI_GREEN, on_click=lambda _: self.on_dequeue_msg(), expand=True),
                    ],
                    spacing=6,
                ),
            ],
        )

        self.queue_badge = self._make_pill(f"{len(self.messaging_engine.queue)} pending", "#DCFCE7", "#166534")
        self.chat_list_col = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=165, auto_scroll=True)
        self._append_chat_entry("10:20:00", "Indrajit", "Initialized handshake with messaging server.", update_ui=False)

        chat_card = self._make_card_section(
            "Delivered Conversation (FIFO Processed)",
            right_badge=self.queue_badge,
            controls=[
                ft.Container(
                    content=self.chat_list_col,
                    bgcolor=LI_SECTION_BG,
                    border=ft.Border.all(1, LI_BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(8),
                    padding=ft.Padding.all(8),
                )
            ],
        )

        dsa_card = self._make_dsa_card(
            "FIFO Queue (collections.deque — Doubly Linked List)",
            [
                "• Enqueue: deque.append(packet)  ->  strict O(1) tail push",
                "• Dequeue: deque.popleft()       ->  strict O(1) head pop",
                "• Guarantees in-order FIFO delivery across the pipeline",
            ],
            accent=LI_GREEN,
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("Direct Messaging & FIFO Transmission", size=15, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN),
                    ft.Text("Packets buffered in a double-ended queue (collections.deque).", size=12, color=LI_TEXT_MUTED),
                    send_card,
                    chat_card,
                    dsa_card,
                ],
                spacing=10,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.only(right=4, top=4, bottom=8),
        )

    def _append_chat_entry(self, ts: str, sender: str, text: str, update_ui: bool = True):
        self.chat_list_col.controls.append(
            ft.Text(
                spans=[
                    ft.TextSpan(f"✓ [{ts}] ", style=ft.TextStyle(size=10.5, font_family="Consolas", color="#64748B")),
                    ft.TextSpan(f"{sender}: ", style=ft.TextStyle(size=12, weight=ft.FontWeight.BOLD, color=LI_BLUE)),
                    ft.TextSpan(text, style=ft.TextStyle(size=12, color=LI_TEXT_MAIN)),
                ]
            )
        )
        if update_ui:
            self._safe_update_controls(self.chat_list_col)

    def _refresh_queue_badge(self):
        cnt = len(self.messaging_engine.queue)
        self.queue_badge.content.value = f"{cnt} pending"
        self.queue_badge.bgcolor = "#DCFCE7" if cnt > 0 else "#F1F5F9"
        self.queue_badge.content.color = "#166534" if cnt > 0 else LI_TEXT_MUTED
        self._safe_update_controls(self.queue_badge)

    def on_send_msg(self):
        sender = (self.msg_partner.value or "").strip() or "Member"
        text = (self.msg_text.value or "").strip()
        if not text:
            self._show_toast("Please enter a message to enqueue.", "#D97706")
            return
        self._inc_ops()
        msg = self.messaging_engine.enqueue(sender, text)
        self.msg_text.value = ""
        self._safe_update_controls(self.msg_text)
        self._refresh_queue_badge()
        self._update_hud_metadata("messaging")
        self._set_status(f"▸  Enqueued Msg #{msg.msg_id} ({sender}) to tail. Sliding in at 240 FPS…")
        self.visualizer.animate_enqueue(msg)

    def on_dequeue_msg(self):
        popped = self.messaging_engine.dequeue()
        if not popped:
            self._show_toast("No messages in the FIFO pipeline.", LI_BLUE)
            return
        self._inc_ops()
        self._refresh_queue_badge()
        self._update_hud_metadata("messaging")
        self._append_chat_entry(popped.timestamp, popped.sender, popped.text)
        self._set_status(f"▸  Dequeued Msg #{popped.msg_id} ({popped.sender}) from head. Delivering…")
        self.visualizer.animate_dequeue(popped)

    # ==========================================================================
    # 4. SEARCH TAB
    # ==========================================================================
    def _build_search_tab(self) -> ft.Control:
        self.search_entry = self._make_textfield(
            hint="Search roles, skills, or people…",
            on_change=self._on_search_change,
            on_submit=self._on_search_submit,
            expand=True,
        )
        self.add_term_entry = self._make_textfield(
            hint="Add custom term to Trie…",
            on_submit=lambda _: self.on_add_trie_term(),
            expand=True,
        )

        presets = ["soft", "data", "prod", "py", "mach", "satya", "dev"]
        preset_chips = [
            ft.Container(
                content=ft.Text(s, size=11.5, weight=ft.FontWeight.BOLD, color=LI_DARK_BLUE),
                bgcolor="#EFF6FF",
                border_radius=ft.BorderRadius.all(6),
                padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                on_click=lambda _e, q=s: self._set_search(q),
                ink=True,
            )
            for s in presets
        ]

        search_card = self._make_card_section(
            "Type to Search LinkedIn",
            accent_color=LI_BLUE,
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.SEARCH, color=LI_BLUE, size=20),
                        self.search_entry,
                        self._make_btn("Clear", "#E2E8F0", fg=LI_TEXT_MAIN, on_click=lambda _: self.on_clear_search()),
                    ],
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Text("Quick Tests:", size=11, weight=ft.FontWeight.BOLD, color=LI_TEXT_MUTED),
                ft.Row(controls=preset_chips, wrap=True, spacing=6, run_spacing=6),
                ft.Row(
                    controls=[
                        self.add_term_entry,
                        self._make_btn("+ Insert Term", LI_GREEN, on_click=lambda _: self.on_add_trie_term()),
                    ],
                    spacing=6,
                ),
            ],
        )

        self.trie_count_badge = self._make_pill(f"{len(self.trie_engine.root.full_words)} matches", "#EFF6FF", LI_BLUE)
        self.sugg_list_col = ft.Column(spacing=3, scroll=ft.ScrollMode.AUTO, height=175)
        self.trie_metrics = ft.Text("L=0  ·  Path: [ROOT]  ·  Ready", size=11, weight=ft.FontWeight.BOLD, font_family="Consolas", color=LI_BLUE)

        sugg_card = self._make_card_section(
            "Live Suggestions (Trie Matches)",
            right_badge=self.trie_count_badge,
            controls=[
                ft.Container(
                    content=self.sugg_list_col,
                    bgcolor=LI_SECTION_BG,
                    border=ft.Border.all(1, LI_BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(8),
                    padding=ft.Padding.all(6),
                ),
                self.trie_metrics,
            ],
        )


        dsa_card = self._make_dsa_card(
            "Trie / Prefix Tree Traversal",
            [
                "• O(L) node lookups — independent of dictionary size N",
                "• Tidy bottom-up layout prevents sibling overlap at depth",
                "• Green outer rings mark complete indexed dictionary words",
            ],
            accent=LI_BLUE,
        )

        self._populate_suggestions("", update_ui=False)

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("Search Typeahead & Prefix Tree", size=15, weight=ft.FontWeight.BOLD, color=LI_TEXT_MAIN),
                    ft.Text("Instant auto-complete powered by a Trie with O(L) traversal.", size=12, color=LI_TEXT_MUTED),
                    search_card,
                    sugg_card,
                    dsa_card,
                ],
                spacing=10,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.only(right=4, top=4, bottom=8),
        )

    def _populate_suggestions(self, query: str, update_ui: bool = True):
        traversed, suggestions, is_valid = self.trie_engine.search_prefix(query)
        items = []
        if suggestions:
            for s in suggestions:
                items.append(
                    ft.Container(
                        content=ft.Text(f"▸  {s}", size=12, color=LI_TEXT_MAIN),
                        bgcolor="#FFFFFF",
                        border=ft.Border.all(1, LI_BORDER_SUBTLE),
                        border_radius=ft.BorderRadius.all(6),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                        on_click=lambda _e, word=s: self._set_search(word),
                        ink=True,
                    )
                )
        elif query.strip():
            items.append(
                ft.Container(
                    content=ft.Text(f"✕  No dictionary match for '{query.strip()}'", size=12, color="#991B1B"),
                    bgcolor="#FEE2E2",
                    border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                )
            )
        self.sugg_list_col.controls = items

        if len(traversed) > 7:
            path_str = "'[ROOT]' → … → " + " → ".join(f"'{n.char}'" for n in traversed[-4:])
        else:
            path_str = " → ".join(f"'{n.char}'" for n in traversed)
        status = "✓ Valid" if is_valid else "✗ Miss"
        q_len = len(query.lstrip()) if query.strip() else 0
        self.trie_metrics.value = f"L={q_len}  |  Path: {path_str}  |  {status}"
        self.trie_metrics.color = LI_BLUE if is_valid else "#DC2626"

        self.trie_count_badge.content.value = f"{len(suggestions)} match{'es' if len(suggestions) != 1 else ''}"
        self.trie_count_badge.bgcolor = "#DCFCE7" if (is_valid and suggestions) else "#FEE2E2"
        self.trie_count_badge.content.color = "#166534" if (is_valid and suggestions) else "#991B1B"

        if update_ui:
            self._safe_update_controls(self.sugg_list_col, self.trie_metrics, self.trie_count_badge)
        return traversed, suggestions, is_valid

    def _set_search(self, q: str):
        self.search_entry.value = q
        self._safe_update_controls(self.search_entry)
        self._run_search(q)

    def _on_search_change(self, e):
        raw = e.control.value or ""
        query = "" if not raw.strip() else raw.lstrip()
        self._run_search(query)

    def _on_search_submit(self, _e):
        raw = self.search_entry.value or ""
        q = "" if not raw.strip() else raw.lstrip()
        _, suggestions, _ = self.trie_engine.search_prefix(q)
        if suggestions:
            self._set_search(suggestions[0])

    def _run_search(self, query: str):
        traversed, suggestions, is_valid = self._populate_suggestions(query)
        self._update_hud_metadata("search")
        self._set_status(f"▸  Trie traversed {len(traversed)} node(s) in O(L). {len(suggestions)} suggestion(s).")
        self.visualizer.animate_trie_search(query, traversed, is_valid, suggestions)

    def on_clear_search(self):
        self.search_entry.value = ""
        self._safe_update_controls(self.search_entry)
        self._run_search("")

    def on_add_trie_term(self):
        term = (self.add_term_entry.value or "").strip()
        if not term:
            self._show_toast("Please enter a term to insert.", "#D97706")

            return
        self.trie_engine.insert(term)
        self._inc_ops()
        self.add_term_entry.value = ""
        self._safe_update_controls(self.add_term_entry)
        self._update_hud_metadata("search")
        self._set_search(term)
        self._set_status(f"▸  Inserted '{term}' into Trie. Total nodes={self.trie_engine.total_nodes()}.")


def main(page: ft.Page):
    LinkedInDSASimulatorApp(page)


if __name__ == "__main__":
    assets_dir = _resolve_assets_dir()
    with HighResTimerScope(period_ms=1):
        ft.run(main, assets_dir=str(assets_dir) if assets_dir.is_dir() else "assets")
