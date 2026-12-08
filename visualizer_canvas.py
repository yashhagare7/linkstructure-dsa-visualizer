"""
Hardware-Accelerated 240 FPS Flet Canvas Visualizer Engine.

Renders the four LinkedIn DSA visualizations (Undirected Graph, Max-Heap Priority Queue,
FIFO Deque Pipeline, and Prefix Trie) on layered GPU-backed Flet Canvas controls with
radial/linear gradients, anti-aliased strokes, cached dot-grid background, floating
tooltips, and drift-compensated 240 Hz async stage animations.
"""

from __future__ import annotations

import asyncio
import ctypes
import math
import sys
import time
from typing import Any, Callable

import flet as ft
import flet.canvas as cv

from dsa_engine import (
    COLOR_BLUE,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_ORANGE,
    COLOR_PURPLE,
    COLOR_RED,
    COLOR_YELLOW,
    ENGINE_BG,
    ENGINE_BORDER,
    ENGINE_CARD,
    GLOW_YELLOW,
    GRID_DOT,
    TEXT_BRIGHT,
    TEXT_DIM,
    TEXT_MUTED,
    FramePacer,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_bounce,
    ease_out_quart,
    lerp,
    lerp_color,
    with_alpha,
)


def approx_text_width(text: str, font_size: float, mono: bool = False) -> float:
    """Fast character-width estimate so floating pills and tooltips never clip."""
    if not text:
        return 0.0
    if mono:
        return len(text) * font_size * 0.62
    total = 0.0
    for ch in text:
        if ch in "ilI.,:;!'| ":
            total += font_size * 0.30
        elif ch in "mwMW@#%&":
            total += font_size * 0.80
        elif ch.isupper():
            total += font_size * 0.64
        else:
            total += font_size * 0.53
    return total


class VisualizerEngine:
    """
    Layered Flet canvas engine:
      - grid_canvas  : static dot-grid (1 GPU cv.Points call, redrawn only on resize)
      - base_canvas  : cached static structure (edges, static nodes, rails, legend)
      - scene_canvas : thin 240 FPS FX layer (<1ms/frame: pulses, comets, moving cards)
      - tooltip_box  : floating glassmorphic tooltip updated only on hitbox change
    """

    def __init__(
        self,
        page: ft.Page,
        graph_engine,
        feed_engine,
        messaging_engine,
        trie_engine,
        on_status: Callable[[str], None],
        on_fps_sample: Callable[[float, float], None],
        on_hitbox_click: Callable[[str, Any, bool], None],
    ):
        self.page = page
        self.graph_engine = graph_engine
        self.feed_engine = feed_engine
        self.messaging_engine = messaging_engine
        self.trie_engine = trie_engine
        self.on_status = on_status
        self.on_fps_sample = on_fps_sample
        self.on_hitbox_click = on_hitbox_click

        self.width: float = 720.0
        self.height: float = 580.0
        self._grid_size: tuple[int, int] = (0, 0)

        self.current_tab: str = "network"
        self.pacer = FramePacer(target_fps=240)

        # Animation & pulse bookkeeping
        self._anim_token: int = 0
        self._anim_task = None
        self._pulse_task = None
        self._anim_finalize: Callable[[], None] | None = None
        self._is_animating: bool = False
        self._last_fps_emit: float = 0.0

        # Preserved state for resize & pulse redraws
        self.last_mutual_data = None
        self.last_trie_data = None
        self.selected_heap_idx: int | None = None
        self._prev_graph_coords: dict[str, tuple[float, float]] = {}
        self._base_key: Any = None
        self._base_hitboxes: list[tuple[str, tuple, str, Any, str, list[str]]] = []

        # Hitboxes & hover state
        self._hitboxes: list[tuple[str, tuple, str, Any, str, list[str]]] = []
        self._active_hitbox_key: Any = None
        self._hover_xy: tuple[float, float] | None = None
        self._shift_down: bool = False

        # Pre-built Paint & TextStyle primitives reused across frames to minimize GC
        self._paint_grid = ft.Paint(
            color=GRID_DOT,
            stroke_width=2.2,
            stroke_cap=ft.StrokeCap.ROUND,
        )
        self._paint_pill_bg = ft.Paint(color=with_alpha(ENGINE_BG, 0.90), style=ft.PaintingStyle.FILL)
        self._paint_edge_default = ft.Paint(color="#334155", stroke_width=1.5)
        self._paint_edge_dim = ft.Paint(color="#1E293B", stroke_width=1.2)
        self._paint_edge_a = ft.Paint(color="#0E7490", stroke_width=1.7)
        self._paint_edge_b = ft.Paint(color="#3730A3", stroke_width=1.7)
        self._paint_edge_direct = ft.Paint(color=COLOR_BLUE, stroke_width=2.5, stroke_dash_pattern=[6, 4])
        self._paint_heap_edge = ft.Paint(color="#334155", stroke_width=2.0)
        self._paint_trie_edge = ft.Paint(color="#334155", stroke_width=1.5)
        self._paint_legend_bg = ft.Paint(color=with_alpha(ENGINE_CARD, 0.90), style=ft.PaintingStyle.FILL)
        self._paint_legend_border = ft.Paint(color=ENGINE_BORDER, stroke_width=1.2, style=ft.PaintingStyle.STROKE)
        self._paint_node_border = ft.Paint(color=ENGINE_BORDER, stroke_width=1.8, style=ft.PaintingStyle.STROKE)
        self._style_legend_hdr = ft.TextStyle(size=10.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=TEXT_MUTED)
        self._style_legend_lbl = ft.TextStyle(size=11.5, color=TEXT_BRIGHT)
        self._style_label_dim = ft.TextStyle(size=11.5, weight=ft.FontWeight.BOLD, color=TEXT_DIM)
        self._style_label_bright = ft.TextStyle(size=11.5, weight=ft.FontWeight.BOLD, color=TEXT_BRIGHT)

        # Canvas layers
        self.grid_canvas = cv.Canvas(shapes=[], expand=True)
        self.base_canvas = cv.Canvas(shapes=[], expand=True)
        self.scene_canvas = cv.Canvas(
            shapes=[],
            expand=True,
            resize_interval=16,
            on_resize=self._on_canvas_resize,
        )

        # Tooltip overlay (positioned in Stack, zero canvas redraw on mouse move)
        self._tooltip_title = ft.Text(
            "", size=12, weight=ft.FontWeight.BOLD, color=COLOR_CYAN
        )
        self._tooltip_body = ft.Column(spacing=2, tight=True)
        self.tooltip_box = ft.Container(
            content=ft.Column(
                controls=[self._tooltip_title, self._tooltip_body],
                spacing=4,
                tight=True,
            ),
            bgcolor=with_alpha("#0F172A", 0.96),
            border=ft.Border.all(1.3, COLOR_BLUE),
            border_radius=ft.BorderRadius.all(8),
            padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            shadow=ft.BoxShadow(
                blur_radius=16,
                spread_radius=1,
                color=with_alpha("#000000", 0.55),
                offset=(0, 4),
            ),
            visible=False,
            left=0,
            top=0,
            width=260,
        )

        self.gesture = ft.GestureDetector(
            content=ft.Stack(
                controls=[
                    self.grid_canvas,
                    self.base_canvas,
                    self.scene_canvas,
                    self.tooltip_box,
                ],
                expand=True,
            ),
            hover_interval=8,
            on_hover=self._on_hover,
            on_exit=self._on_exit,
            on_tap_up=self._on_tap_up,
            on_secondary_tap_up=self._on_secondary_tap_up,
            mouse_cursor=ft.MouseCursor.BASIC,
            expand=True,
        )

    @property
    def is_animating(self) -> bool:
        return self._is_animating

    def set_shift_down(self, is_down: bool):
        self._shift_down = is_down

    def set_target_fps(self, fps: int):
        self.pacer.target_fps = fps

    def dispose(self):
        self.cancel_active_animation(run_finalize=False)
        self.stop_pulse()

    # --------------------------------------------------------------------------
    # Safe Canvas Updates & Resizing
    # --------------------------------------------------------------------------
    def _commit_scene(self, shapes: list[cv.Shape]) -> bool:
        """Full-scene commit when base layer is empty/reset (e.g. empty states)."""
        self._base_key = None
        self._base_hitboxes = []
        self._hitboxes = []
        self.base_canvas.shapes = []
        self.scene_canvas.shapes = shapes
        try:
            self.base_canvas.update()
            self.scene_canvas.update()
        except Exception:
            self._last_commit_ok = False
            return False
        self._last_commit_ok = True
        if self._hover_xy is not None:
            self._update_tooltip(*self._hover_xy)
        return True

    def _commit_layers(
        self,
        base_key: Any,
        build_base_fn: Callable[[list], list[cv.Shape]],
        fx_shapes: list[cv.Shape],
        fx_hitboxes: list | None = None,
    ) -> bool:
        """Commit cached base_canvas only when base_key changes, and thin fx_shapes to scene_canvas."""
        base_changed = base_key != self._base_key
        if base_changed:
            self._base_key = base_key
            base_hbs: list = []
            self.base_canvas.shapes = build_base_fn(base_hbs)
            self._base_hitboxes = base_hbs
            try:
                self.base_canvas.update()
            except Exception:
                self._last_commit_ok = False
                return False

        self._hitboxes = list(self._base_hitboxes) + (fx_hitboxes or [])
        self.scene_canvas.shapes = fx_shapes
        try:
            self.scene_canvas.update()
        except Exception:
            self._last_commit_ok = False
            return False
        self._last_commit_ok = True
        if self._hover_xy is not None and (base_changed or self.tooltip_box.visible):
            self._update_tooltip(*self._hover_xy)
        return True

    def _on_canvas_resize(self, e: cv.CanvasResizeEvent):
        if e.width <= 10 or e.height <= 10:
            return
        self.width = float(e.width)
        self.height = float(e.height)
        self._draw_grid_bg()
        if not self._is_animating:
            self.redraw_current_preserve_state()

    def _draw_grid_bg(self):
        w = max(200, int(self.width))
        h = max(200, int(self.height))
        if (w, h) == self._grid_size:
            return
        self._grid_size = (w, h)
        spacing = 28
        pts = [
            (float(x), float(y))
            for x in range(14, w + spacing, spacing)
            for y in range(14, h + spacing, spacing)
        ]
        self.grid_canvas.shapes = [
            cv.Points(points=pts, point_mode=cv.PointMode.POINTS, paint=self._paint_grid)
        ]
        try:
            self.grid_canvas.update()
        except Exception:
            pass

    def redraw_current_preserve_state(self):
        tab = self.current_tab
        if tab == "network":
            if self.last_mutual_data:
                u1, u2, mutuals = self.last_mutual_data
                self.draw_graph(
                    selected_a=u1,
                    selected_b=u2,
                    mutuals=mutuals,
                    shared_edge_progress=1.0,
                )
            else:
                self.draw_graph()
        elif tab == "feed":
            self.draw_heap_tree(
                highlight_idx=self.selected_heap_idx,
                highlight_color=COLOR_CYAN if self.selected_heap_idx is not None else COLOR_PURPLE,
            )
        elif tab == "messaging":
            self.draw_messaging_pipeline()
        elif tab == "search":
            if self.last_trie_data:
                q, trav, valid, _ = self.last_trie_data
                self.draw_trie_tree(
                    query=q,
                    traversed_nodes=trav,
                    is_valid=valid,
                    shimmer_children=valid,
                )
            else:
                self.draw_trie_tree(query="")

    # --------------------------------------------------------------------------
    # Hitboxes, Hover Tooltips & Clicks
    # --------------------------------------------------------------------------
    def _add_hitbox(self, shape: str, geom: tuple, kind: str, payload: Any, title: str, lines: list[str]):
        self._hitboxes.append((shape, geom, kind, payload, title, lines))

    def _find_hitbox(self, x: float, y: float):
        for shape, geom, kind, payload, title, lines in reversed(self._hitboxes):
            if shape == "circle":
                cx, cy, r = geom
                if (x - cx) ** 2 + (y - cy) ** 2 <= (r + 5) ** 2:
                    return kind, payload, title, lines
            elif shape == "rect":
                x1, y1, x2, y2 = geom
                if x1 <= x <= x2 and y1 <= y <= y2:
                    return kind, payload, title, lines
        return None

    def _on_hover(self, e: ft.PointerEvent):
        mx, my = float(e.local_position.x), float(e.local_position.y)
        self._hover_xy = (mx, my)
        self._update_tooltip(mx, my)

    def _on_exit(self, _e: ft.PointerEvent):
        self._hover_xy = None
        if self.tooltip_box.visible or self.gesture.mouse_cursor != ft.MouseCursor.BASIC:
            self.tooltip_box.visible = False
            self._active_hitbox_key = None
            self.gesture.mouse_cursor = ft.MouseCursor.BASIC
            try:
                self.tooltip_box.update()
                self.gesture.update()
            except Exception:
                pass

    def _is_shift_pressed(self) -> bool:
        if sys.platform == "win32":
            try:
                return (ctypes.windll.user32.GetAsyncKeyState(0x10) & 0x8000) != 0
            except Exception:
                pass
        return self._shift_down

    def _on_tap_up(self, e: ft.TapEvent):
        if not e.local_position:
            return
        hit = self._find_hitbox(float(e.local_position.x), float(e.local_position.y))
        if not hit:
            return
        kind, payload, _, _ = hit
        self.on_hitbox_click(kind, payload, self._is_shift_pressed())

    def _on_secondary_tap_up(self, e: ft.TapEvent):
        if not e.local_position:
            return
        hit = self._find_hitbox(float(e.local_position.x), float(e.local_position.y))
        if not hit:
            return
        kind, payload, _, _ = hit
        self.on_hitbox_click(kind, payload, True)

    def _update_tooltip(self, mx: float, my: float):
        hit = self._find_hitbox(mx, my)
        if not hit:
            if self.tooltip_box.visible:
                self.tooltip_box.visible = False
                self._active_hitbox_key = None
                self.gesture.mouse_cursor = ft.MouseCursor.BASIC
                try:
                    self.tooltip_box.update()
                    self.gesture.update()
                except Exception:
                    pass
            return

        kind, payload, title, lines = hit
        max_lw = max(
            approx_text_width(title, 12, mono=False),
            *(approx_text_width(ln, 11, mono=False) for ln in lines),
        )
        tw = min(320.0, max(185.0, max_lw + 28.0))
        est_h = 34.0 + len(lines) * 20.0

        tx = mx + 14.0
        if tx + tw > self.width - 10.0:
            tx = max(10.0, mx - tw - 14.0)
        ty = my + 14.0
        if ty + est_h > self.height - 10.0:
            ty = max(10.0, my - est_h - 14.0)

        hb_key = (kind, title, tuple(lines))
        content_changed = hb_key != self._active_hitbox_key
        if content_changed:
            self._active_hitbox_key = hb_key
            self._tooltip_title.value = title
            self._tooltip_body.controls = [
                ft.Text(ln, size=11, color=TEXT_BRIGHT) for ln in lines
            ]

        self.tooltip_box.width = tw
        self.tooltip_box.left = tx
        self.tooltip_box.top = ty
        self.tooltip_box.visible = True
        if self.gesture.mouse_cursor != ft.MouseCursor.CLICK:
            self.gesture.mouse_cursor = ft.MouseCursor.CLICK
            try:
                self.gesture.update()
            except Exception:
                pass
        try:
            self.tooltip_box.update()
        except Exception:
            pass

    # --------------------------------------------------------------------------
    # 240 FPS Async Stage & Pulse Runners
    # --------------------------------------------------------------------------
    def cancel_active_animation(self, run_finalize: bool = True):
        self._anim_token += 1
        self._is_animating = False
        if self._anim_task is not None:
            try:
                self._anim_task.cancel()
            except Exception:
                pass
            self._anim_task = None
        if self._anim_finalize is not None:
            fn = self._anim_finalize
            self._anim_finalize = None
            if run_finalize:
                fn()

    def stop_pulse(self):
        if self._pulse_task is not None:
            try:
                self._pulse_task.cancel()
            except Exception:
                pass
            self._pulse_task = None

    def run_stages(
        self,
        tab_name: str,
        stages: list[tuple[float, Callable[[float], None]]],
        on_complete: Callable[[], None] | None = None,
        finalize_fn: Callable[[], None] | None = None,
        finalize_prev: bool = True,
    ):
        """Time-driven 240 FPS sequential stage runner using asyncio + FramePacer."""
        self.cancel_active_animation(run_finalize=finalize_prev)
        self.stop_pulse()
        if self.current_tab != tab_name:
            if finalize_fn:
                finalize_fn()
            return

        token = self._anim_token
        self._anim_finalize = finalize_fn
        self._is_animating = True
        self.pacer.reset()

        async def _runner():
            idx = 0
            stage_start = time.perf_counter()
            try:
                while idx < len(stages):
                    if token != self._anim_token or self.current_tab != tab_name:
                        return
                    work_start = time.perf_counter()
                    now = work_start
                    while idx < len(stages):
                        dur, draw_fn = stages[idx]
                        t = 1.0 if dur <= 0 else min(1.0, (now - stage_start) / dur)
                        draw_fn(t)
                        if t >= 1.0:
                            idx += 1
                            stage_start = now
                        else:
                            break
                    self.pacer.mark_frame(work_start)
                    self._maybe_emit_fps()
                    if idx >= len(stages):
                        break
                    sleep_s = self.pacer.next_sleep_seconds()
                    await asyncio.sleep(sleep_s)

                if token == self._anim_token and self.current_tab == tab_name:
                    self._is_animating = False
                    self._anim_finalize = None
                    if on_complete:
                        on_complete()
            except asyncio.CancelledError:
                return

        self._anim_task = self.page.run_task(_runner)

    def start_pulse(
        self,
        tab_name: str,
        should_continue: Callable[[], bool],
        draw_tick: Callable[[float], None],
    ):
        """Smooth 240 FPS ambient breathing pulse loop."""
        self.stop_pulse()
        if self.current_tab != tab_name:
            return
        token = self._anim_token
        self.pacer.reset()

        async def _pulse_runner():
            t0 = time.perf_counter()
            self._last_commit_ok = True
            try:
                while (
                    token == self._anim_token
                    and self.current_tab == tab_name
                    and not self._is_animating
                    and self._last_commit_ok
                    and should_continue()
                ):
                    work_start = time.perf_counter()
                    draw_tick(work_start - t0)
                    self.pacer.mark_frame(work_start)
                    self._maybe_emit_fps()
                    sleep_s = self.pacer.next_sleep_seconds()
                    await asyncio.sleep(sleep_s)
            except asyncio.CancelledError:
                return

        self._pulse_task = self.page.run_task(_pulse_runner)

    def _maybe_emit_fps(self):
        now = time.perf_counter()
        if now - self._last_fps_emit >= 0.22:
            self._last_fps_emit = now
            fps, avg_ms = self.pacer.stats()
            if fps > 0:
                self.on_fps_sample(fps, avg_ms)

    # --------------------------------------------------------------------------
    # Shared Vector Drawing Primitives (GPU Gradients, Glows, Comets, Badges)
    # --------------------------------------------------------------------------
    def _add_glow(self, shapes: list[cv.Shape], x: float, y: float, radius: float, color: str, alpha: float = 1.0):
        """Smooth GPU radial gradient halo around active nodes."""
        halo_r = radius + 18.0
        shapes.append(
            cv.Circle(
                x,
                y,
                halo_r,
                paint=ft.Paint(
                    style=ft.PaintingStyle.FILL,
                    gradient=ft.PaintRadialGradient(
                        center=(x, y),
                        radius=halo_r,
                        colors=[
                            with_alpha(color, 0.45 * alpha),
                            with_alpha(color, 0.16 * alpha),
                            with_alpha(color, 0.0),
                        ],
                        color_stops=[0.35, 0.72, 1.0],
                    ),
                ),
            )
        )

    def _add_shockwaves(self, shapes: list[cv.Shape], coords: Any, shockwaves, echo: bool = True):
        if not shockwaves:
            return
        for target, wave_t, wave_col in shockwaves:
            wave_t = max(0.0, min(1.0, wave_t))
            pos = None
            if isinstance(target, (tuple, list)) and len(target) == 2 and isinstance(target[0], (int, float)):
                pos = target
            elif isinstance(coords, list) and isinstance(target, int) and 0 <= target < len(coords):
                pos = coords[target]
            elif isinstance(coords, dict):
                pos = coords.get(target)
            if not pos:
                continue

            x, y = pos
            eased = ease_out_quart(wave_t)
            r = 20.0 + eased * 54.0
            w_line = max(0.7, 3.4 * (1.0 - wave_t))
            shapes.append(
                cv.Circle(
                    x,
                    y,
                    r,
                    paint=ft.Paint(
                        color=with_alpha(wave_col, max(0.05, 1.0 - wave_t)),
                        stroke_width=w_line,
                        style=ft.PaintingStyle.STROKE,
                    ),
                )
            )
            if echo and 0.16 < wave_t < 0.96:
                echo_t = (wave_t - 0.16) / 0.80
                er = 18.0 + ease_out_quart(echo_t) * 44.0
                ew = max(0.5, 2.0 * (1.0 - echo_t))
                shapes.append(
                    cv.Circle(
                        x,
                        y,
                        er,
                        paint=ft.Paint(
                            color=with_alpha(wave_col, max(0.04, 0.72 * (1.0 - echo_t))),
                            stroke_width=ew,
                            style=ft.PaintingStyle.STROKE,
                        ),
                    )
                )

    def _add_particle(
        self,
        shapes: list[cv.Shape],
        x: float,
        y: float,
        radius: float,
        color: str,
        halo: bool = True,
        alpha: float = 1.0,
    ):
        if halo:
            shapes.append(
                cv.Circle(
                    x,
                    y,
                    radius * 2.3,
                    paint=ft.Paint(
                        color=with_alpha(color, 0.35 * alpha),
                        stroke_width=1.4,
                        style=ft.PaintingStyle.STROKE,
                    ),
                )
            )
        shapes.append(
            cv.Circle(
                x,
                y,
                radius,
                paint=ft.Paint(
                    color=with_alpha(color, alpha),
                    style=ft.PaintingStyle.FILL,
                ),
            )
        )
        shapes.append(
            cv.Circle(
                x,
                y,
                radius,
                paint=ft.Paint(
                    color=with_alpha("#FFFFFF", alpha),
                    stroke_width=1.0,
                    style=ft.PaintingStyle.STROKE,
                ),
            )
        )

    def _add_comet_beam(
        self,
        shapes: list[cv.Shape],
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        prog: float,
        color: str,
        width: float = 3.0,
        head_r: float = 5.0,
        trail_len: float = 0.28,
    ):
        prog = max(0.0, min(1.0, prog))
        if prog <= 0.0:
            return
        px = lerp(x1, x2, prog)
        py = lerp(y1, y2, prog)
        shapes.append(
            cv.Line(
                x1,
                y1,
                px,
                py,
                paint=ft.Paint(
                    color=with_alpha(color, 0.38),
                    stroke_width=width * 2.3,
                    stroke_cap=ft.StrokeCap.ROUND,
                ),
            )
        )
        shapes.append(
            cv.Line(
                x1,
                y1,
                px,
                py,
                paint=ft.Paint(
                    stroke_width=width,
                    stroke_cap=ft.StrokeCap.ROUND,
                    gradient=ft.PaintLinearGradient(
                        begin=(x1, y1),
                        end=(px, py),
                        colors=[with_alpha(color, 0.25), color],
                    ),
                ),
            )
        )
        for k in (3, 2, 1):
            t_sub = max(0.0, prog - k * (trail_len / 3.5))
            if t_sub > 0.0:
                tx = lerp(x1, x2, t_sub)
                ty = lerp(y1, y2, t_sub)
                fade = max(0.18, 1.0 - k * 0.26)
                tr = max(1.6, head_r * (1.0 - k * 0.20))
                shapes.append(
                    cv.Circle(
                        tx,
                        ty,
                        tr,
                        paint=ft.Paint(color=with_alpha(color, fade), style=ft.PaintingStyle.FILL),
                    )
                )
        self._add_particle(shapes, px, py, head_r, color, halo=True)

    def _add_arrow_line(
        self,
        shapes: list[cv.Shape],
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: str,
        width: float = 2.0,
        head_size: float = 7.0,
    ):
        shapes.append(
            cv.Line(
                x1,
                y1,
                x2,
                y2,
                paint=ft.Paint(color=color, stroke_width=width, stroke_cap=ft.StrokeCap.ROUND),
            )
        )
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        px, py = -uy, ux
        bx = x2 - ux * head_size
        by = y2 - uy * head_size
        half_w = head_size * 0.48
        shapes.append(
            cv.Path(
                elements=[
                    cv.Path.MoveTo(x2, y2),
                    cv.Path.LineTo(bx + px * half_w, by + py * half_w),
                    cv.Path.LineTo(bx - px * half_w, by - py * half_w),
                    cv.Path.Close(),
                ],
                paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL),
            )
        )

    def _add_floating_badge(
        self,
        shapes: list[cv.Shape],
        x: float,
        y: float,
        text: str,
        bg_col: str,
        fg_col: str = "#FFFFFF",
        border_col: str | None = None,
        font_size: float = 11.0,
        max_w: float | None = None,
    ):
        border = border_col or bg_col
        w = self.width or 600.0
        cap = max_w or max(180.0, w - 36.0)
        disp = text
        while len(disp) > 12 and approx_text_width(disp, font_size, mono=True) + 24 > cap:
            disp = disp[:-4] + "…"
        tw = approx_text_width(disp, font_size, mono=True)
        bw = min(cap, tw + 24.0)
        bh = 26.0
        cx = max(bw / 2 + 12.0, min(w - bw / 2 - 12.0, x))
        x1, y1 = cx - bw / 2, y - bh / 2
        shapes.append(
            cv.Rect(
                x1,
                y1,
                bw,
                bh,
                border_radius=12,
                paint=ft.Paint(color=with_alpha(bg_col, 0.94), style=ft.PaintingStyle.FILL),
            )
        )
        shapes.append(
            cv.Rect(
                x1,
                y1,
                bw,
                bh,
                border_radius=12,
                paint=ft.Paint(color=border, stroke_width=1.5, style=ft.PaintingStyle.STROKE),
            )
        )
        shapes.append(
            cv.Text(
                cx,
                y,
                value=disp,
                alignment=ft.Alignment.CENTER,
                style=ft.TextStyle(
                    size=font_size,
                    weight=ft.FontWeight.BOLD,
                    font_family="Consolas",
                    color=fg_col,
                ),
            )
        )

    def _legend_dimensions(self, items: list[tuple[str, str]]) -> tuple[float, float, float]:
        max_tw = max((approx_text_width(lbl, 11.5, mono=False) for _, lbl in items), default=130.0)
        box_w = max(210.0, max_tw + 52.0)
        item_h = 22.0
        box_h = 28.0 + len(items) * item_h + 10.0
        return box_w, box_h, item_h

    def _add_legend(self, shapes: list[cv.Shape], items: list[tuple[str, str]]):
        w = self.width or 600.0
        h = self.height or 540.0
        box_w, box_h, item_h = self._legend_dimensions(items)
        bx = max(12.0, w - box_w - 14.0)
        by = max(12.0, h - box_h - 12.0)
        shapes.append(
            cv.Rect(bx, by, box_w, box_h, border_radius=10, paint=self._paint_legend_bg)
        )
        shapes.append(
            cv.Rect(bx, by, box_w, box_h, border_radius=10, paint=self._paint_legend_border)
        )
        shapes.append(
            cv.Text(
                bx + 12.0, by + 13.0, value="LEGEND",
                alignment=ft.Alignment.CENTER_LEFT, style=self._style_legend_hdr,
            )
        )
        for i, (color, label) in enumerate(items):
            iy = by + 32.0 + i * item_h
            if "Edge" in label or "Pointer" in label:
                shapes.append(
                    cv.Line(
                        bx + 12.0, iy, bx + 25.0, iy,
                        paint=ft.Paint(color=color, stroke_width=3.0, stroke_cap=ft.StrokeCap.ROUND),
                    )
                )
            else:
                shapes.append(
                    cv.Circle(
                        bx + 18.0, iy, 5.0,
                        paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL),
                    )
                )
            shapes.append(
                cv.Text(
                    bx + 34.0, iy, value=label,
                    alignment=ft.Alignment.CENTER_LEFT, style=self._style_legend_lbl,
                )
            )

    # ==========================================================================
    # 1. NETWORK GRAPH VISUALIZATION & ANIMATIONS
    # ==========================================================================
    def _graph_layout_coords(self, users: list[str], w: float, h: float, has_banner: bool = False):
        n = len(users)
        if n == 0:
            return {}, {}, 24.0
        legend_items = [
            (COLOR_BLUE, "Selected Members (A & B)"),
            (COLOR_GREEN, "Mutual Connection(s)"),
            (COLOR_YELLOW, "Shared Edges"),
        ]
        _, legend_h, _ = self._legend_dimensions(legend_items)
        safe_top = 58.0 if has_banner else 38.0
        safe_bottom = max(58.0, legend_h - 6.0)
        cx = w / 2.0
        cy = safe_top + (h - safe_top - safe_bottom) / 2.0
        rx = max(100.0, min(w * 0.36, w / 2.0 - 125.0))
        ry = max(85.0, min((h - safe_top - safe_bottom) * 0.39, (h - safe_top - safe_bottom) / 2.0 - 48.0))
        base_radius = min(26.0, max(14.0, (2.0 * math.pi * min(rx, ry)) / (max(n, 1) * 3.1)))
        coords = {}
        angles = {}
        for i, user in enumerate(users):
            angle = 2.0 * math.pi * i / n - math.pi / 2.0
            angles[user] = angle
            coords[user] = (cx + rx * math.cos(angle), cy + ry * math.sin(angle))
        return coords, angles, base_radius

    def _draw_graph_node(
        self,
        shapes: list[cv.Shape],
        hitboxes: list,
        user: str,
        x: float,
        y: float,
        ang: float,
        base_radius: float,
        sc: float,
        selected_a,
        selected_b,
        active_mutuals,
        highlight_tint,
        mutual_badges: list[tuple[float, float]],
    ):
        is_a = user == selected_a
        is_b = user == selected_b
        is_sel = is_a or is_b
        is_mut = user in active_mutuals
        radius = base_radius * sc

        if is_a:
            self._add_glow(shapes, x, y, radius, COLOR_BLUE)
            fill, outline, ow = "#0C4A6E", COLOR_BLUE, 3.0
        elif is_b:
            self._add_glow(shapes, x, y, radius, COLOR_CYAN)
            fill, outline, ow = "#164E63", COLOR_CYAN, 3.0
        elif is_mut:
            self._add_glow(shapes, x, y, radius, COLOR_GREEN)
            fill, outline, ow = "#14532D", COLOR_GREEN, 3.0
            badge_y = (y + radius + 16) if (math.sin(ang) < -0.35 or y - radius < 72) else (y - radius - 16)
            mutual_badges.append((x, badge_y))
        elif user in highlight_tint:
            fill, outline, ow = highlight_tint[user], COLOR_CYAN, 2.4
        else:
            fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.8

        shapes.append(
            cv.Circle(
                x, y, radius,
                paint=ft.Paint(
                    style=ft.PaintingStyle.FILL,
                    gradient=ft.PaintRadialGradient(
                        center=(x - radius * 0.25, y - radius * 0.25),
                        radius=max(1.0, radius * 1.4),
                        colors=[lerp_color(fill, "#FFFFFF", 0.14), fill],
                    ),
                ),
            )
        )
        shapes.append(
            cv.Circle(
                x, y, radius,
                paint=self._paint_node_border if (outline == ENGINE_BORDER and ow == 1.8) else ft.Paint(color=outline, stroke_width=ow, style=ft.PaintingStyle.STROKE),
            )
        )

        if sc > 0.35:
            initials = "".join(p[0].upper() for p in user.split()[:2])
            fs = max(9.0, 12.0 * min(1.25, sc))
            t_col = with_alpha("#FFFFFF", min(1.0, (sc - 0.35) / 0.45))
            shapes.append(
                cv.Text(
                    x, y, value=initials, alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=fs, weight=ft.FontWeight.BOLD, color=t_col),
                )
            )

        if is_sel:
            tag_txt = "A" if is_a else "B"
            tag_col = COLOR_BLUE if is_a else COLOR_CYAN
            bx, by = x + radius * 0.72, y - radius * 0.72
            shapes.append(cv.Circle(bx, by, 8.5, paint=ft.Paint(color="#0F172A", style=ft.PaintingStyle.FILL)))
            shapes.append(cv.Circle(bx, by, 8.5, paint=ft.Paint(color=tag_col, stroke_width=1.4, style=ft.PaintingStyle.STROKE)))
            shapes.append(
                cv.Text(
                    bx, by, value=tag_txt, alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=9.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=tag_col),
                )
            )

        ca, sa = math.cos(ang), math.sin(ang)
        lbl_dist = radius + 12.0
        lx = x + ca * lbl_dist
        ly = y + sa * lbl_dist
        if abs(ca) < 0.35:
            align = ft.Alignment.BOTTOM_CENTER if sa < 0 else ft.Alignment.TOP_CENTER
        elif ca > 0:
            align = ft.Alignment.CENTER_LEFT
        else:
            align = ft.Alignment.CENTER_RIGHT

        lbl_w = approx_text_width(user, 11.5, mono=False) + 14.0
        lbl_h = 20.0
        if align == ft.Alignment.CENTER_LEFT:
            px1, py1 = lx - 4.0, ly - lbl_h / 2.0
            tx, ty = lx + 2.0, ly
        elif align == ft.Alignment.CENTER_RIGHT:
            px1, py1 = lx - lbl_w + 4.0, ly - lbl_h / 2.0
            tx, ty = lx - 2.0, ly
        elif align == ft.Alignment.BOTTOM_CENTER:
            px1, py1 = lx - lbl_w / 2.0, ly - lbl_h
            tx, ty = lx, ly - lbl_h / 2.0
            align = ft.Alignment.CENTER
        else:
            px1, py1 = lx - lbl_w / 2.0, ly
            tx, ty = lx, ly + lbl_h / 2.0
            align = ft.Alignment.CENTER

        shapes.append(cv.Rect(px1, py1, lbl_w, lbl_h, border_radius=6, paint=self._paint_pill_bg))
        shapes.append(
            cv.Text(
                tx, ty, value=user, alignment=align,
                style=self._style_label_bright if (is_sel or is_mut) else self._style_label_dim,
            )
        )

        deg = len(self.graph_engine.adj.get(user, set()))
        role = self.graph_engine.roles.get(user, "LinkedIn Member")
        hitboxes.append((
            "circle", (x, y, radius), "graph_node", user, user,
            [role, f"Connections (deg): {deg}", "Click: Select A  |  Shift/Right-Click: Select B"],
        ))

    def draw_graph(
        self,
        selected_a=None,
        selected_b=None,
        mutuals=None,
        active_pulses=None,
        shockwaves=None,
        node_scales=None,
        shared_edge_progress: float = 1.0,
        revealed_mutuals=None,
        highlight_tint=None,
        pulse_offset: float = 0.0,
        banner_text: str | None = None,
        override_coords=None,
        suppressed_edge=None,
        highlighted_edge=None,
        severing_edge=None,
    ):
        if self.current_tab != "network":
            return
        w, h = self.width or 600.0, self.height or 540.0
        mutuals = mutuals or set()
        active_mutuals = revealed_mutuals if revealed_mutuals is not None else mutuals
        node_scales = node_scales or {}
        highlight_tint = highlight_tint or {}

        users = self.graph_engine.get_users()
        if not users:
            self._prev_graph_coords = {}
            self._commit_scene([
                cv.Text(
                    w / 2, h / 2,
                    value="[ Graph is empty — add members on the left ]",
                    alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=14, color=TEXT_DIM),
                )
            ])
            return

        legend_items = [
            (COLOR_BLUE, "Selected Members (A & B)"),
            (COLOR_GREEN, "Mutual Connection(s)"),
            (COLOR_YELLOW, "Shared Edges"),
        ]
        coords, angles, base_radius = self._graph_layout_coords(users, w, h, has_banner=bool(banner_text))
        if override_coords:
            for u, pt in override_coords.items():
                if u in coords:
                    coords[u] = pt
        else:
            self._prev_graph_coords = dict(coords)

        suppressed_key = tuple(sorted(suppressed_edge)) if suppressed_edge else None
        hl_key = tuple(sorted((highlighted_edge[0], highlighted_edge[1]))) if highlighted_edge else None

        # Users whose appearance varies per animation/pulse frame live in fx_shapes
        fx_users = set(node_scales.keys()) | set(highlight_tint.keys()) | set(active_mutuals)
        if selected_a:
            fx_users.add(selected_a)
        if selected_b:
            fx_users.add(selected_b)
        if override_coords:
            fx_users.update(users)

        edge_sig = tuple(sorted(
            tuple(sorted((u, v)))
            for u in users
            for v in self.graph_engine.adj.get(u, set())
        ))
        shared_full = bool(selected_a and selected_b and active_mutuals and shared_edge_progress >= 1.0 and not override_coords)
        base_key = (
            "graph", w, h, tuple(users), edge_sig,
            selected_a, selected_b, tuple(sorted(active_mutuals)),
            suppressed_key, hl_key, bool(override_coords),
            bool(banner_text), tuple(sorted(fx_users)), shared_full,
        )

        def build_base(base_hbs: list) -> list[cv.Shape]:
            b_shapes: list[cv.Shape] = []
            if not override_coords:
                drawn = set()
                for u in users:
                    for v in self.graph_engine.adj.get(u, set()):
                        key = tuple(sorted([u, v]))
                        if key in drawn or key == suppressed_key or key == hl_key:
                            continue
                        drawn.add(key)
                        if u not in coords or v not in coords:
                            continue
                        x1, y1 = coords[u]
                        x2, y2 = coords[v]
                        is_shared = bool(
                            selected_a and selected_b and active_mutuals
                            and (
                                ((u == selected_a or u == selected_b) and v in active_mutuals)
                                or ((v == selected_a or v == selected_b) and u in active_mutuals)
                            )
                        )
                        if is_shared:
                            continue
                        is_direct = bool(selected_a and selected_b and key == tuple(sorted([selected_a, selected_b])))
                        touches_a = bool(selected_a and (u == selected_a or v == selected_a))
                        touches_b = bool(selected_b and (u == selected_b or v == selected_b))
                        if is_direct:
                            b_shapes.append(cv.Line(x1, y1, x2, y2, paint=self._paint_edge_direct))
                        elif selected_a and selected_b:
                            p = self._paint_edge_a if touches_a else (self._paint_edge_b if touches_b else self._paint_edge_dim)
                            b_shapes.append(cv.Line(x1, y1, x2, y2, paint=p))
                        else:
                            b_shapes.append(cv.Line(x1, y1, x2, y2, paint=self._paint_edge_default))

                if shared_full:
                    for m in active_mutuals:
                        for src in (selected_a, selected_b):
                            if src in coords and m in coords and self.graph_engine.has_connection(src, m):
                                x1, y1 = coords[src]
                                x2, y2 = coords[m]
                                b_shapes.append(
                                    cv.Line(
                                        x1, y1, x2, y2,
                                        paint=ft.Paint(color=with_alpha(COLOR_YELLOW, 0.30), stroke_width=8.0, stroke_cap=ft.StrokeCap.ROUND),
                                    )
                                )
                                b_shapes.append(
                                    cv.Line(
                                        x1, y1, x2, y2,
                                        paint=ft.Paint(color=COLOR_YELLOW, stroke_width=3.2, stroke_cap=ft.StrokeCap.ROUND),
                                    )
                                )

                dummy_badges: list[tuple[float, float]] = []
                for user in users:
                    if user not in fx_users:
                        x, y = coords[user]
                        self._draw_graph_node(
                            b_shapes, base_hbs, user, x, y, angles[user], base_radius,
                            1.0, selected_a, selected_b, active_mutuals, {}, dummy_badges,
                        )
            self._add_legend(b_shapes, legend_items)
            return b_shapes

        fx_shapes: list[cv.Shape] = []
        fx_hbs: list = []

        # Dynamic edges during node_spawn (override_coords) or highlighted_edge
        if override_coords:
            drawn = set()
            for u in users:
                for v in self.graph_engine.adj.get(u, set()):
                    key = tuple(sorted([u, v]))
                    if key in drawn or key == suppressed_key:
                        continue
                    drawn.add(key)
                    if u in coords and v in coords:
                        fx_shapes.append(cv.Line(coords[u][0], coords[u][1], coords[v][0], coords[v][1], paint=self._paint_edge_default))

        if highlighted_edge:
            hu, hv, h_col, h_str = highlighted_edge
            if hu in coords and hv in coords:
                x1, y1 = coords[hu]
                x2, y2 = coords[hv]
                fx_shapes.append(
                    cv.Line(
                        x1, y1, x2, y2,
                        paint=ft.Paint(
                            color=with_alpha(h_col, 0.45 * max(0.0, min(1.0, h_str))),
                            stroke_width=5.0, stroke_cap=ft.StrokeCap.ROUND,
                        ),
                    )
                )
                fx_shapes.append(
                    cv.Line(x1, y1, x2, y2, paint=ft.Paint(color=h_col, stroke_width=2.4, stroke_cap=ft.StrokeCap.ROUND))
                )

        if severing_edge:
            su, sv, st = severing_edge
            if su in coords and sv in coords:
                x1, y1 = coords[su]
                x2, y2 = coords[sv]
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                retract = ease_out_quart(st)
                sx1, sy1 = lerp(mx, x1, retract), lerp(my, y1, retract)
                sx2, sy2 = lerp(mx, x2, retract), lerp(my, y2, retract)
                if st < 0.92:
                    rcol = with_alpha(COLOR_RED, max(0.15, 1.0 - st * 0.8))
                    fx_shapes.append(cv.Line(x1, y1, sx1, sy1, paint=ft.Paint(color=rcol, stroke_width=3.0)))
                    fx_shapes.append(cv.Line(x2, y2, sx2, sy2, paint=ft.Paint(color=rcol, stroke_width=3.0)))
                    self._add_particle(fx_shapes, sx1, sy1, 3.6, COLOR_ORANGE, halo=True, alpha=1.0 - st)
                    self._add_particle(fx_shapes, sx2, sy2, 3.6, COLOR_ORANGE, halo=True, alpha=1.0 - st)

        if active_pulses:
            for from_u, to_u, prog, p_col in active_pulses:
                if from_u in coords and to_u in coords:
                    x1, y1 = coords[from_u]
                    x2, y2 = coords[to_u]
                    self._add_comet_beam(fx_shapes, x1, y1, x2, y2, prog, p_col, width=2.8, head_r=4.6)

        if selected_a and selected_b and active_mutuals and shared_edge_progress > 0:
            for m in active_mutuals:
                for src in (selected_a, selected_b):
                    if src in coords and m in coords and self.graph_engine.has_connection(src, m):
                        x1, y1 = coords[src]
                        x2, y2 = coords[m]
                        if not shared_full:
                            ex = lerp(x1, x2, shared_edge_progress)
                            ey = lerp(y1, y2, shared_edge_progress)
                            fx_shapes.append(
                                cv.Line(
                                    x1, y1, ex, ey,
                                    paint=ft.Paint(color=with_alpha(COLOR_YELLOW, 0.30), stroke_width=8.0, stroke_cap=ft.StrokeCap.ROUND),
                                )
                            )
                            fx_shapes.append(
                                cv.Line(
                                    x1, y1, ex, ey,
                                    paint=ft.Paint(color=COLOR_YELLOW, stroke_width=3.2, stroke_cap=ft.StrokeCap.ROUND),
                                )
                            )
                            if shared_edge_progress < 1.0:
                                self._add_particle(fx_shapes, ex, ey, 5.5, "#FFFFFF", halo=True)
                        elif pulse_offset > 0:
                            spark_t = ((pulse_offset + (sum(ord(c) for c in src + m) % 50)) % 100) / 100.0
                            self._add_particle(fx_shapes, lerp(x1, x2, spark_t), lerp(y1, y2, spark_t), 3.6, "#FFFFFF", halo=True)

        self._add_shockwaves(fx_shapes, coords, shockwaves)

        mutual_badges: list[tuple[float, float]] = []
        for user in users:
            if user in fx_users:
                x, y = coords[user]
                self._draw_graph_node(
                    fx_shapes, fx_hbs, user, x, y, angles[user], base_radius,
                    node_scales.get(user, 1.0), selected_a, selected_b, active_mutuals, highlight_tint, mutual_badges,
                )

        for bx, by in mutual_badges:
            self._add_floating_badge(
                fx_shapes, bx, by, "✓ MUTUAL",
                bg_col="#064E3B", fg_col=COLOR_GREEN, border_col=COLOR_GREEN, font_size=10.0,
            )

        if banner_text:
            self._add_floating_badge(
                fx_shapes, w / 2.0, 24.0, banner_text,
                bg_col="#0F172A", fg_col=COLOR_CYAN, border_col=COLOR_BLUE, font_size=11.0,
            )

        self._commit_layers(base_key, build_base, fx_shapes, fx_hbs)

    def animate_mutual_discovery(self, u1: str, u2: str, mutuals: set[str]):
        self.last_mutual_data = (u1, u2, mutuals)
        adj_a = self.graph_engine.adj.get(u1, set())
        adj_b = self.graph_engine.adj.get(u2, set())
        mutual_set = set(mutuals)
        a_smaller = len(adj_a) <= len(adj_b)
        small_u, large_u = (u1, u2) if a_smaller else (u2, u1)
        small_adj = adj_a if a_smaller else adj_b
        small_col = COLOR_BLUE if a_smaller else COLOR_CYAN
        large_col = COLOR_CYAN if a_smaller else COLOR_BLUE

        def draw_p1(t: float):
            eased = ease_out_quart(t)
            waves = [(u1, eased, COLOR_BLUE), (u2, eased, COLOR_CYAN)]
            scale = 1.0 + 0.28 * math.sin(t * math.pi)
            self.on_status(
                f"[Phase 1/3] |adj[{u1.split()[0]}]|={len(adj_a)} vs |adj[{u2.split()[0]}]|={len(adj_b)} — Selecting smaller set '{small_u.split()[0]}'…"
            )
            banner = f"SCANNING: |adj[{u1.split()[0]}]|={len(adj_a)} vs |adj[{u2.split()[0]}]|={len(adj_b)} -> Probing '{small_u.split()[0]}'"
            self.draw_graph(
                selected_a=u1, selected_b=u2, mutuals=set(),
                shockwaves=waves, node_scales={u1: scale, u2: scale},
                shared_edge_progress=0.0, banner_text=banner,
            )

        def draw_p2(t: float):
            eased = ease_in_out_cubic(t)
            pulses = [(small_u, nb, eased, small_col) for nb in small_adj]
            if t > 0.35 and mutual_set:
                confirm_prog = ease_out_quart((t - 0.35) / 0.65)
                for m in mutual_set:
                    pulses.append((large_u, m, confirm_prog, large_col))

            scan_tint = {}
            if t > 0.28:
                strength = (t - 0.28) / 0.72
                for nb in small_adj:
                    if nb != large_u:
                        if nb in mutual_set and t > 0.55:
                            hit_str = (t - 0.55) / 0.45
                            scan_tint[nb] = lerp_color(ENGINE_CARD, "#065F46", hit_str)
                        else:
                            scan_tint[nb] = lerp_color(ENGINE_CARD, "#1E3A8A", strength * 0.65)

            sparks = []
            if t > 0.62:
                spark_prog = (t - 0.62) / 0.38
                for m in mutual_set:
                    sparks.append((m, spark_prog, COLOR_GREEN))

            self.on_status(
                f"[Phase 2/3] Probing {len(small_adj)} neighbor(s) of '{small_u.split()[0]}' in O(1) hash lookup…"
            )
            banner = f"INTERSECTING: Probing {len(small_adj)} edge(s) of '{small_u.split()[0]}' against adj[{large_u.split()[0]}]"
            self.draw_graph(
                selected_a=u1, selected_b=u2, mutuals=set(),
                active_pulses=pulses, highlight_tint=scan_tint,
                shockwaves=sparks, shared_edge_progress=0.0, banner_text=banner,
            )

        def draw_p3(t: float):
            eased = ease_out_quart(t)
            waves = []
            scales = {u1: 1.0, u2: 1.0}
            fade_tint = {}
            if t < 0.38:
                fade_k = 1.0 - (t / 0.38)
                for nb in small_adj:
                    if nb not in (u1, u2) and nb not in mutual_set:
                        fade_tint[nb] = lerp_color(ENGINE_CARD, "#1E3A8A", fade_k * 0.65)

            if mutual_set:
                for m in mutual_set:
                    waves.append((m, (t * 1.3) % 1.0, COLOR_GREEN))
                    scales[m] = 1.0 + 0.30 * (1.0 - ease_out_bounce(min(1.0, t * 1.15)))
                banner = f"✓ MUTUAL DISCOVERY: {len(mutual_set)} Mutual(s) in O(min(deg(A), deg(B)))"
                self.on_status(
                    f"✓ [Phase 3/3] Found {len(mutual_set)} mutual connection(s): {', '.join(sorted(mutual_set))}"
                )
            else:
                waves.extend([(u1, t, COLOR_RED), (u2, t, COLOR_RED)])
                banner = f"✗ EMPTY SET: adj[{u1.split()[0]}] ∩ adj[{u2.split()[0]}] = ∅"
                self.on_status(
                    f"▸  Intersection → ∅ (No shared connections between '{u1.split()[0]}' and '{u2.split()[0]}')."
                )

            self.draw_graph(
                selected_a=u1, selected_b=u2, mutuals=mutual_set,
                shockwaves=waves, node_scales=scales, highlight_tint=fade_tint,
                shared_edge_progress=eased,
                revealed_mutuals=mutual_set if t > 0.08 else set(),
                banner_text=banner,
            )

        def start_pulse():
            self.start_pulse(
                "network",
                lambda: self.last_mutual_data == (u1, u2, mutual_set),
                lambda elapsed: self.draw_graph(
                    selected_a=u1,
                    selected_b=u2,
                    mutuals=mutual_set,
                    node_scales={
                        **{m: 1.0 + 0.08 * ((math.sin(elapsed * 3.0) + 1.0) / 2.0) for m in mutual_set},
                        u1: 1.0 + 0.04 * math.cos(elapsed * 3.0),
                        u2: 1.0 + 0.04 * math.cos(elapsed * 3.0),
                    },
                    shared_edge_progress=1.0,
                    pulse_offset=elapsed * 55.0,
                ),
            )

        self.run_stages(
            "network",
            [(0.48, draw_p1), (0.72, draw_p2), (0.76, draw_p3)],
            on_complete=start_pulse,
            finalize_fn=lambda: self.draw_graph(
                selected_a=u1, selected_b=u2, mutuals=mutual_set, shared_edge_progress=1.0
            ),
        )

    def animate_node_spawn(self, user: str):
        prev_coords = dict(self._prev_graph_coords)
        users = self.graph_engine.get_users()

        def draw_step(t: float):
            target_coords, _, _ = self._graph_layout_coords(users, self.width, self.height, has_banner=True)
            eased_pos = ease_out_quart(t)
            interp_coords = {}
            for u, (tx, ty) in target_coords.items():
                if u in prev_coords:
                    ox, oy = prev_coords[u]
                    interp_coords[u] = (lerp(ox, tx, eased_pos), lerp(oy, ty, eased_pos))
                else:
                    interp_coords[u] = (tx, ty)
            scale = max(0.05, ease_out_back(t))
            self.draw_graph(
                shockwaves=[(user, t, COLOR_CYAN)],
                node_scales={user: scale},
                override_coords=interp_coords,
                banner_text=f"MEMBER ADDED: '{user}' inserted into Adjacency List in O(1)",
            )

        self.run_stages(
            "network",
            [(0.45, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
            finalize_prev=False,
        )

    def animate_edge_link(self, u: str, v: str):
        def draw_step(t: float):
            if t < 0.55:
                p = ease_out_quart(t / 0.55) * 0.5
                self.draw_graph(
                    active_pulses=[(u, v, p, COLOR_CYAN), (v, u, p, COLOR_BLUE)],
                    suppressed_edge=(u, v),
                    banner_text=f"LINKING: Adding undirected edge '{u.split()[0]}' <-> '{v.split()[0]}'",
                )
            else:
                bt = (t - 0.55) / 0.45
                coords = self._prev_graph_coords
                waves = [(u, bt, COLOR_BLUE), (v, bt, COLOR_CYAN)]
                if u in coords and v in coords:
                    mx = (coords[u][0] + coords[v][0]) / 2.0
                    my = (coords[u][1] + coords[v][1]) / 2.0
                    waves.append(((mx, my), bt, COLOR_YELLOW))
                self.draw_graph(
                    shockwaves=waves,
                    highlighted_edge=(u, v, COLOR_CYAN, 1.0 - bt * 0.4),
                    banner_text=f"✓ LINKED: O(1) symmetric insert into adj[{u.split()[0]}] & adj[{v.split()[0]}]",
                )

        self.run_stages(
            "network",
            [(0.56, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
            finalize_prev=False,
        )

    def animate_edge_unlink(self, u: str, v: str):
        def draw_step(t: float):
            self.draw_graph(
                shockwaves=[(u, t, COLOR_RED), (v, t, COLOR_RED)],
                severing_edge=(u, v, t),
                banner_text=f"UNLINKING: Removing edge '{u.split()[0]}' <-> '{v.split()[0]}' in O(1)",
            )

        self.run_stages(
            "network",
            [(0.42, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
            finalize_prev=False,
        )

    # ==========================================================================
    # 2. MAX-HEAP PRIORITY QUEUE VISUALIZATION & ANIMATIONS
    # ==========================================================================
    def _heap_positions(self, n: int, w: float, h: float, top_y: float = 78.0, bottom_pad: float = 122.0):
        if n == 0:
            return []
        d_max = math.floor(math.log2(n))
        avail_h = max(140.0, h - top_y - bottom_pad)
        v_gap = min(84.0, avail_h / max(1.0, d_max + 0.8))
        positions = []
        for i in range(n):
            depth = math.floor(math.log2(i + 1))
            level_idx = i - ((1 << depth) - 1)
            num_in_lvl = 1 << depth
            slot_w = (w - 36.0) / num_in_lvl
            x = 18.0 + (level_idx + 0.5) * slot_w
            y = top_y + depth * v_gap
            positions.append((x, y))
        return positions

    def _draw_heap_node(
        self,
        shapes: list[cv.Shape],
        hitboxes: list,
        i: int,
        post,
        x: float,
        y: float,
        radius: float,
        sc: float,
        n: int,
        highlight_idx,
        highlight_color: str,
        swap_pair,
        comparison_pair,
        sibling_idx,
    ):
        r = radius * sc
        is_swapping = swap_pair and (i in swap_pair)
        is_comp_node = comparison_pair and (i in comparison_pair)
        is_sib_node = sibling_idx is not None and i == sibling_idx

        if is_swapping or is_comp_node:
            self._add_glow(shapes, x, y, r, COLOR_YELLOW)
            fill, outline, ow = "#7C2D12", COLOR_YELLOW, 3.0
        elif is_sib_node:
            self._add_glow(shapes, x, y, r, COLOR_CYAN, alpha=0.8)
            fill, outline, ow = "#164E63", COLOR_CYAN, 2.4
        elif i == highlight_idx:
            self._add_glow(shapes, x, y, r, highlight_color)
            fill = "#3B0764" if highlight_color == COLOR_PURPLE else "#14532D"
            outline, ow = highlight_color, 3.0
        elif i == 0:
            self._add_glow(shapes, x, y, r, COLOR_GREEN, alpha=0.85)
            fill, outline, ow = "#1E293B", COLOR_GREEN, 2.6
        else:
            fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.8

        shapes.append(
            cv.Circle(
                x, y, r,
                paint=ft.Paint(
                    style=ft.PaintingStyle.FILL,
                    gradient=ft.PaintRadialGradient(
                        center=(x - r * 0.25, y - r * 0.25),
                        radius=max(1.0, r * 1.4),
                        colors=[lerp_color(fill, "#FFFFFF", 0.14), fill],
                    ),
                ),
            )
        )
        shapes.append(
            cv.Circle(
                x, y, r,
                paint=self._paint_node_border if (outline == ENGINE_BORDER and ow == 1.8) else ft.Paint(color=outline, stroke_width=ow, style=ft.PaintingStyle.STROKE),
            )
        )
        if sc > 0.35:
            shapes.append(
                cv.Text(
                    x, y, value=str(post.score), alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(
                        size=max(10.0, 12.5 * min(1.25, sc)),
                        weight=ft.FontWeight.BOLD, font_family="Consolas", color="#FFFFFF",
                    ),
                )
            )

        ix, iy = x - r * 0.72, y - r * 0.72
        shapes.append(cv.Rect(ix - 10, iy - 8, 20, 16, border_radius=4, paint=ft.Paint(color="#0F172A", style=ft.PaintingStyle.FILL)))
        shapes.append(cv.Rect(ix - 10, iy - 8, 20, 16, border_radius=4, paint=ft.Paint(color=outline, stroke_width=1.0, style=ft.PaintingStyle.STROKE)))
        shapes.append(
            cv.Text(
                ix, iy, value=str(i), alignment=ft.Alignment.CENTER,
                style=ft.TextStyle(size=9.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=COLOR_CYAN),
            )
        )

        first_name = post.author.split()[0]
        lbl_w = approx_text_width(first_name, 11.5) + 12.0
        ly = y + r + 14.0
        shapes.append(cv.Rect(x - lbl_w / 2, ly - 9, lbl_w, 18, border_radius=5, paint=self._paint_pill_bg))
        shapes.append(cv.Text(x, ly, value=first_name, alignment=ft.Alignment.CENTER, style=self._style_label_bright))

        p_idx = (i - 1) // 2 if i > 0 else None
        l_idx = 2 * i + 1 if 2 * i + 1 < n else None
        r_idx = 2 * i + 2 if 2 * i + 2 < n else None
        snippet = post.content if len(post.content) <= 58 else post.content[:55] + "…"
        hitboxes.append((
            "circle", (x, y, r), "heap_node", (i, post),
            f"[{i}] {post.author}  ·  Score {post.score}",
            [f"\"{snippet}\"", f"Parent: {p_idx}  |  Left: {l_idx}  |  Right: {r_idx}"],
        ))

    def draw_heap_tree(
        self,
        highlight_idx=None,
        highlight_color=COLOR_PURPLE,
        swap_pair=None,
        t_anim: float = 1.0,
        arc_dir: int = 1,
        comparison_pair=None,
        compare_prog: float = 1.0,
        sibling_idx=None,
        popped_post=None,
        popped_y_offset: float = 0.0,
        popped_alpha: float = 1.0,
        node_scales=None,
        shockwaves=None,
        banner_text: str | None = None,
        override_nodes=None,
        hidden_indices=None,
        flying_node=None,
    ):
        if self.current_tab != "feed":
            return
        w, h = self.width or 600.0, self.height or 540.0
        nodes = override_nodes if override_nodes is not None else self.feed_engine.tree_nodes
        n = len(nodes)
        node_scales = node_scales or {}
        hidden_indices = hidden_indices or set()

        if n == 0 and not popped_post and not flying_node:
            self._commit_scene([
                cv.Text(
                    w / 2, h / 2,
                    value="[ Feed Priority Queue is Empty ]",
                    alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=14, color=TEXT_DIM),
                )
            ])
            return

        legend_items = [
            (COLOR_GREEN, "Root (Max Score Post)"),
            (COLOR_YELLOW, "Heapify Swapping Nodes"),
            (COLOR_PURPLE, "Newly Inserted / Sifting"),
        ]
        legend_w, legend_h, _ = self._legend_dimensions(legend_items)
        top_y = 94.0 if popped_post else (78.0 if banner_text else 64.0)
        bottom_pad = max(120.0, legend_h + 28.0)
        pos = self._heap_positions(n, w, h, top_y=top_y, bottom_pad=bottom_pad)

        d_max = math.floor(math.log2(n)) if n > 0 else 0
        max_lvl = 1 << d_max
        slot_w = (w - 36.0) / max(1, max_lvl)
        radius = min(25.0, max(13.0, slot_w * 0.34))

        fx_indices = set(node_scales.keys()) | set(hidden_indices) | {0}
        if highlight_idx is not None:
            fx_indices.add(highlight_idx)
        if swap_pair:
            fx_indices.update(swap_pair)
        if comparison_pair:
            fx_indices.update(comparison_pair)
        if sibling_idx is not None:
            fx_indices.add(sibling_idx)

        node_sig = tuple((p.post_id, p.score) for p in nodes)
        base_key = (
            "heap", w, h, top_y, node_sig,
            highlight_idx, highlight_color, swap_pair, comparison_pair, sibling_idx,
            tuple(sorted(hidden_indices)), tuple(sorted(fx_indices)),
        )

        strip_max_w = max(180.0, w - legend_w - 36.0)
        max_cells = min(n, max(1, int((strip_max_w - 30.0) // 44.0)))
        cell_w = min(60.0, max(36.0, (strip_max_w - 34.0 - max(0, max_cells - 1) * 4.0) / max_cells))
        cell_h = 38.0
        strip_y = h - cell_h - 14.0

        def build_base(base_hbs: list) -> list[cv.Shape]:
            b_shapes: list[cv.Shape] = []
            for i in range(1, n):
                if i in hidden_indices or ((i - 1) // 2) in hidden_indices:
                    continue
                parent = (i - 1) // 2
                is_comp = comparison_pair and ((parent, i) == comparison_pair or (i, parent) == comparison_pair)
                is_sib = sibling_idx is not None and i == sibling_idx and comparison_pair and parent == comparison_pair[0]
                if not is_comp and not is_sib:
                    b_shapes.append(cv.Line(pos[parent][0], pos[parent][1], pos[i][0], pos[i][1], paint=self._paint_heap_edge))

            for i, post in enumerate(nodes):
                if i not in fx_indices and i not in hidden_indices:
                    self._draw_heap_node(
                        b_shapes, base_hbs, i, post, pos[i][0], pos[i][1], radius, 1.0, n,
                        highlight_idx, highlight_color, swap_pair, comparison_pair, sibling_idx,
                    )

            b_shapes.append(
                cv.Text(
                    14.0, strip_y - 13.0, value="HEAP ARRAY BACKING (tree_nodes[])",
                    alignment=ft.Alignment.CENTER_LEFT,
                    style=ft.TextStyle(size=10.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=TEXT_MUTED),
                )
            )
            for idx in range(max_cells):
                if idx in hidden_indices:
                    continue
                post = nodes[idx]
                cx1 = 14.0 + idx * (cell_w + 4.0)
                is_sw = swap_pair and idx in swap_pair
                is_cp = comparison_pair and idx in comparison_pair
                is_hl = idx == highlight_idx
                c_out = COLOR_YELLOW if (is_sw or is_cp) else (highlight_color if is_hl else (COLOR_GREEN if idx == 0 else ENGINE_BORDER))
                c_bg = "#3B0764" if is_hl and highlight_color == COLOR_PURPLE else (
                    "#7C2D12" if (is_sw or is_cp) else ("#14532D" if idx == 0 else ENGINE_CARD)
                )
                b_shapes.append(cv.Rect(cx1, strip_y, cell_w, cell_h, border_radius=6, paint=ft.Paint(color=c_bg, style=ft.PaintingStyle.FILL)))
                b_shapes.append(cv.Rect(cx1, strip_y, cell_w, cell_h, border_radius=6, paint=ft.Paint(color=c_out, stroke_width=1.5, style=ft.PaintingStyle.STROKE)))
                b_shapes.append(
                    cv.Text(
                        cx1 + cell_w / 2, strip_y + 11.5, value=f"[{idx}]", alignment=ft.Alignment.CENTER,
                        style=ft.TextStyle(size=9.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=COLOR_CYAN),
                    )
                )
                b_shapes.append(
                    cv.Text(
                        cx1 + cell_w / 2, strip_y + 26.5, value=str(post.score), alignment=ft.Alignment.CENTER,
                        style=ft.TextStyle(size=11.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color="#FFFFFF"),
                    )
                )
                base_hbs.append((
                    "rect", (cx1, strip_y, cx1 + cell_w, strip_y + cell_h),
                    "heap_node", (idx, post),
                    f"Array [{idx}] {post.author}  ·  Score {post.score}",
                    [post.content[:58] + ("…" if len(post.content) > 58 else "")],
                ))
            if n > max_cells:
                b_shapes.append(
                    cv.Text(
                        14.0 + max_cells * (cell_w + 4.0) + 6.0, strip_y + cell_h / 2.0,
                        value=f"+{n - max_cells}", alignment=ft.Alignment.CENTER_LEFT,
                        style=ft.TextStyle(size=11.0, weight=ft.FontWeight.BOLD, font_family="Consolas", color=TEXT_DIM),
                    )
                )
            self._add_legend(b_shapes, legend_items)
            return b_shapes

        fx_shapes: list[cv.Shape] = []
        fx_hbs: list = []

        # Highlighted edges in FX layer
        if comparison_pair:
            for i in range(1, n):
                if i in hidden_indices or ((i - 1) // 2) in hidden_indices:
                    continue
                parent = (i - 1) // 2
                px, py = pos[parent]
                cx, cy = pos[i]
                is_comp = (parent, i) == comparison_pair or (i, parent) == comparison_pair
                is_sib = sibling_idx is not None and i == sibling_idx and parent == comparison_pair[0]
                if is_comp:
                    fx_shapes.append(cv.Line(px, py, cx, cy, paint=ft.Paint(color=COLOR_YELLOW, stroke_width=3.2)))
                elif is_sib:
                    fx_shapes.append(cv.Line(px, py, cx, cy, paint=ft.Paint(color=COLOR_CYAN, stroke_width=2.2, stroke_dash_pattern=[5, 3])))

        if popped_post and pos:
            drift_x = min(96.0, w * 0.16) * (1.0 - popped_alpha)
            rx = max(radius + 18.0, pos[0][0] - drift_x)
            ry = max(58.0, pos[0][1] - popped_y_offset * 0.55)
            self._add_glow(fx_shapes, rx, ry, radius, COLOR_YELLOW, alpha=popped_alpha)
            fx_shapes.append(cv.Circle(rx, ry, radius, paint=ft.Paint(color=with_alpha("#78350F", popped_alpha), style=ft.PaintingStyle.FILL)))
            fx_shapes.append(cv.Circle(rx, ry, radius, paint=ft.Paint(color=with_alpha(COLOR_YELLOW, popped_alpha), stroke_width=3.0, style=ft.PaintingStyle.STROKE)))
            fx_shapes.append(
                cv.Text(
                    rx, ry, value=str(popped_post.score), alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=12.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=with_alpha("#FFFFFF", popped_alpha)),
                )
            )
            fx_shapes.append(
                cv.Text(
                    rx, max(42.0, ry - radius - 12.0), value="★ POPPED", alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=10.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=with_alpha(COLOR_YELLOW, popped_alpha)),
                )
            )

        if comparison_pair and len(pos) > max(comparison_pair):
            p1, p2 = pos[comparison_pair[0]], pos[comparison_pair[1]]
            if sibling_idx is not None and sibling_idx < len(pos):
                ps = pos[sibling_idx]
                self._add_comet_beam(fx_shapes, p1[0], p1[1], ps[0], ps[1], compare_prog, COLOR_CYAN, width=2.0, head_r=3.5)
            self._add_comet_beam(fx_shapes, p1[0], p1[1], p2[0], p2[1], compare_prog, COLOR_YELLOW, width=3.0, head_r=4.8)

        self._add_shockwaves(fx_shapes, pos, shockwaves)

        for i in sorted(fx_indices):
            if i >= n or i in hidden_indices:
                continue
            post = nodes[i]
            x, y = pos[i]
            if swap_pair and (i == swap_pair[0] or i == swap_pair[1]):
                a_idx, b_idx = swap_pair
                ax, ay = pos[a_idx]
                bx, by = pos[b_idx]
                t = ease_in_out_cubic(t_anim)
                dx, dy = bx - ax, by - ay
                dist = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / dist, dx / dist
                arc_h = min(40.0, dist * 0.35) * math.sin(t * math.pi) * arc_dir
                if i == a_idx:
                    x = lerp(ax, bx, t) + nx * arc_h
                    y = lerp(ay, by, t) + ny * arc_h
                else:
                    x = lerp(bx, ax, t) - nx * arc_h
                    y = lerp(by, ay, t) - ny * arc_h
                for k, dt in enumerate((0.10, 0.20, 0.30)):
                    raw_sub = max(0.0, t_anim - dt)
                    if raw_sub <= 0.0:
                        continue
                    sub_t = ease_in_out_cubic(raw_sub)
                    sub_arch = min(40.0, dist * 0.35) * math.sin(sub_t * math.pi) * arc_dir
                    tx = (lerp(ax, bx, sub_t) + nx * sub_arch) if i == a_idx else (lerp(bx, ax, sub_t) - nx * sub_arch)
                    ty = (lerp(ay, by, sub_t) + ny * sub_arch) if i == a_idx else (lerp(by, ay, sub_t) - ny * sub_arch)
                    fx_shapes.append(
                        cv.Circle(
                            tx, ty, radius * (0.84 - k * 0.12),
                            paint=ft.Paint(color=with_alpha(COLOR_YELLOW, 0.60 - k * 0.18), stroke_width=1.4, style=ft.PaintingStyle.STROKE),
                        )
                    )
            self._draw_heap_node(
                fx_shapes, fx_hbs, i, post, x, y, radius, node_scales.get(i, 1.0), n,
                highlight_idx, highlight_color, swap_pair, comparison_pair, sibling_idx,
            )

        if flying_node and pos:
            f_post, from_idx, to_idx, f_t = flying_node
            if 0 <= from_idx < len(pos) and 0 <= to_idx < len(pos):
                fx1, fy1 = pos[from_idx]
                fx2, fy2 = pos[to_idx]
                et = ease_in_out_cubic(f_t)
                fx = lerp(fx1, fx2, et) + math.sin(et * math.pi) * min(55.0, w * 0.10)
                fy = lerp(fy1, fy2, et)
                self._add_comet_beam(fx_shapes, fx1, fy1, fx, fy, 1.0, COLOR_PURPLE, width=2.4, head_r=4.0, trail_len=0.35)
                self._add_glow(fx_shapes, fx, fy, radius, COLOR_PURPLE)
                fx_shapes.append(cv.Circle(fx, fy, radius, paint=ft.Paint(color="#3B0764", style=ft.PaintingStyle.FILL)))
                fx_shapes.append(cv.Circle(fx, fy, radius, paint=ft.Paint(color=COLOR_PURPLE, stroke_width=3.0, style=ft.PaintingStyle.STROKE)))
                fx_shapes.append(
                    cv.Text(
                        fx, fy, value=str(f_post.score), alignment=ft.Alignment.CENTER,
                        style=ft.TextStyle(size=12.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color="#FFFFFF"),
                    )
                )
                self._add_floating_badge(
                    fx_shapes, fx, fy - radius - 16.0, f"[{from_idx}] -> [0]",
                    bg_col="#3B0764", fg_col=COLOR_PURPLE, border_col=COLOR_PURPLE, font_size=10.0,
                )

        if banner_text:
            self._add_floating_badge(
                fx_shapes, w / 2.0, 24.0, banner_text,
                bg_col="#0F172A", fg_col=COLOR_CYAN, border_col=COLOR_PURPLE, font_size=11.0,
            )

        self._commit_layers(base_key, build_base, fx_shapes, fx_hbs)

    def _start_feed_pulse(self):
        self.start_pulse(
            "feed",
            lambda: bool(self.feed_engine.tree_nodes),
            lambda elapsed: self.draw_heap_tree(
                highlight_idx=self.selected_heap_idx,
                highlight_color=COLOR_CYAN,
                node_scales={0: 1.0 + 0.08 * ((math.sin(elapsed * 3.0) + 1.0) / 2.0)},
            ),
        )

    def animate_heapify_up(self, post, swaps, initial_nodes=None, on_settled: Callable[[], None] | None = None):
        nodes_seq = [list(initial_nodes) if initial_nodes is not None else list(self.feed_engine.tree_nodes)]
        for ci, pi in swaps:
            nxt = list(nodes_seq[-1])
            if 0 <= ci < len(nxt) and 0 <= pi < len(nxt):
                nxt[ci], nxt[pi] = nxt[pi], nxt[ci]
            nodes_seq.append(nxt)

        leaf = len(nodes_seq[0]) - 1
        final_idx = swaps[-1][1] if swaps else leaf
        stages = []

        def make_spawn():
            def fn(t: float):
                sc = max(0.05, ease_out_back(t))
                self.draw_heap_tree(
                    highlight_idx=leaf,
                    highlight_color=COLOR_PURPLE,
                    node_scales={leaf: sc},
                    shockwaves=[(leaf, t, COLOR_PURPLE)],
                    override_nodes=nodes_seq[0],
                    banner_text=f"NEW POST: '{post.author.split()[0]}' (Score {post.score}) enters leaf [{leaf}]",
                )
            return (0.40, fn)

        stages.append(make_spawn())

        for si, (c_idx, p_idx) in enumerate(swaps):
            snap = nodes_seq[si]
            c_post, p_post = snap[c_idx], snap[p_idx]

            def make_cmp(sn=snap, ci=c_idx, pi=p_idx, cp=c_post, pp=p_post):
                def fn(t: float):
                    pulse = 1.0 + 0.08 * math.sin(t * math.pi * 2.0)
                    banner = f"COMPARE [{ci}] vs [{pi}]: {cp.score} > {pp.score} -> SWAP"
                    self.on_status(f"▸  Invariant Check: Child ({cp.score}) > Parent ({pp.score}) → Heapify-Up Swap!")
                    self.draw_heap_tree(
                        comparison_pair=(ci, pi),
                        compare_prog=ease_out_quart(t),
                        highlight_idx=ci,
                        highlight_color=COLOR_YELLOW,
                        node_scales={ci: pulse, pi: pulse},
                        override_nodes=sn,
                        banner_text=banner,
                    )
                return (0.34, fn)

            def make_swap(sn=snap, ci=c_idx, pi=p_idx):
                def fn(t: float):
                    self.draw_heap_tree(
                        swap_pair=(ci, pi),
                        t_anim=t,
                        arc_dir=1,
                        override_nodes=sn,
                        banner_text=f"SWAPPING: Sifting node up [{ci}] -> [{pi}]",
                    )
                return (0.42, fn)

            stages.append(make_cmp())
            stages.append(make_swap())

        def make_settle():
            settled_snap = nodes_seq[-1]

            def fn(t: float):
                sc = 1.0 + 0.24 * (1.0 - ease_out_bounce(t))
                self.on_status(f"▸  Heapify-Up settled at index [{final_idx}]. Max-heap invariant restored.")
                self.draw_heap_tree(
                    highlight_idx=final_idx,
                    highlight_color=COLOR_GREEN,
                    node_scales={final_idx: sc},
                    shockwaves=[(final_idx, t, COLOR_GREEN)],
                    override_nodes=settled_snap,
                    banner_text=f"✓ MAX-HEAP INVARIANT RESTORED at index [{final_idx}]",
                )
            return (0.38, fn)

        stages.append(make_settle())

        def _done():
            if on_settled:
                on_settled()
            self._start_feed_pulse()

        self.run_stages(
            "feed",
            stages,
            on_complete=_done,
            finalize_fn=on_settled,
        )

    def animate_heapify_down(self, popped, swaps, pre_nodes=None, on_settled: Callable[[], None] | None = None):
        if pre_nodes is None:
            pre_nodes = [popped] + list(self.feed_engine.tree_nodes)

        n_pre = len(pre_nodes)
        stages = []

        def make_pop_and_fill():
            last_idx = n_pre - 1
            last_post = pre_nodes[last_idx] if n_pre > 1 else None

            def fn(t: float):
                y_off = ease_out_quart(t) * 34.0
                alpha = max(0.0, 1.0 - t)
                cw = self.width or 600.0
                waves = [((cw / 2.0, max(58.0, 92.0 - y_off * 0.55)), t, COLOR_YELLOW)]
                if last_post is not None and last_idx > 0:
                    fly_t = max(0.0, (t - 0.18) / 0.82)
                    hidden = {0, last_idx} if fly_t > 0 else {0}
                    flying = (last_post, last_idx, 0, fly_t) if fly_t > 0 else None
                    banner = f"★ EXTRACT MAX ({popped.score})  |  Leaf [{last_idx}] -> Root [0]"
                else:
                    hidden = {0}
                    flying = None
                    banner = f"★ POPPED MAX: '{popped.author}' (Score {popped.score})"

                self.draw_heap_tree(
                    popped_post=popped,
                    popped_y_offset=y_off,
                    popped_alpha=alpha,
                    shockwaves=waves,
                    override_nodes=pre_nodes,
                    hidden_indices=hidden,
                    flying_node=flying,
                    banner_text=banner,
                )
            return (0.58, fn)

        stages.append(make_pop_and_fill())

        if n_pre <= 1:
            self.run_stages(
                "feed",
                stages,
                on_complete=lambda: (on_settled() if on_settled else None, self.draw_heap_tree()),
                finalize_fn=on_settled,
            )
            return

        post_fill = [pre_nodes[-1]] + list(pre_nodes[1:-1])
        nodes_seq = [post_fill]
        for pi, ci in swaps:
            nxt = list(nodes_seq[-1])
            if 0 <= pi < len(nxt) and 0 <= ci < len(nxt):
                nxt[pi], nxt[ci] = nxt[ci], nxt[pi]
            nodes_seq.append(nxt)

        for si, (p_idx, c_idx) in enumerate(swaps):
            snap = nodes_seq[si]
            p_post, c_post = snap[p_idx], snap[c_idx]
            l_child, r_child = 2 * p_idx + 1, 2 * p_idx + 2
            sib = r_child if (c_idx == l_child and r_child < len(snap)) else (
                l_child if (c_idx == r_child and l_child < len(snap)) else None
            )

            def make_cmp(sn=snap, pi=p_idx, ci=c_idx, sb=sib, pp=p_post, cp=c_post):
                def fn(t: float):
                    pulse = 1.0 + 0.08 * math.sin(t * math.pi * 2.0)
                    banner = f"SIFT-DOWN [{pi}] ({pp.score}) < Larger Child [{ci}] ({cp.score}) -> SWAP"
                    self.on_status(f"▸  Invariant Check: Parent ({pp.score}) < Child ({cp.score}) → Sifting Down!")
                    self.draw_heap_tree(
                        comparison_pair=(pi, ci),
                        compare_prog=ease_out_quart(t),
                        sibling_idx=sb,
                        highlight_idx=pi,
                        highlight_color=COLOR_YELLOW,
                        node_scales={pi: pulse, ci: pulse},
                        override_nodes=sn,
                        banner_text=banner,
                    )
                return (0.36, fn)

            def make_swap(sn=snap, pi=p_idx, ci=c_idx):
                def fn(t: float):
                    self.draw_heap_tree(
                        swap_pair=(pi, ci),
                        t_anim=t,
                        arc_dir=-1,
                        override_nodes=sn,
                        banner_text=f"SIFTING DOWN: Swapping [{pi}] -> [{ci}]",
                    )
                return (0.42, fn)

            stages.append(make_cmp())
            stages.append(make_swap())

        settled_idx = swaps[-1][1] if swaps else 0

        def make_settle():
            settled_snap = nodes_seq[-1]

            def fn(t: float):
                sc = 1.0 + 0.24 * (1.0 - ease_out_bounce(t))
                self.on_status("▸  Heapify-Down complete. New max root established.")
                self.draw_heap_tree(
                    highlight_idx=0,
                    highlight_color=COLOR_GREEN,
                    node_scales={settled_idx: sc, 0: 1.0 + 0.14 * math.sin(t * math.pi)},
                    shockwaves=[(0, t, COLOR_GREEN), (settled_idx, t, COLOR_GREEN)],
                    override_nodes=settled_snap,
                    banner_text="✓ HEAP PROPERTY RESTORED: New Max Root Established",
                )
            return (0.38, fn)

        stages.append(make_settle())

        def _done():
            if on_settled:
                on_settled()
            self._start_feed_pulse()

        self.run_stages(
            "feed",
            stages,
            on_complete=_done,
            finalize_fn=on_settled,
        )

    # ==========================================================================
    # 3. MESSAGING FIFO QUEUE VISUALIZATION & 240 FPS ANIMATIONS
    # ==========================================================================
    def _messaging_layout(self, w: float, h: float, n_items: int):
        rail_x1 = 40.0
        rail_x2 = max(rail_x1 + 220.0, w - 40.0)
        avail_w = rail_x2 - rail_x1 - 24.0
        sp = max(34.0, min(46.0, w * 0.055))
        # Constant slot reference keeps card width stable across 3 <-> 4 transitions
        target_slots = 4
        bw = max(118.0, min(168.0, (avail_w - (target_slots - 1) * sp) / target_slots))
        bh = min(130.0, max(110.0, h * 0.25))
        max_vis = max(1, int((avail_w + sp) // (bw + sp)))
        if n_items > max_vis:
            max_vis = max(1, int((max(120.0, avail_w - 84.0) + sp) // (bw + sp)))
        start_x = rail_x1 + bw / 2.0 + 12.0
        py = max(140.0, (h - 70.0) / 2.0)
        return rail_x1, rail_x2, py, bw, bh, sp, start_x, max_vis

    def _add_msg_card(self, shapes: list[cv.Shape], x: float, y: float, w: float, h: float, msg, highlighted=False, scale=1.0):
        cw, ch = w * scale, h * scale
        x1, y1 = x - cw / 2.0, y - ch / 2.0
        bc = COLOR_YELLOW if highlighted else msg.color
        hdr_h = 24.0 * scale

        shapes.append(cv.Rect(x1, y1, cw, ch, border_radius=8, paint=ft.Paint(color=ENGINE_CARD, style=ft.PaintingStyle.FILL)))
        shapes.append(cv.Rect(x1, y1, cw, ch, border_radius=8, paint=ft.Paint(color=bc, stroke_width=2.2, style=ft.PaintingStyle.STROKE)))
        shapes.append(cv.Rect(x1 + 3, y1 + 3, max(4, cw - 6), max(4, hdr_h - 3), border_radius=5, paint=ft.Paint(color=msg.color, style=ft.PaintingStyle.FILL)))

        id_fs = max(9.0, 10.5 * scale)
        shapes.append(
            cv.Text(
                x1 + 8.0 * scale, y1 + hdr_h / 2.0 + 1.0,
                value=f"#{msg.msg_id}",
                alignment=ft.Alignment.CENTER_LEFT,
                style=ft.TextStyle(size=id_fs, weight=ft.FontWeight.BOLD, font_family="Consolas", color="#FFFFFF"),
            )
        )
        if scale >= 0.72:
            shapes.append(
                cv.Text(
                    x1 + cw - 8.0 * scale, y1 + hdr_h / 2.0 + 1.0,
                    value=msg.timestamp,
                    alignment=ft.Alignment.CENTER_RIGHT,
                    style=ft.TextStyle(size=9.5, font_family="Consolas", color="#F8FAFC"),
                )
            )

        sender_txt = msg.sender if len(msg.sender) <= 18 else msg.sender[:16] + "…"
        shapes.append(
            cv.Text(
                x1 + 8.0 * scale, y1 + hdr_h + 13.0 * scale,
                value=sender_txt,
                alignment=ft.Alignment.CENTER_LEFT,
                style=ft.TextStyle(size=max(9.0, 11.0 * scale), weight=ft.FontWeight.BOLD, color=COLOR_CYAN),
            )
        )
        if scale >= 0.72:
            max_chars = 48
            short = msg.text if len(msg.text) <= max_chars else msg.text[:max_chars - 3] + "…"
            shapes.append(
                cv.Text(
                    x1 + 8.0 * scale, y1 + hdr_h + 24.0 * scale,
                    value=short,
                    alignment=ft.Alignment.TOP_LEFT,
                    max_width=max(60.0, cw - 16.0 * scale),
                    max_lines=3,
                    ellipsis="…",
                    style=ft.TextStyle(size=10.5, color=TEXT_BRIGHT),
                )
            )

        self._add_hitbox(
            "rect", (x1, y1, x1 + cw, y1 + ch),
            "msg_card", msg,
            f"Packet #{msg.msg_id}  ·  {msg.sender}",
            [f"Time: {msg.timestamp}", f"\"{msg.text[:90]}\""],
        )

    def draw_messaging_pipeline(
        self,
        incoming=None,
        in_off: float = 0.0,
        in_scale: float = 1.0,
        dequeued=None,
        out_off: float = 0.0,
        out_scale: float = 1.0,
        queue_shift: float = 0.0,
        shockwaves=None,
        floating_tag=None,
        head_glow: bool = False,
        new_tail_docked: bool = False,
    ):
        if self.current_tab != "messaging":
            return
        w, h = self.width or 600.0, self.height or 540.0
        items = list(self.messaging_engine.queue)
        n = len(items)
        rail_x1, rail_x2, py, bw, bh, sp, sx, max_vis = self._messaging_layout(w, h, n)
        pipe_h = bh + 76.0
        pipe_top, pipe_bot = py - pipe_h / 2.0, py + pipe_h / 2.0

        vis_items = items if n <= max_vis else items[:max_vis]
        hidden_cnt = max(0, n - max_vis)
        stationary_all = (dequeued is None and queue_shift == 0.0)
        incoming_id = incoming.msg_id if incoming else None

        base_key = (
            "msg", w, h, tuple(m.msg_id for m in vis_items), hidden_cnt,
            stationary_all, incoming_id, head_glow, new_tail_docked,
        )
        legend_items = [
            (COLOR_GREEN, "Head (Oldest — First Out)"),
            (COLOR_BLUE, "Tail (Newest — Enqueued)"),
            (COLOR_YELLOW, "Doubly-Linked Pointers (next / prev)"),
        ]

        def build_base(base_hbs: list) -> list[cv.Shape]:
            b_shapes: list[cv.Shape] = []
            b_shapes.append(cv.Line(rail_x1 - 4, pipe_top - 1, rail_x2 + 4, pipe_top - 1, paint=ft.Paint(color=with_alpha("#0369A1", 0.65), stroke_width=5.5)))
            b_shapes.append(cv.Line(rail_x1 - 4, pipe_bot + 1, rail_x2 + 4, pipe_bot + 1, paint=ft.Paint(color=with_alpha("#0369A1", 0.65), stroke_width=5.5)))
            b_shapes.append(cv.Line(rail_x1, pipe_top, rail_x2, pipe_top, paint=ft.Paint(color=COLOR_BLUE, stroke_width=2.5)))
            b_shapes.append(cv.Line(rail_x1, pipe_bot, rail_x2, pipe_bot, paint=ft.Paint(color=COLOR_BLUE, stroke_width=2.5)))
            b_shapes.append(
                cv.Text(
                    rail_x1 + 4, pipe_top - 16, value="◀ DEQUEUE [HEAD / EXIT]",
                    alignment=ft.Alignment.CENTER_LEFT,
                    style=ft.TextStyle(size=11.0, weight=ft.FontWeight.BOLD, font_family="Consolas", color=COLOR_GREEN),
                )
            )
            b_shapes.append(
                cv.Text(
                    rail_x2 - 4, pipe_top - 16, value="[TAIL / ENQUEUE] ◀",
                    alignment=ft.Alignment.CENTER_RIGHT,
                    style=ft.TextStyle(size=11.0, weight=ft.FontWeight.BOLD, font_family="Consolas", color=COLOR_BLUE),
                )
            )
            for ax in range(int(rail_x1 + 28), int(rail_x2 - 20), 68):
                b_shapes.append(
                    cv.Text(
                        float(ax), pipe_bot + 14.0, value="◀", alignment=ft.Alignment.CENTER,
                        style=ft.TextStyle(size=12.0, weight=ft.FontWeight.BOLD, font_family="Consolas", color="#1E3A8A"),
                    )
                )
            if stationary_all:
                tail_idx = len(vis_items) - 1
                for i, msg in enumerate(vis_items):
                    if msg.msg_id == incoming_id:
                        continue
                    cx = sx + i * (bw + sp)
                    is_head = i == 0
                    is_tail = i == tail_idx and hidden_cnt == 0
                    if is_head and head_glow:
                        self._add_glow(b_shapes, cx, py, bh * 0.45, COLOR_GREEN)
                    if is_tail and new_tail_docked:
                        self._add_glow(b_shapes, cx, py, bh * 0.45, COLOR_BLUE)
                    # Hitboxes recorded on base_hbs
                    prev_hb_len = len(self._hitboxes)
                    self._add_msg_card(b_shapes, cx, py, bw, bh, msg, highlighted=(is_head and head_glow), scale=1.0)
                    if len(self._hitboxes) > prev_hb_len:
                        base_hbs.extend(self._hitboxes[prev_hb_len:])
                        del self._hitboxes[prev_hb_len:]
                    if is_head:
                        self._add_floating_badge(b_shapes, cx, py - bh / 2.0 - 16.0, "HEAD", bg_col="#064E3B", fg_col=COLOR_GREEN, border_col=COLOR_GREEN, font_size=10.5)
                    elif is_tail and incoming_id is None:
                        self._add_floating_badge(b_shapes, cx, py - bh / 2.0 - 16.0, "TAIL", bg_col="#0C4A6E", fg_col=COLOR_BLUE, border_col=COLOR_BLUE, font_size=10.5)
                    if i > 0:
                        prev_x = sx + (i - 1) * (bw + sp)
                        lx1, lx2 = prev_x + (bw * 0.5) + 3.0, cx - (bw * 0.5) - 3.0
                        if lx2 - lx1 >= 12.0:
                            self._add_arrow_line(b_shapes, lx1, py - 5.0, lx2, py - 5.0, COLOR_YELLOW, width=2.0)
                            self._add_arrow_line(b_shapes, lx2, py + 5.0, lx1, py + 5.0, COLOR_CYAN, width=2.0)
                if hidden_cnt > 0:
                    last_cx = sx + max(0, len(vis_items) - 1) * (bw + sp)
                    hx = min(rail_x2 - 44.0, last_cx + bw / 2.0 + 46.0)
                    self._add_floating_badge(b_shapes, hx, py, f"+{hidden_cnt} more", bg_col="#1E293B", fg_col=COLOR_BLUE, border_col=COLOR_BLUE, font_size=10.5)

            self._add_legend(b_shapes, legend_items)
            return b_shapes

        fx_shapes: list[cv.Shape] = []
        self._hitboxes.clear()

        if n == 0 and not dequeued:
            fx_shapes.append(
                cv.Text(
                    w / 2.0, py, value="[ Pipeline Empty — Send a message to enqueue at Tail ]",
                    alignment=ft.Alignment.CENTER, style=ft.TextStyle(size=13.0, color=TEXT_DIM),
                )
            )

        if dequeued:
            dx = sx - out_off
            self._add_msg_card(fx_shapes, dx, py, bw, bh, dequeued, highlighted=True, scale=out_scale)
            self._add_floating_badge(fx_shapes, dx, py - bh / 2.0 - 16.0, "POPPED O(1)", bg_col="#166534", fg_col=COLOR_GREEN, border_col=COLOR_GREEN, font_size=10.5)

        if not stationary_all:
            tail_idx = len(vis_items) - 1
            card_centers = []
            for i, msg in enumerate(vis_items):
                cx = sx + i * (bw + sp) + (queue_shift if dequeued else -queue_shift)
                card_scale = 1.0
                if incoming and msg.msg_id == incoming.msg_id:
                    cx = (w + bw) - in_off
                    card_scale = in_scale
                self._add_msg_card(fx_shapes, cx, py, bw, bh, msg, highlighted=False, scale=card_scale)
                card_centers.append((cx, py, msg))
                if i > 0:
                    prev_x = card_centers[i - 1][0]
                    if not (incoming and msg.msg_id == incoming.msg_id):
                        lx1, lx2 = prev_x + (bw * 0.5) + 3.0, cx - (bw * 0.5) - 3.0
                        if lx2 - lx1 >= 12.0:
                            self._add_arrow_line(fx_shapes, lx1, py - 5.0, lx2, py - 5.0, COLOR_YELLOW, width=2.0)
                            self._add_arrow_line(fx_shapes, lx2, py + 5.0, lx1, py + 5.0, COLOR_CYAN, width=2.0)
            if hidden_cnt > 0 and card_centers:
                hx = min(rail_x2 - 44.0, card_centers[-1][0] + bw / 2.0 + 46.0)
                self._add_floating_badge(fx_shapes, hx, py, f"+{hidden_cnt} more", bg_col="#1E293B", fg_col=COLOR_BLUE, border_col=COLOR_BLUE, font_size=10.5)
        elif incoming:
            cx = (w + bw) - in_off
            self._add_msg_card(fx_shapes, cx, py, bw, bh, incoming, highlighted=False, scale=in_scale)
            self._add_floating_badge(fx_shapes, cx, py - bh / 2.0 - 16.0, "TAIL", bg_col="#0C4A6E", fg_col=COLOR_BLUE, border_col=COLOR_BLUE, font_size=10.5)

        self._add_shockwaves(fx_shapes, {}, shockwaves, echo=False)
        if floating_tag:
            fx, fy, f_text, f_col = floating_tag
            self._add_floating_badge(fx_shapes, fx, fy, f_text, bg_col="#0F172A", fg_col=f_col, border_col=f_col, font_size=10.5)

        fx_hbs = list(self._hitboxes)
        self._hitboxes.clear()
        self._commit_layers(base_key, build_base, fx_shapes, fx_hbs)

    def animate_enqueue(self, msg):
        w, h = self.width or 600.0, self.height or 540.0
        items = list(self.messaging_engine.queue)
        _, _, _, _, _, _, _, max_vis = self._messaging_layout(w, h, len(items))
        tail = min(len(items) - 1, max_vis - 1)
        if len(items) > max_vis:
            self.cancel_active_animation(run_finalize=False)
            self.stop_pulse()
            self.draw_messaging_pipeline(new_tail_docked=True)
            self.on_status(f"▸  Msg #{msg.msg_id} enqueued at tail slot {len(items) - 1} in O(1).")
            return

        def draw_step(t: float):
            cw, ch = self.width or 600.0, self.height or 540.0
            _, _, py, bw, bh, sp, sx, mv = self._messaging_layout(cw, ch, len(items))
            t_idx = min(len(items) - 1, mv - 1)
            target = sx + t_idx * (bw + sp)
            total = (cw + bw) - target
            eased_t = ease_out_back(t)
            eased_scale = 1.0 + 0.14 * math.sin(t * math.pi)
            in_pos = total * (1.0 - eased_t)
            tag = (target, py - bh / 2.0 - 50.0 - t * 8.0, f"→ ENQUEUED #{msg.msg_id} [TAIL O(1)]", COLOR_CYAN)
            waves = [((target, py), (t - 0.72) / 0.28, COLOR_BLUE)] if t > 0.72 else []
            self.draw_messaging_pipeline(
                incoming=msg,
                in_off=total - in_pos,
                in_scale=eased_scale,
                shockwaves=waves,
                floating_tag=tag if t > 0.18 else None,
                new_tail_docked=(t >= 0.99),
            )

        def done():
            self.draw_messaging_pipeline(new_tail_docked=True)
            self.on_status(f"▸  Msg #{msg.msg_id} docked at tail slot {tail}. O(1) append.")

        self.run_stages(
            "messaging",
            [(0.52, draw_step)],
            on_complete=done,
            finalize_fn=lambda: self.draw_messaging_pipeline(new_tail_docked=True),
        )

    def animate_dequeue(self, popped):
        n = len(self.messaging_engine.queue)

        def head_step(t: float):
            cw, ch = self.width or 600.0, self.height or 540.0
            _, _, py, bw, bh, sp, sx, _ = self._messaging_layout(cw, ch, n + 1)
            total_shift = bw + sp
            waves = [((sx, py), ease_out_quart(t), COLOR_GREEN)]
            tag = (sx, py - bh / 2.0 - 50.0, f"← DEQUEUEING #{popped.msg_id} [HEAD O(1)]", COLOR_GREEN)
            self.draw_messaging_pipeline(
                dequeued=popped,
                out_off=0.0,
                queue_shift=total_shift,
                head_glow=True,
                shockwaves=waves,
                floating_tag=tag,
            )

        def slide_step(t: float):
            cw, ch = self.width or 600.0, self.height or 540.0
            _, _, py, bw, bh, sp, sx, _ = self._messaging_layout(cw, ch, n + 1)
            total_shift = bw + sp
            eased_t = ease_in_out_cubic(t)
            eased_out = ease_out_quart(t)
            out_offset = (total_shift + 45.0) * eased_out
            out_scale = max(0.5, 1.0 - t * 0.45)
            shift = total_shift * (1.0 - eased_t)
            tag = (
                max(95.0, sx - out_offset * 0.3),
                py - bh / 2.0 - 50.0 - t * 8.0,
                f"DELIVERED #{popped.msg_id} → CHAT",
                COLOR_GREEN,
            )
            self.draw_messaging_pipeline(
                dequeued=popped,
                out_off=out_offset,
                out_scale=out_scale,
                queue_shift=shift,
                floating_tag=tag,
            )

        def done():
            self.draw_messaging_pipeline()
            self.on_status(f"▸  Msg #{popped.msg_id} delivered to chat. FIFO Head advanced in O(1).")

        self.run_stages(
            "messaging",
            [(0.24, head_step), (0.48, slide_step)],
            on_complete=done,
            finalize_fn=self.draw_messaging_pipeline,
        )

    # ==========================================================================
    # 4. TRIE (PREFIX TREE) VISUALIZATION & 240 FPS ANIMATIONS
    # ==========================================================================
    def _draw_trie_node(
        self,
        shapes: list[cv.Shape],
        hitboxes: list,
        node,
        x: float,
        y: float,
        base_radius: float,
        sc: float,
        root,
        tip_node,
        traversed_set,
        is_valid: bool,
        shimmer_children: bool,
        collapsed_info: dict,
        node_prefixes: dict,
    ):
        radius = base_radius * sc
        is_trav = node in traversed_set
        is_tip = node == tip_node
        is_candidate = shimmer_children and tip_node and node in tip_node.children.values()

        if is_tip:
            if is_valid:
                self._add_glow(shapes, x, y, radius, COLOR_YELLOW)
                fill, outline, ow = GLOW_YELLOW, COLOR_YELLOW, 3.2
            else:
                self._add_glow(shapes, x, y, radius, COLOR_RED)
                fill, outline, ow = "#7F1D1D", COLOR_RED, 3.2
        elif is_trav:
            self._add_glow(shapes, x, y, radius, COLOR_BLUE, alpha=0.8)
            fill, outline, ow = "#0C4A6E", COLOR_BLUE, 2.8
        elif is_candidate:
            fill, outline, ow = "#064E3B", COLOR_GREEN, 2.0
        else:
            fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.5

        if node.is_terminal:
            shapes.append(
                cv.Circle(x, y, radius + 3.8, paint=ft.Paint(color=COLOR_GREEN, stroke_width=1.7, style=ft.PaintingStyle.STROKE))
            )

        shapes.append(cv.Circle(x, y, radius, paint=ft.Paint(color=fill, style=ft.PaintingStyle.FILL)))
        shapes.append(cv.Circle(x, y, radius, paint=ft.Paint(color=outline, stroke_width=ow, style=ft.PaintingStyle.STROKE)))

        if node is root:
            label = "ROOT"
            fs = max(8.0, (9.5 if radius >= 15 else 8.0) * sc)
        elif node.char == " ":
            label = "_"
            fs = max(10.0, 12.0 * sc)
        else:
            label = node.char.upper()
            fs = max(9.5, (12.0 if radius >= 14 else 10.0) * sc)

        txt_col = TEXT_MUTED if (node.char == " " and not is_trav and not is_tip) else "#FFFFFF"
        shapes.append(
            cv.Text(
                x, y, value=label, alignment=ft.Alignment.CENTER,
                style=ft.TextStyle(size=fs, weight=ft.FontWeight.BOLD, font_family="Consolas", color=txt_col),
            )
        )

        if node in collapsed_info:
            more = collapsed_info[node]
            mx, my = x + radius + 11.0, y + 5.0
            shapes.append(cv.Rect(mx - 11, my - 8, 22, 16, border_radius=4, paint=ft.Paint(color=ENGINE_BG, style=ft.PaintingStyle.FILL)))
            shapes.append(cv.Rect(mx - 11, my - 8, 22, 16, border_radius=4, paint=ft.Paint(color=ENGINE_BORDER, stroke_width=1.0, style=ft.PaintingStyle.STROKE)))
            shapes.append(
                cv.Text(
                    mx, my, value=f"+{more}", alignment=ft.Alignment.CENTER,
                    style=ft.TextStyle(size=9.5, weight=ft.FontWeight.BOLD, font_family="Consolas", color=TEXT_DIM),
                )
            )

        pref = node_prefixes.get(node, "")
        sample_w = ", ".join(node.full_words[:3]) + ("…" if len(node.full_words) > 3 else "")
        term_line = "✓ Complete word endpoint" if node.is_terminal else f"Prefix '{pref or 'ROOT'}'"
        hitboxes.append((
            "circle", (x, y, radius), "trie_node", pref,
            f"Trie Node '{label}'  ({len(node.full_words)} matches)",
            [term_line, f"Matches: {sample_w or 'None'}", "Click to filter by this prefix"],
        ))

    def draw_trie_tree(
        self,
        query: str = "",
        traversed_nodes=None,
        is_valid: bool = True,
        shockwaves=None,
        node_scales=None,
        shake_offset: float = 0.0,
        shimmer_children: bool = False,
        active_tip=None,
        banner_tag=None,
    ):
        if self.current_tab != "search":
            return
        w, h = self.width or 600.0, self.height or 540.0
        node_scales = node_scales or {}

        if traversed_nodes is None:
            traversed_nodes, _, is_valid = self.trie_engine.search_prefix(query)

        traversed_set = set(traversed_nodes)
        tip_node = active_tip or (traversed_nodes[-1] if traversed_nodes else None)
        root = self.trie_engine.root

        legend_items = [
            (COLOR_YELLOW, "Active Traversal Tip"),
            (COLOR_BLUE, "O(L) Traversed Path"),
            (COLOR_GREEN, "Terminal Word / Candidate"),
            (COLOR_RED, "Prefix Miss / Dead Branch"),
        ]
        _, legend_h, _ = self._legend_dimensions(legend_items)

        bottom_pad = legend_h + 38.0
        avail_h_prelim = max(180.0, h - 66.0 - bottom_pad)
        max_rows = max(4, min(7, int(avail_h_prelim // 52) + 1))

        active_depth = max(0, len(traversed_nodes) - 1)
        start_depth = 0
        if query and active_depth + 2 > max_rows:
            start_depth = min(active_depth, (active_depth + 2) - max_rows)

        top_y = 90.0 if start_depth > 0 else 68.0
        avail_h = max(160.0, h - top_y - bottom_pad)

        vis_root = traversed_nodes[start_depth] if start_depth < len(traversed_nodes) else root
        end_depth = start_depth + max_rows - 1

        node_prefixes = {root: ""}
        vis_kids = {}
        collapsed_info = {}

        def build_vis(node, depth: int, prefix_str: str):
            node_prefixes[node] = prefix_str
            kids_keys = sorted(node.children.keys())
            if not kids_keys or depth >= end_depth:
                vis_kids[node] = []
                if kids_keys:
                    collapsed_info[node] = len(kids_keys)
                return

            if not query:
                chosen = kids_keys if depth == 0 else (kids_keys[:3] if depth == 1 else [])
            else:
                if node in traversed_set:
                    if len(kids_keys) <= 5:
                        chosen = kids_keys
                    else:
                        next_ch = query[depth].lower() if depth < len(query) else None
                        chosen = kids_keys[:4]
                        if next_ch and next_ch in kids_keys and next_ch not in chosen:
                            chosen.append(next_ch)
                            chosen.sort()
                else:
                    chosen = []

            if len(kids_keys) > len(chosen):
                collapsed_info[node] = len(kids_keys) - len(chosen)

            children_nodes = []
            for ch in chosen:
                child = node.children[ch]
                children_nodes.append(child)
                build_vis(child, depth + 1, prefix_str + ch)
            vis_kids[node] = children_nodes

        root_prefix = query[:start_depth].lower() if start_depth > 0 else ""
        build_vis(vis_root, start_depth, root_prefix)

        leaf_units = {}

        def compute_units(node) -> float:
            kids = vis_kids.get(node, [])
            if not kids:
                leaf_units[node] = 1.0
                return 1.0
            total = sum(compute_units(c) for c in kids)
            leaf_units[node] = max(1.0, total)
            return leaf_units[node]

        total_units = compute_units(vis_root)

        coords = {}
        edges = []
        v_gap = min(74.0, avail_h / max(1, max_rows - 1))

        def assign_coords(node, x1: float, x2: float, rel_depth: int):
            cx = (x1 + x2) / 2.0
            cy = top_y + rel_depth * v_gap
            coords[node] = (cx, cy)
            kids = vis_kids.get(node, [])
            if not kids:
                return
            span = x2 - x1
            cur_x = x1
            u_sum = sum(leaf_units[c] for c in kids) or 1.0
            for c in kids:
                c_span = span * (leaf_units[c] / u_sum)
                edges.append((node, c))
                assign_coords(c, cur_x, cur_x + c_span, rel_depth + 1)
                cur_x += c_span

        margin_x = 24.0
        assign_coords(vis_root, margin_x, max(margin_x + 120.0, w - margin_x), 0)

        slot_px = max(120.0, w - 2.0 * margin_x) / max(1.0, total_units)
        base_radius = max(11.0, min(19.0, slot_px * 0.38))

        fx_nodes = set(node_scales.keys())
        if tip_node is not None:
            fx_nodes.add(tip_node)

        base_key = (
            "trie", w, h, query, len(traversed_nodes), is_valid, shimmer_children,
            id(tip_node), tuple(sorted(id(nd) for nd in fx_nodes)),
            self.trie_engine.total_nodes(),
        )

        def build_base(base_hbs: list) -> list[cv.Shape]:
            b_shapes: list[cv.Shape] = []
            if start_depth > 0 and vis_root in coords:
                rx, _ = coords[vis_root]
                self._add_floating_badge(
                    b_shapes, rx, 52.0, f"↑ depth {start_depth}",
                    bg_col="#0F172A", fg_col=COLOR_BLUE, border_col=ENGINE_BORDER, font_size=10.5,
                )

            for p_node, c_node in edges:
                if p_node in coords and c_node in coords:
                    px, py = coords[p_node]
                    cx, cy = coords[c_node]
                    is_path = p_node in traversed_set and c_node in traversed_set
                    is_candidate = shimmer_children and p_node == tip_node and c_node not in traversed_set
                    if is_path:
                        b_shapes.append(cv.Line(px, py, cx, cy, paint=ft.Paint(color=with_alpha(COLOR_YELLOW, 0.32), stroke_width=6.0)))
                        b_shapes.append(cv.Line(px, py, cx, cy, paint=ft.Paint(color=COLOR_YELLOW, stroke_width=3.0)))
                    elif is_candidate:
                        b_shapes.append(cv.Line(px, py, cx, cy, paint=ft.Paint(color=COLOR_GREEN, stroke_width=2.2, stroke_dash_pattern=[5, 3])))
                    else:
                        b_shapes.append(cv.Line(px, py, cx, cy, paint=self._paint_trie_edge))

            for node, (x, y) in coords.items():
                if node not in fx_nodes:
                    self._draw_trie_node(
                        b_shapes, base_hbs, node, x, y, base_radius, 1.0,
                        root, tip_node, traversed_set, is_valid, shimmer_children, collapsed_info, node_prefixes,
                    )

            self._add_legend(b_shapes, legend_items)
            return b_shapes

        fx_shapes: list[cv.Shape] = []
        fx_hbs: list = []

        if tip_node in coords and shake_offset != 0:
            tx, ty = coords[tip_node]
            coords[tip_node] = (tx + shake_offset, ty)

        self._add_shockwaves(fx_shapes, coords, shockwaves)

        for node in fx_nodes:
            if node in coords:
                x, y = coords[node]
                self._draw_trie_node(
                    fx_shapes, fx_hbs, node, x, y, base_radius, node_scales.get(node, 1.0),
                    root, tip_node, traversed_set, is_valid, shimmer_children, collapsed_info, node_prefixes,
                )

        if banner_tag:
            b_text, b_col = banner_tag
            self._add_floating_badge(fx_shapes, w / 2.0, 24.0, b_text, bg_col="#0F172A", fg_col=b_col, border_col=b_col, font_size=11.0)
        elif query and not is_valid:
            self._add_floating_badge(fx_shapes, w / 2.0, 24.0, f"✗ Prefix '{query}' not found in Trie", bg_col="#450A0A", fg_col=COLOR_RED, border_col=COLOR_RED, font_size=11.0)

        self._commit_layers(base_key, build_base, fx_shapes, fx_hbs)

    def animate_trie_search(self, query: str, traversed, is_valid: bool, suggestions: list[str]):
        self.last_trie_data = (query, traversed, is_valid, suggestions)
        if not query:
            self.cancel_active_animation(run_finalize=False)
            self.stop_pulse()
            self.draw_trie_tree(query="", traversed_nodes=[self.trie_engine.root], is_valid=True)
            return

        n_steps = len(traversed)
        stages = []

        for step_idx in range(n_steps):
            curr_trav = traversed[:step_idx + 1]
            active_tip = curr_trav[-1]
            ch_lbl = "ROOT" if active_tip is self.trie_engine.root else ("_" if active_tip.char == " " else active_tip.char.upper())

            def make_step(ct=curr_trav, tip=active_tip, s_idx=step_idx, ch=ch_lbl):
                def fn(t: float):
                    banner = f"TRAVERSING TRIE: '{ch}' (Depth {s_idx}/{len(query)})"
                    self.draw_trie_tree(
                        query=query,
                        traversed_nodes=ct,
                        is_valid=True,
                        shockwaves=[(tip, t, COLOR_CYAN)],
                        active_tip=tip,
                        banner_tag=(banner, COLOR_CYAN),
                    )
                return (0.06, fn)

            stages.append(make_step())

        tip_node = traversed[-1]

        def tip_burst(t: float):
            if is_valid:
                scale = 1.0 + 0.30 * math.sin(t * math.pi)
                self.draw_trie_tree(
                    query=query,
                    traversed_nodes=traversed,
                    is_valid=True,
                    shockwaves=[(tip_node, t, COLOR_YELLOW)],
                    node_scales={tip_node: scale},
                    shimmer_children=True,
                    active_tip=tip_node,
                    banner_tag=(f"✓ PREFIX MATCH: '{query}' → {len(suggestions)} match(es) in O(L)", COLOR_YELLOW),
                )
            else:
                shake_x = math.sin(t * math.pi * 6.0) * 6.0 * (1.0 - t)
                self.draw_trie_tree(
                    query=query,
                    traversed_nodes=traversed,
                    is_valid=False,
                    shockwaves=[(tip_node, t, COLOR_RED)],
                    shake_offset=shake_x,
                    active_tip=tip_node,
                    banner_tag=(f"✗ DEAD BRANCH: '{query}' not found in Trie", COLOR_RED),
                )

        stages.append((0.46, tip_burst))

        def start_trie_pulse():
            self.start_pulse(
                "search",
                lambda: self.last_trie_data is not None and bool(traversed),
                lambda elapsed: self.draw_trie_tree(
                    query=query,
                    traversed_nodes=traversed,
                    is_valid=is_valid,
                    node_scales={tip_node: 1.0 + 0.12 * ((math.sin(elapsed * 3.5) + 1.0) / 2.0)},
                    shimmer_children=is_valid,
                    active_tip=tip_node,
                ),
            )

        self.run_stages(
            "search",
            stages,
            on_complete=start_trie_pulse,
            finalize_fn=lambda: self.draw_trie_tree(
                query=query,
                traversed_nodes=traversed,
                is_valid=is_valid,
                shimmer_children=is_valid,
                active_tip=tip_node,
            ),
        )
