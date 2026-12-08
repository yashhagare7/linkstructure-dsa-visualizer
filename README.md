<p align="center">
  <img src="assets/logo.png" alt="LinkStructure DSA Visualizer Logo" width="120" />
</p>

# LinkedIn Architecture & Data Structures (DSA) Simulator v3.0

An interactive, GPU-accelerated Python desktop visualizer built with **Flet** (Flutter / Skia / Impeller rendering engine) and a **240 FPS** drift-compensated animation pipeline (`4.17ms` frame budget) to demonstrate core data structures in real-time social media architectures.

---

## Quick Start & Compilation

### 1. Install Dependencies & Run
```bash
pip install -r requirements.txt
py linkedin_simulator.py
# or
python linkedin_simulator.py
```

### 2. Run the Automated Unit Test Suite
```bash
py -m unittest test_linkedin_simulator.py -v
```

### 3. Compile to a Single Standalone Windows `.exe`
Package the Flet application and Flutter desktop runtime into an independent executable:
```bash
pip install -r requirements.txt "flet[cli]" pyinstaller
python -m flet.cli pack linkedin_simulator.py --name "LinkedIn_DSA_Simulator" --icon assets/logo.ico --add-data "assets;assets" -y
```
The resulting executable will be located in:
```text
dist/LinkedIn_DSA_Simulator.exe
```

---

## System Architecture: Split-Screen + 240 FPS Layered Canvas

The application features a resizable split-screen layout (`1280x780` with automatic native high-DPI scaling):

- **Left Panel (LinkedIn Product UI)**: Material-styled interactive controls, dropdowns, quick-pair chips, priority queue table, chat transcript, live search suggestions, and DSA reference cards.
- **Right Panel (Dark Cyber Visualizer Engine `#0B1120`)**:
  - **Layered `flet.canvas` Stack**:
    - Layer 0: Cached dot-grid background (`cv.Points` single GPU draw call, updated only on resize).
    - Layer 1: Cached static structure layer (`base_canvas` for static edges, nodes, guide rails, heap array strip, and legend).
    - Layer 2: Thin 240 FPS dynamic FX layer (`scene_canvas` for pulsing halos, shockwaves, comet laser beams, arced swaps, and moving packets at <1 ms/frame).
    - Layer 3: Floating glassmorphic hover tooltip container (zero scene redraw on mouse movement).
  - **240 FPS Telemetry**: Drift-compensated `FramePacer` + Windows 1ms multimedia timer resolution (`timeBeginPeriod(1)`), with a clickable HUD pill to cycle `240 / 144 / 120 / 60 Hz`.

---

## Data Structures & Algorithmic Analysis

### 1. Connections — Undirected Graph (`GraphNetwork`)
* **Underlying Structure**: Adjacency list backed by Python hash sets: `dict[str, set[str]]`.
* **Complexity**:
  * **Add / Delete Vertex**: $O(1)$ amortized average / $O(\text{deg}(v))$ for edge purges.
  * **Add / Delete Edge**: $O(1)$ amortized average.
  * **Mutual Connections**: Hash set intersection `adj[A] & adj[B]` in $O(\min(\text{deg}(A), \text{deg}(B)))$.
  * **Space Complexity**: $O(V + E)$.

### 2. Home Feed — Max-Heap Priority Queue (`MaxHeapFeed`)
* **Underlying Structure**: Priority queue built on `heapq` using inverted scores (`-score`), paired with a synchronized `tree_nodes[]` array.
* **Complexity**:
  * **Insert (Heapify-Up)**: $O(\log N)$ arced swaps.
  * **Extract-Max (Heapify-Down)**: $O(\log N)$ sift-downs.
  * **Peek Top**: $O(1)$.

### 3. Messaging — FIFO Pipeline Queue (`MessagingQueue`)
* **Underlying Structure**: Double-ended queue (`collections.deque`).
* **Complexity**:
  * **Enqueue (Tail push)** & **Dequeue (Head pop)**: strict $O(1)$ time with FIFO delivery guarantees.

### 4. Search Typeahead — Prefix Tree (`SearchTrie`)
* **Underlying Structure**: Multi-way Prefix Tree (`TrieNode`) with hash-mapped child pointers.
* **Complexity**:
  * **Prefix Traversal**: $O(L)$ where $L = \text{len(query)}$, independent of dictionary size $N$.

---

## Module Structure

- [dsa_engine.py](dsa_engine.py): Core DSA engines (`GraphNetwork`, `MaxHeapFeed`, `MessagingQueue`, `SearchTrie`), easing curves, cached color helpers, and 240 FPS `FramePacer`.
- [visualizer_canvas.py](visualizer_canvas.py): Layered Flet GPU canvas renderer and async 240 FPS stage/pulse animation runner.
- [linkedin_simulator.py](linkedin_simulator.py): Split-screen Flet application shell and interactive tab controllers.
- [test_linkedin_simulator.py](test_linkedin_simulator.py): Unit tests for DSA invariants, utilities, and scene rendering.
