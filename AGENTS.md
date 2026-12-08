# LinkStructure DSA Visualizer

`linkedin_simulator.py` is a standalone Python desktop application (`tkinter` / `ttk`) that demonstrates how core data structures power social-platform features (LinkedIn-inspired UI on the left, dark `#0B1120` visualizer canvas and telemetry HUD on the right).

## What matters most

1. **DSA fidelity over visual tricks.** Every animation and HUD counter must honestly reflect the underlying data structure and its Big-O complexity (`GraphNetwork` hash-set intersection $O(\min(\deg(u), \deg(v)))$, `MaxHeapFeed` complete binary tree + `heapq` invariants, `MessagingQueue` `collections.deque` $O(1)$ FIFO, `SearchTrie` $O(L)$ prefix lookup). Never fake an algorithmic step or let the canvas diverge from engine state.
2. **Zero-dependency stdlib portability.** Keep the app on Python 3.10+ standard library modules (`tkinter`, `ttk`, `heapq`, `collections`, `math`, `time`, `random`, optional Windows DPI `ctypes`) so `py linkedin_simulator.py` runs anywhere without `pip install` and CI can bundle a single Windows `.exe` with PyInstaller. Do not add third-party runtime dependencies unless explicitly asked.
3. **Responsive 60 FPS split-screen UX.** Interactions run on a wall-clock (`time.perf_counter()`) animation runner inside a resizable split pane (`1260x750` default, `1060x640` minimum) with scrollable left tabs, canvas hitboxes, and hover tooltips. Layout and state must survive rapid clicks, tab switches, and window resizes cleanly.

## Design philosophy

Keep the system small, direct, and easy to read. This is a cohesive single-file educational desktop app, not a multi-package platform:

- Understand the real DSA invariant or Tkinter layout constraint before writing code, then use the smallest change that makes behavior unsurprising.
- Keep pure data-structure engines (`GraphNetwork`, `MaxHeapFeed`, `MessagingQueue`, `SearchTrie`) decoupled from Tkinter widgets and canvas coordinates so algorithms remain easy to reason about and verify headlessly.
- Do not introduce frameworks, extra abstraction layers, or speculative multi-file splits unless the task specifically calls for them.

## The ways to hurt yourself

1. **Desyncing logical state from multi-stage animations.** Engine mutations commit atomically *before* animation starts, and animations render immutable snapshots (`override_nodes`, `pre_nodes`, `override_coords`) via `_run_anim_stages(..., finalize_fn=...)`. Never defer heap swaps or queue/graph updates until animation end—rapid clicks or tab switches will corrupt state. Every `_run_anim_stages` call must supply a `finalize_fn` that leaves the UI settled if `cancel_active_animation()` fires early, and mutation/tab handlers must call `cancel_active_animation()` and `_stop_pulse()` before redrawing.
2. **Wiping the cached grid or introducing layout jumps.** Always wrap canvas renders in `_begin_scene()` / `_end_scene()`, which clears `"scene"` and `"tooltip"` while keeping `"grid"` lowered and re-rendering active hover tooltips. Calling `self.canvas.delete("all")` wipes the dot-grid cache and breaks tooltips. Keep layout functions (`_graph_layout_coords`, `_heap_positions`, `_messaging_layout`) anchored to stable margins and slot sizing so transient banners or item-count changes (such as `4 -> 3` dequeue) do not jump the scene. In top HUD bars (`hud_bar`, `hud_stats_bar`), pack right-side badges (`hud_complexity_pill`, `hud_struct_lbl`) before expanding left labels so narrow windows never clip them.
3. **Dirtying tracked `.pyc` bytecode or assuming a test suite exists.** `main` currently tracks `__pycache__/linkedin_simulator.cpython-314.pyc` and has no `.gitignore` or test suite (`test_linkedin_simulator.py` was removed, though stale references remain in `README.md` and `.github/workflows/release.yaml` guards it with `Test-Path`). Run Python verification commands with `-B` (`py -B` / `python -B`) so imports do not overwrite the tracked `.pyc` file, and never commit regenerated `.pyc` files, `dist/` / `build/` outputs, or temporary verification scripts.

## Hit every surface

Before calling a change done, walk this checklist and verify every item your change touches:

- **Both split-screen panels:** Left control panel (badges, dropdowns/listboxes, educational cards, `_wrap_labels` via `_update_left_panel_wraplength`) and right visualizer panel (HUD via `_update_hud_metadata`, footer `status_lbl`, canvas drawing, bottom-right legend).
- **Canvas interactivity:** `_add_hitbox` / `_find_hitbox`, hover tooltips (`_render_tooltip_at`), and click handlers (`_on_canvas_click`).
- **All four tabs:** `network`, `feed`, `messaging`, and `search` whenever touching shared layout, splitter drag, resize preservation (`_redraw_current_preserve_state`), color tokens, or animation helpers.
- **Interruption & empty states:** Empty graph / empty heap / empty queue / empty or miss Trie query, same-user mutual checks, rapid re-triggers mid-animation, tab switches mid-animation, and window/splitter resizing.
- **Docs & packaging:** Update `README.md` or `.github/workflows/release.yaml` if entry points, dependencies, or PyInstaller build flags change.

## Where code lives

- [linkedin_simulator.py](linkedin_simulator.py) — entire application:
  - Color palette & design tokens (`LI_*`, `ENGINE_*`, `COLOR_*`, `GLOW_*`)
  - Easing & color utilities (`ease_in_out_cubic`, `ease_out_quart`, `ease_out_back`, `ease_out_bounce`, `lerp`, `lerp_color`)
  - Pure DSA engines: `GraphNetwork`, `FeedPost` + `MaxHeapFeed`, `MessagePacket` + `MessagingQueue`, `TrieNode` + `SearchTrie`
  - UI & visualizer controller: `LinkedInDSASimulator(tk.Tk)` (split layout & splitter, `_run_anim_stages`, canvas primitives/hitboxes/tooltips, and the `network`, `feed`, `messaging`, and `search` tabs)
- [README.md](README.md) — project overview, quick-start commands, PyInstaller command, and DSA complexity notes (note: its "Unit Testing Architecture" section references the removed `test_linkedin_simulator.py`).
- [.github/workflows/release.yaml](.github/workflows/release.yaml) — GitHub Actions workflow (`windows-latest`, Python 3.12) triggered on `v*` tags or `workflow_dispatch`; runs `test_linkedin_simulator.py` only if present and uploads `dist/LinkedIn_DSA_Simulator.exe` to a GitHub Release.

## Commands & verification

Run all commands from the repository root (`py` or `python` on Windows):

- **Launch the app:**
  ```bash
  py linkedin_simulator.py
  # or
  python linkedin_simulator.py
  ```
- **Syntax check (without writing `.pyc`):**
  ```bash
  python -B -c "import ast, pathlib; ast.parse(pathlib.Path('linkedin_simulator.py').read_text(encoding='utf-8'))"
  ```
- **Engine & Tkinter smoke verification (without writing `.pyc`):**
  There is no permanent test suite in `main`. Verify engine invariants directly with `python -B -c "..."` against `GraphNetwork`, `MaxHeapFeed`, `MessagingQueue`, and `SearchTrie`, and verify UI/animation changes in a real `LinkedInDSASimulator` instance (or `withdraw()` + `update()` + tab switches/callbacks + `destroy()` for automated smoke checks). Remove any temporary verification scripts before committing.
- **Build standalone Windows `.exe` (requires `pyinstaller`):**
  ```bash
  pip install pyinstaller
  pyinstaller --onefile --noconsole --name "LinkedIn_DSA_Simulator" linkedin_simulator.py
  ```

## Conventions & taste

- **Platform safety:** Wrap Windows-only calls like `ctypes.windll.shcore.SetProcessDpiAwareness(1)` in `try/except` and clamp `self.dpi_scale` so the layout degrades cleanly across displays and OSes.
- **Tkinter polish:** Use clean typographic labels and vector canvas shapes rather than SMP emojis in `ttk.Notebook` tabs or headers, and measure dynamic tooltip/legend text with `tkfont.Font` (`_measure_text`) instead of hardcoded pixel guesses.
- **Git & PR hygiene:** Use short, plain-language commit/PR titles stating what changed and why. Verify `git status --short` before committing so generated `.pyc` or PyInstaller artifacts are never staged accidentally.
