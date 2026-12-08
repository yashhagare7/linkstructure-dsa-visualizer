# ==============================================================================
# LINKEDIN DATA STRUCTURES & ALGORITHMS (DSA) SIMULATOR  v2.0
# Standalone Python Desktop Application — University Coursework Demonstration
#
# FEATURES:
#   1. Network Tab   — Undirected Graph (Adjacency List + Hash Sets)
#   2. Feed Tab      — Max-Heap Priority Queue (Complete Binary Tree)
#   3. Messaging Tab — FIFO Queue (Doubly-Linked List / collections.deque)
#   4. Search Tab    — Trie / Prefix Tree (Typeahead Auto-Complete)
#
# v2.0 HIGHLIGHTS:
#   • Smooth cubic-eased animations on every visualization (with live speed control)
#   • Add / Remove users & connections at runtime (Network tab)
#   • Recursive Trie layout supporting arbitrary traversal depth
#   • Dot-grid engine background, glow effects, pulsing highlights
#   • Live HUD telemetry with node / edge / depth counters
#   • Unit tests in test_linkedin_simulator.py
#
# PYINSTALLER:
#   pip install pyinstaller
#   pyinstaller --onefile --noconsole --name "LinkedIn_DSA_Simulator" linkedin_simulator.py
# ==============================================================================

import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont
import collections
import heapq
import math
import time
import random

# Windows High-DPI Scaling Awareness
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


# ==============================================================================
# COLOR PALETTE & DESIGN TOKENS
# ==============================================================================
# Left Panel — Professional LinkedIn Theme
LI_BLUE         = "#0A66C2"
LI_DARK_BLUE    = "#004182"
LI_LIGHT_BLUE   = "#E8F3FF"
LI_BG           = "#F3F2EF"
LI_CARD_BG      = "#FFFFFF"
LI_BORDER       = "#E0DFDC"
LI_BORDER_SUBTLE = "#E2E8F0"
LI_INPUT_BORDER = "#CBD5E1"
LI_TEXT_MAIN    = "#191919"
LI_TEXT_MUTED   = "#666666"
LI_GREEN        = "#057642"
LI_SECTION_BG   = "#F8FAFC"

# Right Panel — Dark Cyber Visualizer Engine
ENGINE_BG       = "#0B1120"
ENGINE_CARD     = "#1E293B"
ENGINE_CARD_ALT = "#162032"
ENGINE_BORDER   = "#334155"
ENGINE_LINE     = "#475569"
TEXT_BRIGHT     = "#F8FAFC"
TEXT_DIM        = "#CBD5E1"
TEXT_MUTED      = "#94A3B8"
GRID_DOT        = "#17223B"

# Semantic Accent Colors
COLOR_BLUE      = "#38BDF8"
COLOR_GREEN     = "#22C55E"
COLOR_YELLOW    = "#FACC15"
COLOR_PURPLE    = "#A855F7"
COLOR_RED       = "#EF4444"
COLOR_ORANGE    = "#F97316"
COLOR_CYAN      = "#06B6D4"
COLOR_PINK      = "#EC4899"

# Glow / Pulse palette (rings around highlighted nodes)
GLOW_BLUE       = "#1E40AF"
GLOW_GREEN      = "#166534"
GLOW_YELLOW     = "#854D0E"
GLOW_PURPLE     = "#6B21A8"


# ==============================================================================
# ANIMATION & MATH UTILITIES
# ==============================================================================
DEFAULT_ANIMATION_SPEED = 1.0
ANIMATION_SPEED_MIN = 0.25
ANIMATION_SPEED_MAX = 2.0
ANIMATION_SPEED_PRESETS = (0.25, 0.5, 1.0, 1.5, 2.0)


def ease_in_out_cubic(t: float) -> float:
    """Cubic ease-in-out for smooth acceleration / deceleration."""
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - pow(-2.0 * t + 2.0, 3) / 2.0


def ease_out_quart(t: float) -> float:
    """Quartic ease-out — fast start, gentle landing."""
    return 1.0 - pow(1.0 - t, 4)


def ease_out_back(t: float, s: float = 1.70158) -> float:
    """Overshoot ease-out — elastic pop / docking feel."""
    t = t - 1.0
    return t * t * ((s + 1.0) * t + s) + 1.0


def ease_out_bounce(t: float) -> float:
    """Bounce ease-out for landing / impacts."""
    if t < (1 / 2.75):
        return 7.5625 * t * t
    elif t < (2 / 2.75):
        t -= (1.5 / 2.75)
        return 7.5625 * t * t + 0.75
    elif t < (2.5 / 2.75):
        t -= (2.25 / 2.75)
        return 7.5625 * t * t + 0.9375
    else:
        t -= (2.625 / 2.75)
        return 7.5625 * t * t + 0.984375


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation between a and b."""
    return a + (b - a) * t


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(r, g, b):
    r = max(0, min(255, int(r)))
    g = max(0, min(255, int(g)))
    b = max(0, min(255, int(b)))
    return f"#{r:02x}{g:02x}{b:02x}"


def lerp_color(c1: str, c2: str, t: float) -> str:
    """Linearly interpolate between two hex colors."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    return rgb_to_hex(lerp(r1, r2, t), lerp(g1, g2, t), lerp(b1, b2, t))


# ==============================================================================
# 1. UNDIRECTED GRAPH — ADJACENCY LIST WITH HASH SETS
# ==============================================================================
class GraphNetwork:
    """
    Undirected Graph using an Adjacency List of Hash Sets.
    Supports dynamic add / remove of users and connections.

    Complexities:
        - add_user / remove_user   : O(1) average / O(deg(v))
        - add_connection / remove  : O(1) average
        - get_mutual_connections   : O(min(deg(u), deg(v)))   via set intersection
        - Space                    : O(V + E)
    """

    def __init__(self):
        self.adj: dict[str, set[str]] = collections.defaultdict(set)
        self.roles: dict[str, str] = {}
        self._initialize_default_network()

    # ---- Setup ---------------------------------------------------------------
    def _initialize_default_network(self):
        profiles = [
            ("Satya Nadella",    "CEO @ Microsoft"),
            ("Sundar Pichai",    "CEO @ Alphabet"),
            ("Sam Altman",       "CEO @ OpenAI"),
            ("Demis Hassabis",   "CEO @ Google DeepMind"),
            ("Mira Murati",      "Tech Executive"),
            ("Geoffrey Hinton",  "Turing Laureate & AI Pioneer"),
            ("Yann LeCun",       "Chief AI Scientist @ Meta"),
            ("Fei-Fei Li",       "Professor @ Stanford AI Lab"),
        ]
        for name, role in profiles:
            self.add_user(name, role)

        connections = [
            ("Satya Nadella", "Sundar Pichai"),
            ("Satya Nadella", "Sam Altman"),
            ("Satya Nadella", "Demis Hassabis"),
            ("Sundar Pichai", "Demis Hassabis"),
            ("Sundar Pichai", "Geoffrey Hinton"),
            ("Sundar Pichai", "Fei-Fei Li"),
            ("Sam Altman",    "Mira Murati"),
            ("Sam Altman",    "Demis Hassabis"),
            ("Demis Hassabis","Yann LeCun"),
            ("Demis Hassabis","Geoffrey Hinton"),
            ("Mira Murati",   "Yann LeCun"),
            ("Geoffrey Hinton","Yann LeCun"),
            ("Geoffrey Hinton","Fei-Fei Li"),
            ("Yann LeCun",    "Fei-Fei Li"),
        ]
        for u, v in connections:
            self.add_connection(u, v)

    # ---- Mutations -----------------------------------------------------------
    def add_user(self, name: str, role: str = "LinkedIn Member") -> bool:
        name = name.strip()
        if not name:
            return False
        if name not in self.adj:
            self.adj[name] = set()
            self.roles[name] = role
            return True
        return False

    def remove_user(self, name: str) -> bool:
        if name not in self.adj:
            return False
        for neighbor in list(self.adj[name]):
            self.adj[neighbor].discard(name)
        del self.adj[name]
        self.roles.pop(name, None)
        return True

    def add_connection(self, u: str, v: str) -> bool:
        if u in self.adj and v in self.adj and u != v:
            if v not in self.adj[u]:
                self.adj[u].add(v)
                self.adj[v].add(u)
                return True
        return False

    def remove_connection(self, u: str, v: str) -> bool:
        if u in self.adj and v in self.adj:
            if v in self.adj[u]:
                self.adj[u].discard(v)
                self.adj[v].discard(u)
                return True
        return False

    # ---- Queries -------------------------------------------------------------
    def get_mutual_connections(self, u: str, v: str) -> set:
        if u not in self.adj or v not in self.adj:
            return set()
        return self.adj[u] & self.adj[v]

    def get_users(self) -> list:
        return sorted(list(self.adj.keys()))

    def edge_count(self) -> int:
        return sum(len(nbrs) for nbrs in self.adj.values()) // 2

    def has_connection(self, u: str, v: str) -> bool:
        return u in self.adj and v in self.adj[u]


# ==============================================================================
# 2. HOME FEED — MAX-HEAP PRIORITY QUEUE
# ==============================================================================
class FeedPost:
    __slots__ = ("post_id", "author", "content", "score")

    def __init__(self, post_id, author, content, score):
        self.post_id = post_id
        self.author  = author
        self.content = content
        self.score   = int(score)

    def __repr__(self):
        return f"Post(id={self.post_id}, author='{self.author}', score={self.score})"


class MaxHeapFeed:
    """
    Priority Queue built on heapq with inverted scores (-score).
    Maintains a parallel complete binary tree array for visualization
    and step-by-step heapify animations.

    Complexities:
        - Insert   (heapify-up)   : O(log N)
        - Extract Max (heapify-down): O(log N)
        - Peek top               : O(1)
    """

    def __init__(self):
        self.pq: list = []
        self.tree_nodes: list[FeedPost] = []
        self.counter = 0
        self._initialize_default_feed()

    def _initialize_default_feed(self):
        sample_posts = [
            ("Demis Hassabis", "Excited to share our breakthrough in protein folding & AI!", 950),
            ("Satya Nadella",  "Empowering every person and organization on the planet to achieve more.", 820),
            ("Fei-Fei Li",    "Human-centered AI must remain our guiding compass.", 760),
            ("Sam Altman",    "Compute will be the fundamental currency of the future economy.", 640),
            ("Yann LeCun",    "Auto-regressive LLMs are not the complete path to genuine AGI.", 580),
            ("Sundar Pichai", "Quantum computing reaches an exciting new milestone today.", 490),
            ("Mira Murati",   "Safety and alignment must be integrated from the foundation up.", 320),
        ]
        for author, content, score in sample_posts:
            self.counter += 1
            post = FeedPost(self.counter, author, content, score)
            heapq.heappush(self.pq, (-post.score, self.counter, post))
            self.tree_nodes.append(post)
            curr = len(self.tree_nodes) - 1
            while curr > 0:
                parent = (curr - 1) // 2
                if self.tree_nodes[curr].score > self.tree_nodes[parent].score:
                    self.tree_nodes[curr], self.tree_nodes[parent] = (
                        self.tree_nodes[parent], self.tree_nodes[curr])
                    curr = parent
                else:
                    break

    def prepare_insert(self, author, content, score):
        self.counter += 1
        post = FeedPost(self.counter, author, content, score)
        heapq.heappush(self.pq, (-post.score, self.counter, post))
        self.tree_nodes.append(post)
        curr = len(self.tree_nodes) - 1
        swap_steps = []
        temp = list(self.tree_nodes)
        while curr > 0:
            parent = (curr - 1) // 2
            if temp[curr].score > temp[parent].score:
                swap_steps.append((curr, parent))
                temp[curr], temp[parent] = temp[parent], temp[curr]
                curr = parent
            else:
                break
        return post, swap_steps

    def execute_single_swap(self, i, j):
        if 0 <= i < len(self.tree_nodes) and 0 <= j < len(self.tree_nodes):
            self.tree_nodes[i], self.tree_nodes[j] = self.tree_nodes[j], self.tree_nodes[i]

    def prepare_extract(self):
        if not self.pq or not self.tree_nodes:
            return None, []
        _, _, popped = heapq.heappop(self.pq)
        if len(self.tree_nodes) == 1:
            self.tree_nodes.pop()
            return popped, []
        last = self.tree_nodes.pop()
        self.tree_nodes[0] = last
        swap_steps = []
        curr, n = 0, len(self.tree_nodes)
        temp = list(self.tree_nodes)
        while True:
            left, right, largest = 2*curr+1, 2*curr+2, curr
            if left < n and temp[left].score > temp[largest].score:
                largest = left
            if right < n and temp[right].score > temp[largest].score:
                largest = right
            if largest != curr:
                swap_steps.append((curr, largest))
                temp[curr], temp[largest] = temp[largest], temp[curr]
                curr = largest
            else:
                break
        return popped, swap_steps

    def depth(self) -> int:
        if not self.tree_nodes:
            return 0
        return math.floor(math.log2(len(self.tree_nodes))) + 1


# ==============================================================================
# 3. MESSAGING FIFO QUEUE — COLLECTIONS.DEQUE
# ==============================================================================
class MessagePacket:
    __slots__ = ("msg_id", "sender", "text", "timestamp", "color")

    COLORS = ["#0284C7", "#059669", "#7C3AED", "#DB2777",
              "#D97706", "#2563EB", "#0D9488", "#7C2D12"]

    def __init__(self, msg_id, sender, text, timestamp=None):
        self.msg_id    = msg_id
        self.sender    = sender
        self.text      = text
        self.timestamp = timestamp or time.strftime("%H:%M:%S")
        self.color     = random.choice(self.COLORS)


class MessagingQueue:
    """
    FIFO Queue using collections.deque (doubly-linked list).
        - Enqueue (tail) : O(1)   deque.append()
        - Dequeue (head) : O(1)   deque.popleft()
    """

    def __init__(self):
        self.queue: collections.deque = collections.deque()
        self.counter = 100
        self.delivered_history: list[MessagePacket] = []
        self._initialize_default_messages()

    def _initialize_default_messages(self):
        presets = [
            ("Satya Nadella", "Excited to partner with your AI team on this initiative!"),
            ("Sundar Pichai", "Let's schedule a brief sync regarding the research demo."),
            ("Sam Altman",    "Can we review the latency benchmarks for the new release?"),
        ]
        for sender, text in presets:
            self.enqueue(sender, text)

    def enqueue(self, sender, text) -> MessagePacket:
        self.counter += 1
        msg = MessagePacket(self.counter, sender, text)
        self.queue.append(msg)
        return msg

    def dequeue(self):
        if not self.queue:
            return None
        msg = self.queue.popleft()
        self.delivered_history.append(msg)
        return msg

    def peek(self):
        return self.queue[0] if self.queue else None


# ==============================================================================
# 4. SEARCH TYPEAHEAD — TRIE (PREFIX TREE)
# ==============================================================================
class TrieNode:
    __slots__ = ("char", "children", "is_terminal", "full_words", "x", "y")

    def __init__(self, char=""):
        self.char        = char
        self.children: dict[str, 'TrieNode'] = {}
        self.is_terminal = False
        self.full_words: list[str] = []
        self.x = 0.0
        self.y = 0.0


class SearchTrie:
    """
    Trie (Prefix Tree) where each node stores a dictionary of child characters.
        - Prefix traversal : O(L)   where L = len(query)
        - Independent of dictionary size N
    """

    def __init__(self):
        self.root = TrieNode("[ROOT]")
        self._initialize_dictionary()

    def _initialize_dictionary(self):
        terms = [
            "software engineer", "software architect", "software intern",
            "solutions architect", "soft skills trainer",
            "data scientist", "data analyst", "data engineer", "database admin",
            "product manager", "product designer", "project manager",
            "devops engineer", "developer advocate", "system admin",
            "python developer", "python backend lead",
            "machine learning engineer", "ml researcher",
            "frontend developer", "fullstack engineer",
            "satya nadella", "sundar pichai", "sam altman",
            "demis hassabis", "geoffrey hinton", "yann lecun", "fei-fei li",
        ]
        for word in terms:
            self.insert(word)

    def insert(self, word: str):
        word_clean = word.strip()
        if not word_clean:
            return
        curr = self.root
        if word_clean not in curr.full_words:
            curr.full_words.append(word_clean)
        for ch in word_clean.lower():
            if ch not in curr.children:
                curr.children[ch] = TrieNode(ch)
            curr = curr.children[ch]
            if word_clean not in curr.full_words:
                curr.full_words.append(word_clean)
        curr.is_terminal = True

    def search_prefix(self, prefix: str):
        prefix_clean = prefix.strip().lower()
        curr = self.root
        traversed = [curr]
        for ch in prefix_clean:
            if ch in curr.children:
                curr = curr.children[ch]
                traversed.append(curr)
            else:
                return traversed, [], False
        return traversed, curr.full_words, True

    def total_nodes(self) -> int:
        count = 0
        stack = [self.root]
        while stack:
            node = stack.pop()
            count += 1
            for child in node.children.values():
                stack.append(child)
        return count

    def max_depth(self) -> int:
        def _depth(node, d):
            if not node.children:
                return d
            return max(_depth(c, d + 1) for c in node.children.values())
        return _depth(self.root, 0)


# ==============================================================================
# MAIN APPLICATION — SPLIT-SCREEN UI WITH VISUALIZER ENGINE
# ==============================================================================
class LinkedInDSASimulator(tk.Tk):

    # ---- Window Setup --------------------------------------------------------
    def __init__(self):
        super().__init__()
        self.title("LinkedIn System Architecture & Data Structures Simulator  v2.0")
        self.geometry("1260x750")
        self.minsize(1060, 640)
        self.configure(bg=LI_BG)

        # DPI awareness factor (clamped for balanced layout)
        try:
            self.dpi_scale = max(1.0, min(1.35, self.winfo_fpixels("1i") / 96.0))
        except Exception:
            self.dpi_scale = 1.0

        # Data-structure engines
        self.graph_engine     = GraphNetwork()
        self.feed_engine      = MaxHeapFeed()
        self.messaging_engine = MessagingQueue()
        self.trie_engine      = SearchTrie()

        # Animation & interaction bookkeeping
        self.active_animation     = None
        self.pulse_job            = None
        self.pulse_tick           = 0
        self.last_mutual_data     = None
        self.last_trie_data       = None
        self.current_tab          = "network"
        self.op_counter           = 0
        self._resize_job          = None
        self._last_canvas_size    = (0, 0)
        self._grid_size           = (0, 0)
        self._font_cache          = {}
        self._hitboxes            = []
        self._hover_xy            = None
        self._placeholder_map     = {}
        self._wrap_labels         = []
        self._anim_token          = 0
        self._anim_finalize       = None
        self._prev_graph_coords   = {}
        self._prev_trie_traversed = []
        self.animation_speed      = DEFAULT_ANIMATION_SPEED
        self._chevron_phase       = 0.0
        self._chevron_last_t      = time.perf_counter()

        self._configure_styles()
        self._build_layout()
        self.after(100, lambda: self._switch_tab_view("network"))

    # ---- Font & UI Helper Utilities ------------------------------------------
    def _get_font(self, family="Segoe UI", size=9, weight="normal"):
        key = (family, size, weight)
        if key not in self._font_cache:
            self._font_cache[key] = tkfont.Font(family=family, size=size, weight=weight)
        return self._font_cache[key]

    def _measure_text(self, text, family="Segoe UI", size=9, weight="normal"):
        return self._get_font(family, size, weight).measure(text)

    def _make_scrollable_tab(self, tab_parent):
        """Wrap tab content in a grid-allocated scrollable canvas so small windows never clip controls."""
        outer = tk.Frame(tab_parent, bg=LI_BG)
        outer.pack(fill=tk.BOTH, expand=True)
        outer.rowconfigure(0, weight=1)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=0)

        sc = tk.Canvas(outer, bg=LI_BG, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(outer, orient=tk.VERTICAL, command=sc.yview)
        sc.configure(yscrollcommand=vsb.set)
        sc.grid(row=0, column=0, sticky="nsew")

        inner = tk.Frame(sc, bg=LI_BG)
        win_id = sc.create_window((0, 0), window=inner, anchor="nw")

        def _sync_scrollregion(event=None):
            sc.configure(scrollregion=sc.bbox("all"))
            req_h = inner.winfo_reqheight()
            vis_h = sc.winfo_height()
            if vis_h > 1 and req_h > vis_h + 2:
                if not vsb.winfo_ismapped():
                    vsb.grid(row=0, column=1, sticky="ns")
            else:
                if vsb.winfo_ismapped():
                    vsb.grid_forget()

        def _sync_width(event=None):
            w = sc.winfo_width()
            if w > 10:
                sc.itemconfigure(win_id, width=w)
            _sync_scrollregion()

        inner.bind("<Configure>", _sync_scrollregion)
        sc.bind("<Configure>", _sync_width)
        sc.bind("<Map>", lambda e: sc.after_idle(_sync_width))

        def _on_mousewheel(event):
            w = event.widget
            while w is not None and w is not sc:
                if w.winfo_class() in ("Text", "Listbox", "Treeview"):
                    try:
                        y0, y1 = w.yview()
                        if (y0, y1) != (0.0, 1.0):
                            return
                    except Exception:
                        pass
                w = w.master
            if inner.winfo_reqheight() > sc.winfo_height() + 2:
                sc.yview_scroll(int(-1 * (event.delta / 120)), "units")

        sc.bind("<Enter>", lambda e: sc.bind_all("<MouseWheel>", _on_mousewheel))
        sc.bind("<Leave>", lambda e: sc.unbind_all("<MouseWheel>"))
        return inner

    def _make_card_section(self, parent, title, accent_color=LI_TEXT_MAIN, right_widget=False):
        """Modern flat hairline white card with header and 1px divider."""
        outer = tk.Frame(parent, bg=LI_CARD_BG, bd=0,
                         highlightthickness=1, highlightbackground=LI_BORDER)
        outer.pack(fill=tk.X, padx=10, pady=(0, 8))

        hdr = tk.Frame(outer, bg=LI_CARD_BG)
        hdr.pack(fill=tk.X, padx=12, pady=(8, 4))

        tk.Label(hdr, text=title, bg=LI_CARD_BG, fg=accent_color,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)

        right_slot = None
        if right_widget:
            right_slot = tk.Frame(hdr, bg=LI_CARD_BG)
            right_slot.pack(side=tk.RIGHT)

        tk.Frame(outer, bg=LI_BORDER_SUBTLE, height=1).pack(fill=tk.X, padx=12, pady=(0, 6))

        body = tk.Frame(outer, bg=LI_CARD_BG)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 10))
        return (outer, body, right_slot) if right_widget else (outer, body)

    def _make_dsa_card(self, parent, title, lines, accent=LI_BLUE):
        """Soft-tinted educational DSA card with a 4px colored left accent bar."""
        border_map = {
            COLOR_PURPLE: "#E9D5FF",
            LI_GREEN: "#BBF7D0",
            LI_BLUE: "#DBEAFE",
        }
        wrap = tk.Frame(parent, bg=LI_SECTION_BG, bd=0,
                        highlightthickness=1, highlightbackground=border_map.get(accent, "#DBEAFE"))
        wrap.pack(fill=tk.X, padx=10, pady=(0, 8))

        bar = tk.Frame(wrap, bg=accent, width=4)
        bar.pack(side=tk.LEFT, fill=tk.Y)

        content = tk.Frame(wrap, bg=LI_SECTION_BG)
        content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=7)

        tk.Label(content, text=f"◆  {title}", bg=LI_SECTION_BG, fg=accent,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")

        body_lbl = tk.Label(content, text="\n".join(lines), bg=LI_SECTION_BG,
                            fg=LI_TEXT_MUTED, font=("Segoe UI", 8), justify=tk.LEFT)
        body_lbl.pack(anchor="w", pady=(2, 0))
        self._wrap_labels.append(body_lbl)
        return wrap

    def _attach_placeholder(self, entry, placeholder):
        """Add subtle placeholder support to a tk.Entry."""
        self._placeholder_map[entry] = (placeholder, False)

        def _set_ph():
            if not entry.get():
                entry.insert(0, placeholder)
                entry.config(fg="#94A3B8")
                self._placeholder_map[entry] = (placeholder, True)

        def _on_in(e):
            ph, active = self._placeholder_map.get(entry, ("", False))
            if active:
                entry.delete(0, tk.END)
                entry.config(fg=LI_TEXT_MAIN)
                self._placeholder_map[entry] = (ph, False)

        def _on_out(e):
            _set_ph()

        entry.bind("<FocusIn>", _on_in, add="+")
        entry.bind("<FocusOut>", _on_out, add="+")
        _set_ph()

    def _get_entry_val(self, entry) -> str:
        _, active = self._placeholder_map.get(entry, ("", False))
        if active:
            return ""
        return entry.get().strip()

    def _clear_placeholder_entry(self, entry):
        ph, _ = self._placeholder_map.get(entry, ("", False))
        entry.delete(0, tk.END)
        if ph and self.focus_get() != entry:
            entry.insert(0, ph)
            entry.config(fg="#94A3B8")
            self._placeholder_map[entry] = (ph, True)
        else:
            entry.config(fg=LI_TEXT_MAIN)
            self._placeholder_map[entry] = (ph, False)

    def _make_entry(self, parent, width=18, font=("Segoe UI", 9)):
        """Flat hairline-bordered tk.Entry with consistent padding and focus highlight."""
        frame = tk.Frame(parent, bg="#FFFFFF", bd=0,
                         highlightthickness=1, highlightbackground=LI_INPUT_BORDER,
                         highlightcolor=LI_BLUE)
        ent = tk.Entry(frame, width=width, font=font, bg="#FFFFFF", fg=LI_TEXT_MAIN,
                       insertbackground=LI_BLUE, relief=tk.FLAT, bd=0)
        ent.pack(fill=tk.BOTH, expand=True, padx=7, pady=5)
        ent.bind("<FocusIn>", lambda e: frame.config(highlightbackground=LI_BLUE, highlightthickness=1), add="+")
        ent.bind("<FocusOut>", lambda e: frame.config(highlightbackground=LI_INPUT_BORDER, highlightthickness=1), add="+")
        return frame, ent

    # ---- ttk Styling ---------------------------------------------------------
    def _configure_styles(self):
        s = ttk.Style()
        s.theme_use("clam")

        s.configure("TNotebook", background=LI_BG, borderwidth=0, tabmargins=[0, 2, 0, 0])
        s.configure("TNotebook.Tab", background="#E2E8F0", foreground=LI_TEXT_MAIN,
                    font=("Segoe UI", 9, "bold"),
                    padding=[14, 8], borderwidth=0, focuscolor="")
        s.map("TNotebook.Tab",
              background=[("selected", LI_BLUE), ("active", "#CBD5E1")],
              foreground=[("selected", "#FFFFFF")])

        btn_base = dict(font=("Segoe UI", 9, "bold"), borderwidth=0, relief="flat",
                        focusthickness=0, focuscolor="", padding=[10, 5], width=0)

        s.configure("Primary.TButton", background=LI_BLUE, foreground="#FFFFFF", **btn_base)
        s.map("Primary.TButton",
              background=[("active", LI_DARK_BLUE), ("pressed", LI_DARK_BLUE)])

        s.configure("Danger.TButton", background="#DC2626", foreground="#FFFFFF", **btn_base)
        s.map("Danger.TButton",
              background=[("active", "#B91C1C"), ("pressed", "#B91C1C")])

        s.configure("Success.TButton", background="#059669", foreground="#FFFFFF", **btn_base)
        s.map("Success.TButton",
              background=[("active", "#047857"), ("pressed", "#047857")])

        s.configure("Accent.TButton", background=COLOR_PURPLE, foreground="#FFFFFF", **btn_base)
        s.map("Accent.TButton",
              background=[("active", "#7C3AED"), ("pressed", "#7C3AED")])

        s.configure("Secondary.TButton", background="#E2E8F0", foreground=LI_TEXT_MAIN,
                    font=("Segoe UI", 9, "bold"),
                    borderwidth=0, relief="flat", focusthickness=0, focuscolor="",
                    padding=[8, 4], width=0)
        s.map("Secondary.TButton", background=[("active", "#CBD5E1")])

        s.configure("Chip.TButton", background="#EFF6FF", foreground=LI_DARK_BLUE,
                    font=("Segoe UI", 8, "bold"), borderwidth=0, relief="flat",
                    focusthickness=0, focuscolor="", padding=[8, 3], width=0)
        s.map("Chip.TButton", background=[("active", "#DBEAFE")])

        s.configure("TCombobox", fieldbackground="#FFFFFF", background="#FFFFFF",
                    bordercolor=LI_INPUT_BORDER, lightcolor=LI_BLUE, darkcolor=LI_INPUT_BORDER,
                    arrowsize=13, padding=[6, 4])
        s.map("TCombobox",
              fieldbackground=[("readonly", "#FFFFFF")],
              bordercolor=[("focus", LI_BLUE)])

        s.configure("TSpinbox", fieldbackground="#FFFFFF", background="#FFFFFF",
                    bordercolor=LI_INPUT_BORDER, lightcolor=LI_BLUE, padding=[6, 4])
        s.map("TSpinbox",
              fieldbackground=[("readonly", "#FFFFFF")],
              bordercolor=[("focus", LI_BLUE)])

        s.configure("Treeview", background="#FFFFFF", fieldbackground="#FFFFFF",
                    foreground=LI_TEXT_MAIN, rowheight=22, font=("Segoe UI", 9),
                    borderwidth=0)
        s.configure("Treeview.Heading", background=LI_SECTION_BG, foreground=LI_TEXT_MAIN,
                    font=("Segoe UI", 8, "bold"), relief="flat", borderwidth=0)
        s.map("Treeview",
              background=[("selected", LI_LIGHT_BLUE)],
              foreground=[("selected", LI_DARK_BLUE)])

    # ---- Main Layout ---------------------------------------------------------
    def _build_layout(self):
        self.split_container = tk.Frame(self, bg=LI_BG)
        self.split_container.pack(fill=tk.BOTH, expand=True)

        init_left_w = min(int(465 * self.dpi_scale), 550)

        # LEFT PANEL — LinkedIn Product UI
        self.left_panel = tk.Frame(self.split_container, bg=LI_BG, width=init_left_w)
        self.left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(10, 0), pady=10)
        self.left_panel.pack_propagate(False)
        self.left_panel.bind("<Configure>", self._on_left_panel_configure)

        # Header (flat hairline card with vector 'in' badge)
        header = tk.Frame(self.left_panel, bg=LI_CARD_BG, bd=0,
                          highlightthickness=1, highlightbackground=LI_BORDER)
        header.pack(fill=tk.X, pady=(0, 8))

        logo_cv = tk.Canvas(header, width=32, height=32, bg=LI_CARD_BG, highlightthickness=0)
        logo_cv.pack(side=tk.LEFT, padx=(10, 8), pady=8)
        self._draw_rounded_on(logo_cv, 1, 1, 31, 31, r=6, fill=LI_BLUE, outline=LI_BLUE)
        logo_cv.create_text(16, 16, text="in", fill="#FFFFFF", font=("Segoe UI", 14, "bold"))

        ver_lbl = tk.Label(header, text="v2.0", bg=LI_LIGHT_BLUE, fg=LI_BLUE,
                           font=("Consolas", 8, "bold"), padx=7, pady=2)
        ver_lbl.pack(side=tk.RIGHT, padx=10)

        title_col = tk.Frame(header, bg=LI_CARD_BG)
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=6)
        tk.Label(title_col, text="LinkedIn System Architecture",
                 bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(title_col, text="Interactive Data Structures & Algorithms Demonstrator",
                 bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8)).pack(anchor="w")

        # Notebook (clean typographic tabs — no broken SMP emojis)
        self.notebook = ttk.Notebook(self.left_panel)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.tab_network   = tk.Frame(self.notebook, bg=LI_BG)
        self.tab_feed      = tk.Frame(self.notebook, bg=LI_BG)
        self.tab_messaging = tk.Frame(self.notebook, bg=LI_BG)
        self.tab_search    = tk.Frame(self.notebook, bg=LI_BG)

        self.notebook.add(self.tab_network,   text="  Network  ")
        self.notebook.add(self.tab_feed,      text="  Feed  ")
        self.notebook.add(self.tab_messaging, text="  Messaging  ")
        self.notebook.add(self.tab_search,    text="  Search  ")

        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self._build_network_tab()
        self._build_feed_tab()
        self._build_messaging_tab()
        self._build_search_tab()

        # INTERACTIVE RESIZABLE SPLITTER (Slim minimalist divider)
        self.splitter = tk.Frame(self.split_container, bg=LI_BG, width=8, cursor="sb_h_double_arrow")
        self.splitter.pack(side=tk.LEFT, fill=tk.Y, padx=1, pady=10)
        self.splitter.pack_propagate(False)

        self.splitter_grip = tk.Frame(self.splitter, bg="#CBD5E1", width=3, height=38, cursor="sb_h_double_arrow")
        self.splitter_grip.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        for widget in (self.splitter, self.splitter_grip):
            widget.bind("<Enter>", self._on_splitter_enter)
            widget.bind("<Leave>", self._on_splitter_leave)
            widget.bind("<Button-1>", self._on_splitter_press)
            widget.bind("<B1-Motion>", self._on_splitter_drag)
            widget.bind("<ButtonRelease-1>", self._on_splitter_release)

        # RIGHT PANEL — Visualizer Engine
        self.right_panel = tk.Frame(self.split_container, bg=ENGINE_BG, bd=0,
                                    highlightthickness=1, highlightbackground=ENGINE_BORDER)
        self.right_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10), pady=10)

        # HUD top bar (pack right-side complexity pill first so it never clips)
        self.hud_bar = tk.Frame(self.right_panel, bg=ENGINE_CARD)
        self.hud_bar.pack(fill=tk.X)

        self.hud_complexity_pill = tk.Frame(self.hud_bar, bg="#0F172A", bd=0,
                                            highlightthickness=1, highlightbackground=ENGINE_BORDER)
        self.hud_complexity_pill.pack(side=tk.RIGHT, padx=12, pady=6)
        self.hud_complexity = tk.Label(self.hud_complexity_pill,
                                       text="O(min(deg(u), deg(v)))",
                                       bg="#0F172A", fg=TEXT_BRIGHT,
                                       font=("Consolas", 9, "bold"), padx=8, pady=2)
        self.hud_complexity.pack()

        self.hud_title = tk.Label(self.hud_bar,
                                  text="GRAPH  ·  ADJACENCY LIST",
                                  bg=ENGINE_CARD, fg=COLOR_BLUE,
                                  font=("Consolas", 10, "bold"), anchor="w")
        self.hud_title.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(14, 6), pady=8)

        tk.Frame(self.right_panel, bg=ENGINE_BORDER, height=1).pack(fill=tk.X)

        # HUD stats sub-bar (pack right-side struct label first so it never clips)
        self.hud_stats_bar = tk.Frame(self.right_panel, bg=ENGINE_CARD_ALT)
        self.hud_stats_bar.pack(fill=tk.X)

        self.hud_struct_lbl = tk.Label(self.hud_stats_bar,
                                       text="dict[str, set[str]]",
                                       bg=ENGINE_CARD_ALT, fg=TEXT_DIM,
                                       font=("Consolas", 9))
        self.hud_struct_lbl.pack(side=tk.RIGHT, padx=14, pady=4)

        self.hud_stats_lbl = tk.Label(self.hud_stats_bar,
                                      text="V=8  ·  E=14  ·  ops=0",
                                      bg=ENGINE_CARD_ALT, fg=COLOR_CYAN,
                                      font=("Consolas", 9, "bold"), anchor="w")
        self.hud_stats_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(14, 6), pady=4)

        tk.Frame(self.right_panel, bg=ENGINE_BORDER, height=1).pack(fill=tk.X)

        # Main canvas
        self.canvas = tk.Canvas(self.right_panel, bg=ENGINE_BG, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Leave>", self._on_canvas_leave)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        tk.Frame(self.right_panel, bg=ENGINE_BORDER, height=1).pack(fill=tk.X)

        # Animation speed control bar (visible across all animated visualizations)
        self.speed_bar = tk.Frame(self.right_panel, bg=ENGINE_CARD_ALT)
        self.speed_bar.pack(fill=tk.X)
        self.speed_bar.bind("<Configure>", self._on_speed_bar_configure)

        self.speed_row = tk.Frame(self.speed_bar, bg=ENGINE_CARD_ALT)
        self.speed_row.pack(fill=tk.X, padx=12, pady=(6, 2))
        self.speed_row.columnconfigure(0, weight=1)
        self.speed_row.columnconfigure(1, weight=0)

        self.speed_left_group = tk.Frame(self.speed_row, bg=ENGINE_CARD_ALT)
        self.speed_left_group.grid(row=0, column=0, sticky="w")

        tk.Label(
            self.speed_left_group, text="SPEED", bg=ENGINE_CARD_ALT, fg=TEXT_DIM,
            font=("Consolas", 8, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.speed_readout_lbl = tk.Label(
            self.speed_left_group, text="1.00×", bg="#0F172A", fg=COLOR_CYAN,
            font=("Consolas", 8, "bold"), padx=7, pady=2,
            highlightthickness=1, highlightbackground=ENGINE_BORDER,
        )
        self.speed_readout_lbl.pack(side=tk.LEFT, padx=(0, 8))

        self.speed_var = tk.DoubleVar(value=DEFAULT_ANIMATION_SPEED)
        self.speed_scale = tk.Scale(
            self.speed_left_group,
            from_=ANIMATION_SPEED_MIN,
            to=ANIMATION_SPEED_MAX,
            resolution=0.25,
            orient=tk.HORIZONTAL,
            variable=self.speed_var,
            command=self._on_speed_scale_changed,
            showvalue=False,
            length=108,
            sliderlength=14,
            width=10,
            bg=COLOR_BLUE,
            fg=TEXT_BRIGHT,
            troughcolor="#0F172A",
            activebackground=COLOR_CYAN,
            highlightthickness=0,
            bd=0,
            sliderrelief=tk.FLAT,
            cursor="hand2",
        )
        self.speed_scale.pack(side=tk.LEFT)

        self.speed_right_group = tk.Frame(self.speed_row, bg=ENGINE_CARD_ALT)
        self.speed_right_group.grid(row=0, column=1, sticky="e", padx=(10, 0))

        self.speed_preset_buttons = {}
        for spd in ANIMATION_SPEED_PRESETS:
            btn = tk.Button(
                self.speed_right_group,
                text=f"{spd:g}×",
                command=lambda s=spd: self.set_animation_speed(s),
                font=("Consolas", 8, "bold"),
                padx=6,
                pady=1,
                relief=tk.FLAT,
                bd=0,
                highlightthickness=1,
                cursor="hand2",
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.speed_preset_buttons[spd] = btn

        self.speed_reset_btn = tk.Button(
            self.speed_right_group,
            text="Reset",
            command=self.reset_animation_speed,
            font=("Segoe UI", 8, "bold"),
            padx=7,
            pady=1,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            cursor="hand2",
        )
        self.speed_reset_btn.pack(side=tk.LEFT, padx=(6, 0))

        self.speed_help_lbl = tk.Label(
            self.speed_bar,
            text="",
            bg=ENGINE_CARD_ALT,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8),
            justify=tk.LEFT,
            anchor="w",
        )
        self.speed_help_lbl.pack(fill=tk.X, padx=12, pady=(0, 5))

        self._speed_compact_layout = False
        self._refresh_speed_controls(update_status=False)

        tk.Frame(self.right_panel, bg=ENGINE_BORDER, height=1).pack(fill=tk.X)

        # Footer status
        self.hud_footer = tk.Frame(self.right_panel, bg=ENGINE_CARD)
        self.hud_footer.pack(fill=tk.X)
        self.hud_footer.bind("<Configure>", self._on_footer_configure)

        self.status_lbl = tk.Label(self.hud_footer,
                                   text="▸  Engine ready. Awaiting user interaction.",
                                   bg=ENGINE_CARD, fg="#E2E8F0",
                                   font=("Segoe UI", 9), justify=tk.LEFT, anchor="w")
        self.status_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=12, pady=7)

    # ---- Splitter Drag & Resize Handlers ------------------------------------
    def _on_left_panel_configure(self, event):
        self._update_left_panel_wraplength(event.width)

    def _on_footer_configure(self, event):
        self.status_lbl.configure(wraplength=max(240, event.width - 28))

    def _on_speed_bar_configure(self, event):
        w = event.width
        self.speed_help_lbl.configure(wraplength=max(240, w - 24))
        compact = w < int(520 * self.dpi_scale)
        if compact != self._speed_compact_layout:
            self._speed_compact_layout = compact
            self.speed_left_group.grid_forget()
            self.speed_right_group.grid_forget()
            if compact:
                self.speed_left_group.grid(row=0, column=0, sticky="w", pady=(0, 3))
                self.speed_right_group.grid(row=1, column=0, sticky="w")
            else:
                self.speed_left_group.grid(row=0, column=0, sticky="w")
                self.speed_right_group.grid(row=0, column=1, sticky="e", padx=(10, 0))

    @staticmethod
    def _format_speed_descriptor(speed: float) -> str:
        if math.isclose(speed, DEFAULT_ANIMATION_SPEED, abs_tol=1e-6):
            return "Default"
        return "Slower" if speed < DEFAULT_ANIMATION_SPEED else "Faster"

    def _on_speed_scale_changed(self, raw_val: str):
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            return
        self.set_animation_speed(val, from_scale=True)

    def reset_animation_speed(self):
        self.set_animation_speed(DEFAULT_ANIMATION_SPEED)

    def set_animation_speed(self, speed: float, from_scale: bool = False):
        clamped = max(ANIMATION_SPEED_MIN, min(ANIMATION_SPEED_MAX, round(float(speed) * 4.0) / 4.0))
        changed = not math.isclose(self.animation_speed, clamped, abs_tol=1e-6)
        self.animation_speed = clamped
        if not from_scale and hasattr(self, "speed_var"):
            if not math.isclose(self.speed_var.get(), clamped, abs_tol=1e-6):
                self.speed_var.set(clamped)
        self._refresh_speed_controls(update_status=changed)

    def _refresh_speed_controls(self, update_status: bool = False):
        spd = self.animation_speed
        desc = self._format_speed_descriptor(spd)
        is_default = math.isclose(spd, DEFAULT_ANIMATION_SPEED, abs_tol=1e-6)
        self.speed_readout_lbl.config(
            text=f"{spd:.2f}×",
            fg=COLOR_CYAN if is_default else COLOR_YELLOW,
        )
        for preset, btn in self.speed_preset_buttons.items():
            active = math.isclose(spd, preset, abs_tol=1e-6)
            btn.config(
                bg=COLOR_BLUE if active else "#0F172A",
                fg="#0B1120" if active else TEXT_DIM,
                activebackground=COLOR_CYAN,
                activeforeground="#0B1120",
                highlightbackground=COLOR_CYAN if active else ENGINE_BORDER,
            )
        self.speed_reset_btn.config(
            state=tk.DISABLED if is_default else tk.NORMAL,
            bg="#0F172A" if is_default else "#1E293B",
            fg=TEXT_MUTED if is_default else TEXT_BRIGHT,
            disabledforeground="#475569",
            activebackground=COLOR_BLUE,
            activeforeground="#0B1120",
            highlightbackground=ENGINE_BORDER if is_default else COLOR_BLUE,
        )
        self.speed_help_lbl.config(
            text=(
                f"Playback: {spd:.2f}× ({desc}) · Default {DEFAULT_ANIMATION_SPEED:.2f}×. "
                "Adjusts active & upcoming animation steps without changing DSA results."
            )
        )
        if update_status and self.active_animation is None and hasattr(self, "status_lbl"):
            self.status_lbl.config(
                text=f"▸  Animation speed set to {spd:.2f}× ({desc}). Applies to current and subsequent visualization steps."
            )

    def _on_splitter_enter(self, event):
        self.splitter_grip.configure(bg=LI_BLUE)
        if not getattr(self, "_is_dragging_splitter", False):
            self._prev_status_text = self.status_lbl.cget("text")
            self.status_lbl.config(text="↔  Drag horizontally to resize Product and Engine panels.")

    def _on_splitter_leave(self, event):
        if not getattr(self, "_is_dragging_splitter", False):
            self.splitter_grip.configure(bg="#CBD5E1")
            if hasattr(self, "_prev_status_text"):
                self.status_lbl.config(text=self._prev_status_text)

    def _on_splitter_press(self, event):
        self._is_dragging_splitter = True
        self._splitter_start_x = event.x_root
        self._splitter_start_w = self.left_panel.winfo_width()
        self.splitter_grip.configure(bg=LI_DARK_BLUE)

    def _on_splitter_drag(self, event):
        if not getattr(self, "_is_dragging_splitter", False):
            return
        delta = event.x_root - self._splitter_start_x
        total_w = self.split_container.winfo_width() or self.winfo_width()
        min_w = 430
        max_w = max(min_w + 40, total_w - 460)
        new_w = max(min_w, min(max_w, self._splitter_start_w + delta))
        self.left_panel.configure(width=new_w)
        self._update_left_panel_wraplength(new_w)

    def _on_splitter_release(self, event):
        self._is_dragging_splitter = False
        self.splitter_grip.configure(bg="#CBD5E1")
        if hasattr(self, "_prev_status_text") and self.active_animation is None:
            self.status_lbl.config(text=self._prev_status_text)

    def _update_left_panel_wraplength(self, left_w):
        wrap = max(260, left_w - 76)
        for lbl_name in ("mutual_result_lbl", "served_lbl", "trie_metrics"):
            lbl = getattr(self, lbl_name, None)
            if lbl is not None:
                lbl.configure(wraplength=wrap)
        for lbl in self._wrap_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    # ---- Tab Switching & Resize Preservation ---------------------------------
    def _on_tab_changed(self, event):
        idx = self.notebook.index(self.notebook.select())
        self._switch_tab_view(["network", "feed", "messaging", "search"][idx])

    def _switch_tab_view(self, tab):
        self.current_tab = tab
        self.cancel_active_animation()
        self._stop_pulse()
        self.pulse_tick = 0
        self.last_mutual_data = None
        self.last_trie_data = None
        self._prev_trie_traversed = []
        self._hover_xy = None
        self._chevron_last_t = time.perf_counter()
        self._update_hud_metadata(tab)

        if tab == "network":
            self.status_lbl.config(text="▸  Graph view active. Click nodes or select two members to inspect mutuals.")
            self.draw_graph()
        elif tab == "feed":
            self._refresh_top_post_card()
            self.status_lbl.config(text="▸  Complete binary tree + array view. Root = max engagement score.")
            self.draw_heap_tree()
        elif tab == "messaging":
            self.status_lbl.config(text="▸  Horizontal FIFO pipeline. First in, first out in strict O(1).")
            self.draw_messaging_pipeline()
        elif tab == "search":
            self.status_lbl.config(text="▸  Tidy Trie view. Type to trace O(L) prefix traversal in real time.")
            q = self._get_entry_val(self.search_entry) if hasattr(self, "search_entry") else ""
            self.draw_trie_tree(q)

    def _update_hud_metadata(self, tab):
        if tab == "network":
            v = len(self.graph_engine.adj)
            e = self.graph_engine.edge_count()
            self.hud_title.config(text="GRAPH  ·  ADJACENCY LIST", fg=COLOR_BLUE)
            self.hud_complexity.config(text="Mutuals: O(min(deg(u), deg(v)))")
            self.hud_stats_lbl.config(text=f"V={v}  ·  E={e}  ·  ops={self.op_counter}")
            self.hud_struct_lbl.config(text="dict[str, set[str]]  |  Space O(V + E)")
        elif tab == "feed":
            n = len(self.feed_engine.tree_nodes)
            d = self.feed_engine.depth()
            self.hud_title.config(text="MAX-HEAP  ·  PRIORITY QUEUE", fg=COLOR_PURPLE)
            self.hud_complexity.config(text="Push/Pop: O(log N)  ·  Peek: O(1)")
            self.hud_stats_lbl.config(text=f"N={n}  ·  depth={d}  ·  ops={self.op_counter}")
            self.hud_struct_lbl.config(text="heapq (inverted) + tree_nodes[]")
        elif tab == "messaging":
            q = len(self.messaging_engine.queue)
            d_cnt = len(self.messaging_engine.delivered_history)
            self.hud_title.config(text="FIFO QUEUE  ·  DOUBLY-LINKED DEQUE", fg=COLOR_GREEN)
            self.hud_complexity.config(text="Enqueue/Dequeue: O(1)")
            self.hud_stats_lbl.config(text=f"buffered={q}  ·  delivered={d_cnt}  ·  ops={self.op_counter}")
            self.hud_struct_lbl.config(text="collections.deque (block linked list)")
        elif tab == "search":
            tn = self.trie_engine.total_nodes()
            md = self.trie_engine.max_depth()
            self.hud_title.config(text="TRIE  ·  PREFIX TREE TYPEAHEAD", fg=COLOR_YELLOW)
            self.hud_complexity.config(text="Lookup: O(L)  ·  L = len(query)")
            self.hud_stats_lbl.config(text=f"nodes={tn}  ·  max_depth={md}  ·  ops={self.op_counter}")
            self.hud_struct_lbl.config(text="TrieNode { children: dict[str, TrieNode] }")

    def cancel_active_animation(self):
        self._anim_token += 1
        if self.active_animation is not None:
            self.after_cancel(self.active_animation)
            self.active_animation = None
        if self._anim_finalize is not None:
            fn = self._anim_finalize
            self._anim_finalize = None
            fn()

    def _next_chevron_phase(self) -> float:
        now = time.perf_counter()
        dt = max(0.0, now - self._chevron_last_t)
        self._chevron_last_t = now
        self._chevron_phase += dt * 0.9 * self.animation_speed
        return self._chevron_phase

    def _run_anim_stages(self, tab_name, stages, on_complete=None, finalize_fn=None, tick_ms=16):
        """Time-based (~60fps) sequential stage runner scaled by self.animation_speed."""
        self.cancel_active_animation()
        self._stop_pulse()
        if self.current_tab != tab_name:
            if finalize_fn:
                finalize_fn()
            return

        token = self._anim_token
        self._anim_finalize = finalize_fn
        idx = 0
        last_now = time.perf_counter()
        stage_elapsed = 0.0

        def step():
            nonlocal idx, last_now, stage_elapsed
            if token != self._anim_token or self.current_tab != tab_name:
                return
            now = time.perf_counter()
            dt = max(0.0, now - last_now)
            last_now = now
            stage_elapsed += dt * self.animation_speed
            while idx < len(stages):
                dur, draw_fn = stages[idx]
                if dur <= 0:
                    if idx == len(stages) - 1:
                        draw_fn(1.0)
                    idx += 1
                    continue
                if stage_elapsed >= dur:
                    if idx == len(stages) - 1:
                        draw_fn(1.0)
                    stage_elapsed -= dur
                    idx += 1
                else:
                    t = min(1.0, stage_elapsed / dur)
                    draw_fn(t)
                    self.active_animation = self.after(tick_ms, step)
                    return

            self.active_animation = None
            self._anim_finalize = None
            if on_complete:
                on_complete()

        step()

    def _stop_pulse(self):
        if self.pulse_job is not None:
            self.after_cancel(self.pulse_job)
            self.pulse_job = None

    def _on_canvas_resize(self, event):
        size = (event.width, event.height)
        if size == self._last_canvas_size:
            return
        self._last_canvas_size = size
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(30, self._redraw_current_preserve_state)

    def _redraw_current_preserve_state(self):
        """Re-render current tab at new dimensions without wiping user selections."""
        self._resize_job = None
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        if (w, h) != self._grid_size:
            self._draw_grid_bg()
        if self.active_animation is not None:
            return
        tab = self.current_tab
        if tab == "network":
            if self.last_mutual_data:
                u1, u2, mutuals = self.last_mutual_data
                self.draw_graph(selected_a=u1, selected_b=u2, mutuals=mutuals, shared_edge_progress=1.0)
            else:
                self.draw_graph()
        elif tab == "feed":
            self.draw_heap_tree()
        elif tab == "messaging":
            self.draw_messaging_pipeline()
        elif tab == "search":
            if self.last_trie_data:
                q, trav, valid, _ = self.last_trie_data
                self.draw_trie_tree(query=q, traversed_nodes=trav, is_valid=valid, shimmer_children=valid)
            else:
                q = self._get_entry_val(self.search_entry) if hasattr(self, "search_entry") else ""
                self.draw_trie_tree(query=q)

    def _inc_ops(self):
        self.op_counter += 1

    # ==========================================================================
    # CANVAS DRAWING & INTERACTION UTILITIES
    # ==========================================================================
    def _draw_rounded_on(self, canvas, x1, y1, x2, y2, r=8, **kwargs):
        r = min(r, abs(x2 - x1) / 2, abs(y2 - y1) / 2)
        pts = [
            x1 + r, y1,  x2 - r, y1,  x2, y1,  x2, y1 + r,
            x2, y2 - r,  x2, y2,  x2 - r, y2,  x1 + r, y2,
            x1, y2,  x1, y2 - r,  x1, y1 + r,  x1, y1,
        ]
        return canvas.create_polygon(pts, smooth=True, **kwargs)

    def _create_rounded_rect(self, x1, y1, x2, y2, r=8, **kwargs):
        return self._draw_rounded_on(self.canvas, x1, y1, x2, y2, r=r, **kwargs)

    def _begin_scene(self):
        self.canvas.delete("scene")
        self.canvas.delete("tooltip")
        self._hitboxes.clear()
        if not self.canvas.find_withtag("grid"):
            self._draw_grid_bg()

    def _end_scene(self):
        self.canvas.addtag_withtag("scene", "all")
        self.canvas.dtag("grid", "scene")
        self.canvas.tag_lower("grid")
        if self._hover_xy is not None:
            self._render_tooltip_at(*self._hover_xy)

    def _draw_grid_bg(self):
        """Subtle cached dot-grid background for the engine canvas."""
        self.canvas.delete("grid")
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        self._grid_size = (w, h)
        spacing = 28
        for x in range(14, w + spacing, spacing):
            for y in range(14, h + spacing, spacing):
                self.canvas.create_rectangle(x - 1, y - 1, x + 1, y + 1,
                                             fill=GRID_DOT, outline="", tags=("grid",))
        self.canvas.tag_lower("grid")

    def _draw_glow(self, x, y, radius, color, rings=3, alpha=1.0):
        """Draw concentric glow rings around a point with optional fade alpha."""
        for i in range(rings, 0, -1):
            r = radius + i * 5
            w = max(0.6, 1.8 / i)
            ring_col = lerp_color(ENGINE_BG, color, alpha * (0.45 + 0.55 / i))
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    outline=ring_col, width=w)

    def _draw_shockwaves(self, coords, shockwaves, echo=True):
        """Draw smooth eased expanding ripple shockwaves with fading stroke & echo."""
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
            r = 20 + eased * 54
            w_line = max(0.6, 3.4 * (1.0 - wave_t))
            alpha_col = lerp_color(wave_col, ENGINE_BG, min(1.0, wave_t * 0.90))
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    outline=alpha_col, width=w_line)
            if echo and 0.16 < wave_t < 0.96:
                echo_t = (wave_t - 0.16) / 0.80
                er = 18 + ease_out_quart(echo_t) * 44
                ew = max(0.5, 2.0 * (1.0 - echo_t))
                ecol = lerp_color(wave_col, ENGINE_BG, min(1.0, 0.25 + echo_t * 0.72))
                self.canvas.create_oval(x - er, y - er, x + er, y + er,
                                        outline=ecol, width=ew)

    def _draw_particle(self, x, y, radius, color, halo=True, alpha=1.0):
        """Draw a luminous particle dot with optional glowing halo."""
        core_col = lerp_color(ENGINE_BG, color, alpha)
        edge_col = lerp_color(ENGINE_BG, "#FFFFFF", alpha)
        if halo:
            self.canvas.create_oval(x - radius * 2.3, y - radius * 2.3,
                                    x + radius * 2.3, y + radius * 2.3,
                                    fill="", outline=core_col, width=1.2)
        self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                fill=core_col, outline=edge_col, width=1.0)

    def _draw_comet_beam(self, x1, y1, x2, y2, prog, color, width=3.0, head_r=5.0, trail_len=0.28):
        """Draw a luminous laser beam with tapered fading comet tail particles."""
        prog = max(0.0, min(1.0, prog))
        if prog <= 0.0:
            return
        px = lerp(x1, x2, prog)
        py = lerp(y1, y2, prog)
        glow_col = lerp_color(ENGINE_BG, color, 0.45)
        self.canvas.create_line(x1, y1, px, py, fill=glow_col, width=width * 2.1, capstyle=tk.ROUND)
        self.canvas.create_line(x1, y1, px, py, fill=color, width=width, capstyle=tk.ROUND)
        for k in (3, 2, 1):
            t_sub = max(0.0, prog - k * (trail_len / 3.5))
            if t_sub > 0.0:
                tx = lerp(x1, x2, t_sub)
                ty = lerp(y1, y2, t_sub)
                fade = max(0.18, 1.0 - k * 0.26)
                tr = max(1.6, head_r * (1.0 - k * 0.20))
                tcol = lerp_color(ENGINE_BG, color, fade)
                self.canvas.create_oval(tx - tr, ty - tr, tx + tr, ty + tr, fill=tcol, outline="")
        self._draw_particle(px, py, head_r, color, halo=True)

    def _draw_floating_badge(self, x, y, text, bg_col, fg_col="#FFFFFF", border_col=None,
                             font_size=8, max_w=None):
        """Draw a measured rounded floating badge clamped within canvas bounds."""
        border = border_col or bg_col
        w = self.canvas.winfo_width() or 600
        cap = max_w or max(160, w - 36)
        disp = text
        while len(disp) > 12 and self._measure_text(disp, "Consolas", font_size, "bold") + 22 > cap:
            disp = disp[:-4] + "…"
        tw = self._measure_text(disp, "Consolas", font_size, "bold")
        bw = min(cap, tw + 22)
        bh = 24
        cx = max(bw / 2 + 12, min(w - bw / 2 - 12, x))
        x1, y1 = cx - bw / 2, y - bh / 2
        x2, y2 = cx + bw / 2, y + bh / 2
        self._create_rounded_rect(x1, y1, x2, y2, r=10, fill=bg_col, outline=border, width=1.5)
        self.canvas.create_text(cx, y, text=disp, fill=fg_col,
                                font=("Consolas", font_size, "bold"))

    def _legend_dimensions(self, items):
        max_tw = max((self._measure_text(lbl, "Segoe UI", 9, "normal") for _, lbl in items), default=120)
        box_w = max(185, max_tw + 46)
        item_h = 20
        box_h = 24 + len(items) * item_h + 8
        return box_w, box_h, item_h

    def _draw_legend(self, items):
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        box_w, box_h, item_h = self._legend_dimensions(items)
        bx = max(12, w - box_w - 14)
        by = max(12, h - box_h - 12)
        self._create_rounded_rect(bx, by, bx + box_w, by + box_h, r=8,
                                  fill=ENGINE_CARD, outline=ENGINE_BORDER, width=1.2)
        self.canvas.create_text(bx + 12, by + 11, text="LEGEND", fill=TEXT_MUTED,
                                font=("Consolas", 8, "bold"), anchor="w")
        for i, (color, label) in enumerate(items):
            iy = by + 28 + i * item_h
            if "Edge" in label or "Pointer" in label:
                self.canvas.create_line(bx + 11, iy, bx + 23, iy, fill=color, width=3)
            else:
                self.canvas.create_oval(bx + 12, iy - 4.5, bx + 21, iy + 4.5,
                                        fill=color, outline=color)
            self.canvas.create_text(bx + 30, iy, text=label, fill=TEXT_BRIGHT,
                                    font=("Segoe UI", 9), anchor="w")

    # ---- Canvas Hitbox & Interactive Hover / Click ---------------------------
    def _add_hitbox(self, shape, geom, kind, payload, title, lines):
        self._hitboxes.append((shape, geom, kind, payload, title, lines))

    def _find_hitbox(self, x, y):
        for shape, geom, kind, payload, title, lines in reversed(self._hitboxes):
            if shape == "circle":
                cx, cy, r = geom
                if (x - cx) ** 2 + (y - cy) ** 2 <= (r + 4) ** 2:
                    return (kind, payload, title, lines)
            elif shape == "rect":
                x1, y1, x2, y2 = geom
                if x1 <= x <= x2 and y1 <= y <= y2:
                    return (kind, payload, title, lines)
        return None

    def _on_canvas_motion(self, event):
        self._hover_xy = (event.x, event.y)
        self._render_tooltip_at(event.x, event.y)

    def _on_canvas_leave(self, event):
        self._hover_xy = None
        self.canvas.delete("tooltip")
        self.canvas.configure(cursor="")

    def _render_tooltip_at(self, mx, my):
        self.canvas.delete("tooltip")
        hit = self._find_hitbox(mx, my)
        if not hit:
            self.canvas.configure(cursor="")
            return
        self.canvas.configure(cursor="hand2")
        _, _, title, lines = hit
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540

        max_lw = max(
            self._measure_text(title, "Segoe UI", 9, "bold"),
            *(self._measure_text(ln, "Segoe UI", 8, "normal") for ln in lines),
        )
        tw = min(320, max(175, max_lw + 24))

        # Measure actual wrapped height by rendering text items first, then backing rect
        tx = mx + 14
        ty = my + 14
        if tx + tw > w - 10:
            tx = max(10, mx - tw - 14)

        cur_y = ty + 10
        text_ids = []
        t_id = self.canvas.create_text(
            tx + 10, cur_y, text=title, fill=COLOR_CYAN,
            font=("Segoe UI", 9, "bold"), anchor="nw", width=tw - 20, tags=("tooltip",))
        text_ids.append(t_id)
        bb = self.canvas.bbox(t_id)
        cur_y = (bb[3] if bb else cur_y + 16) + 5

        for ln in lines:
            l_id = self.canvas.create_text(
                tx + 10, cur_y, text=ln, fill=TEXT_BRIGHT,
                font=("Segoe UI", 8), anchor="nw", width=tw - 20, tags=("tooltip",))
            text_ids.append(l_id)
            bb = self.canvas.bbox(l_id)
            cur_y = (bb[3] if bb else cur_y + 14) + 3

        th = (cur_y - ty) + 8
        if ty + th > h - 10:
            dy = max(10, h - th - 10) - ty
            if my - th - 14 >= 10:
                dy = (my - th - 14) - ty
            for tid in text_ids:
                self.canvas.move(tid, 0, dy)
            ty += dy

        bg_id = self._draw_rounded_on(
            self.canvas, tx, ty, tx + tw, ty + th, r=8,
            fill="#0F172A", outline=COLOR_BLUE, width=1.3, tags=("tooltip",))
        self.canvas.tag_lower(bg_id, text_ids[0])

    def _on_canvas_click(self, event):
        hit = self._find_hitbox(event.x, event.y)
        if not hit:
            return
        kind, payload, _, _ = hit
        if kind == "graph_node" and self.current_tab == "network":
            shift = bool(event.state & 0x0001)
            cur_a = self.combo_user_a.get()
            cur_b = self.combo_user_b.get()
            if shift:
                if payload == cur_a and cur_b:
                    self.combo_user_a.set(cur_b)
                    self.conn_user_a.set(cur_b)
                self.combo_user_b.set(payload)
                self.conn_user_b.set(payload)
            else:
                if payload == cur_b and cur_a:
                    self.combo_user_a.set(payload)
                    self.combo_user_b.set(cur_a)
                    self.conn_user_a.set(payload)
                    self.conn_user_b.set(cur_a)
                else:
                    self.combo_user_a.set(payload)
                    self.conn_user_a.set(payload)
            self._update_connection_badge()
            self._refresh_network_inspector()
            self.on_check_mutuals()
        elif kind == "heap_node" and self.current_tab == "feed":
            idx, post = payload
            self.served_lbl.config(
                text=f"Selected [#{idx}] {post.author}  ·  Score {post.score}\n\"{post.content}\"")
            self.status_lbl.config(
                text=f"▸  Inspecting Heap index [{idx}]: {post.author} (Score {post.score}).")
        elif kind == "msg_card" and self.current_tab == "messaging":
            msg = payload
            self.status_lbl.config(
                text=f"▸  Packet #{msg.msg_id} ({msg.sender}, {msg.timestamp}): \"{msg.text}\"")
        elif kind == "trie_node" and self.current_tab == "search":
            prefix = payload
            if prefix == "":
                self.on_clear_search()
            elif prefix is not None:
                self._set_search(prefix)

    # ==========================================================================
    # 1. NETWORK TAB — BUILD & LOGIC
    # ==========================================================================
    def _build_network_tab(self):
        parent = self._make_scrollable_tab(self.tab_network)

        hdr = tk.Frame(parent, bg=LI_BG)
        hdr.pack(fill=tk.X, padx=10, pady=(10, 6))
        tk.Label(hdr, text="Manage Network & Mutual Connections",
                 bg=LI_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        net_sub = tk.Label(hdr, text="Add or remove members, link profiles, and inspect O(min(deg)) intersections.",
                           bg=LI_BG, fg=LI_TEXT_MUTED, font=("Segoe UI", 9),
                           justify=tk.LEFT, anchor="w")
        net_sub.pack(fill=tk.X, anchor="w")
        self._wrap_labels.append(net_sub)

        # ---- Card 1: Add Member ----
        _, add_body = self._make_card_section(parent, "+  Add Network Member", accent_color=LI_BLUE)
        add_body.columnconfigure(0, weight=3)
        add_body.columnconfigure(1, weight=3)
        add_body.columnconfigure(2, weight=0)

        tk.Label(add_body, text="Member Name", bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 2))
        tk.Label(add_body, text="Headline / Role", bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1, sticky="w", padx=(6, 0), pady=(0, 2))

        u_frame, self.new_user_entry = self._make_entry(add_body, width=16)
        u_frame.grid(row=1, column=0, sticky="ew")
        self._attach_placeholder(self.new_user_entry, "e.g. Ada Lovelace")

        r_frame, self.new_role_entry = self._make_entry(add_body, width=16)
        r_frame.grid(row=1, column=1, sticky="ew", padx=(6, 6))
        self._attach_placeholder(self.new_role_entry, "e.g. AI Researcher")

        self.new_user_entry.bind("<Return>", lambda e: self.on_add_user())
        self.new_role_entry.bind("<Return>", lambda e: self.on_add_user())

        ttk.Button(add_body, text="+ Add", style="Success.TButton",
                   command=self.on_add_user).grid(row=1, column=2, sticky="ew")

        # ---- Card 2: Connections & Member Lifecycle ----
        _, conn_body, conn_badge_slot = self._make_card_section(
            parent, "Manage Connections", accent_color=LI_TEXT_MAIN, right_widget=True)

        self.conn_status_lbl = tk.Label(
            conn_badge_slot, text="Connected", bg="#DCFCE7", fg="#166534",
            font=("Segoe UI", 8, "bold"), padx=7, pady=1)
        self.conn_status_lbl.pack()

        pair_row = tk.Frame(conn_body, bg=LI_CARD_BG)
        pair_row.pack(fill=tk.X, pady=(0, 6))
        pair_row.columnconfigure(0, weight=1)
        pair_row.columnconfigure(1, weight=0)
        pair_row.columnconfigure(2, weight=1)

        users = self.graph_engine.get_users()
        self.conn_user_a = ttk.Combobox(pair_row, values=users, state="readonly",
                                        width=12, font=("Segoe UI", 9))
        self.conn_user_a.grid(row=0, column=0, sticky="ew")
        self.conn_user_a.set("Satya Nadella" if "Satya Nadella" in users else (users[0] if users else ""))

        tk.Label(pair_row, text="↔", bg=LI_CARD_BG, fg=LI_BLUE,
                 font=("Segoe UI", 11, "bold")).grid(row=0, column=1, padx=6)

        self.conn_user_b = ttk.Combobox(pair_row, values=users, state="readonly",
                                        width=12, font=("Segoe UI", 9))
        self.conn_user_b.grid(row=0, column=2, sticky="ew")
        self.conn_user_b.set("Demis Hassabis" if "Demis Hassabis" in users else (users[1] if len(users) > 1 else ""))

        self.conn_user_a.bind("<<ComboboxSelected>>", lambda e: self._update_connection_badge())
        self.conn_user_b.bind("<<ComboboxSelected>>", lambda e: self._update_connection_badge())

        act_row = tk.Frame(conn_body, bg=LI_CARD_BG)
        act_row.pack(fill=tk.X)
        for c in range(3):
            act_row.columnconfigure(c, weight=1, uniform="netact")
        ttk.Button(act_row, text="Link Pair", style="Primary.TButton",
                   command=self.on_add_connection).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(act_row, text="Unlink Pair", style="Secondary.TButton",
                   command=self.on_remove_connection).grid(row=0, column=1, sticky="ew", padx=3)
        ttk.Button(act_row, text="Remove Left", style="Danger.TButton",
                   command=self.on_remove_user).grid(row=0, column=2, sticky="ew", padx=(3, 0))

        # ---- Card 3: Inspect Mutual Connections ----
        _, mut_body = self._make_card_section(parent, "Inspect Mutual Connections", accent_color=LI_TEXT_MAIN)
        mut_body.columnconfigure(0, weight=0)
        mut_body.columnconfigure(1, weight=1)
        mut_body.columnconfigure(2, weight=0)

        tk.Label(mut_body, text="Member A", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        self.combo_user_a = ttk.Combobox(mut_body, values=users, state="readonly",
                                         font=("Segoe UI", 9))
        self.combo_user_a.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
        self.combo_user_a.set("Satya Nadella")

        tk.Label(mut_body, text="Member B", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=3)
        self.combo_user_b = ttk.Combobox(mut_body, values=users, state="readonly",
                                         font=("Segoe UI", 9))
        self.combo_user_b.grid(row=1, column=1, columnspan=2, sticky="ew", pady=3)
        self.combo_user_b.set("Demis Hassabis")

        self.combo_user_a.bind("<<ComboboxSelected>>", lambda e: self._refresh_network_inspector())
        self.combo_user_b.bind("<<ComboboxSelected>>", lambda e: self._refresh_network_inspector())

        btn_check_row = tk.Frame(mut_body, bg=LI_CARD_BG)
        btn_check_row.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 4))
        btn_check_row.columnconfigure(0, weight=1)
        ttk.Button(btn_check_row, text="Check Mutual Connections",
                   style="Primary.TButton", command=self.on_check_mutuals).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(btn_check_row, text="Swap", style="Secondary.TButton",
                   command=self._swap_mutual_members).grid(row=0, column=1)

        quick = tk.Frame(mut_body, bg=LI_CARD_BG)
        quick.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        tk.Label(quick, text="Quick Pairs:", bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT, padx=(0, 4))
        for u1, u2 in [("Satya Nadella", "Demis Hassabis"),
                       ("Sundar Pichai", "Sam Altman"),
                       ("Geoffrey Hinton", "Yann LeCun")]:
            lbl = f"{u1.split()[0]} & {u2.split()[0]}"
            ttk.Button(quick, text=lbl, style="Chip.TButton",
                       command=lambda a=u1, b=u2: self._quick_pair(a, b)).pack(side=tk.LEFT, padx=2)

        # ---- Card 4: Inspector & Mutual Results ----
        _, res_body, res_count_slot = self._make_card_section(
            parent, "Inspector & Mutual Results", accent_color=LI_TEXT_MAIN, right_widget=True)

        self.mutual_count_badge = tk.Label(
            res_count_slot, text="Ready", bg="#EFF6FF", fg=LI_BLUE,
            font=("Segoe UI", 8, "bold"), padx=7, pady=1)
        self.mutual_count_badge.pack()

        self.mutual_result_lbl = tk.Label(
            res_body, text="", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
            font=("Segoe UI", 9), justify=tk.LEFT, anchor="w", wraplength=410)
        self.mutual_result_lbl.pack(fill=tk.X, anchor="w")

        self.mutual_tags_frame = tk.Frame(res_body, bg=LI_CARD_BG)
        self.mutual_tags_frame.pack(fill=tk.X, pady=(4, 0))

        self._make_dsa_card(
            parent,
            "Adjacency List with Hash Sets",
            [
                "• dict[str, set[str]]  ->  O(1) neighbor lookup",
                "• Mutuals: set intersection adj[A] & adj[B]",
                "• Time: O(min(deg(A), deg(B)))  |  Space: O(V + E)",
            ],
            accent=LI_BLUE,
        )

        self._update_connection_badge()
        self._refresh_network_inspector()

    # ---- Network callbacks ---------------------------------------------------
    def _update_connection_badge(self):
        if not hasattr(self, "conn_status_lbl"):
            return
        u = self.conn_user_a.get()
        v = self.conn_user_b.get()
        if not u or not v or u == v:
            self.conn_status_lbl.config(text="Pick Pair", bg="#F1F5F9", fg=LI_TEXT_MUTED)
        elif self.graph_engine.has_connection(u, v):
            self.conn_status_lbl.config(text="Connected ✓", bg="#DCFCE7", fg="#166534")
        else:
            self.conn_status_lbl.config(text="Not Linked", bg="#FEF3C7", fg="#92400E")

    def _refresh_network_inspector(self):
        if not hasattr(self, "mutual_result_lbl"):
            return
        u1 = self.combo_user_a.get()
        u2 = self.combo_user_b.get()
        lines = []
        for tag, u in (("A", u1), ("B", u2)):
            if u and u in self.graph_engine.adj:
                role = self.graph_engine.roles.get(u, "LinkedIn Member")
                deg = len(self.graph_engine.adj[u])
                lines.append(f"{tag}: {u}  ·  {role} ({deg} links)")
        if not lines:
            lines.append("Select Member A and Member B or click nodes on the graph.")
        self.mutual_result_lbl.config(text="\n".join(lines))
        self.mutual_count_badge.config(text="Idle", bg="#F1F5F9", fg=LI_TEXT_MUTED)
        for w in self.mutual_tags_frame.winfo_children():
            w.destroy()

    def _swap_mutual_members(self):
        a, b = self.combo_user_a.get(), self.combo_user_b.get()
        self.combo_user_a.set(b)
        self.combo_user_b.set(a)
        self.on_check_mutuals()

    def _refresh_user_combos(self):
        users = self.graph_engine.get_users()
        for combo in (self.combo_user_a, self.combo_user_b, self.conn_user_a, self.conn_user_b):
            cur = combo.get()
            combo["values"] = users
            if cur not in users:
                combo.set(users[0] if users else "")
        if hasattr(self, "feed_author"):
            merged = list(dict.fromkeys(users + ["Alex Morgan", "Sarah Connor", "Indrajit (Student)"]))
            self.feed_author["values"] = merged
        if hasattr(self, "msg_partner"):
            merged_m = list(dict.fromkeys(users + ["Google Recruiter", "Indrajit"]))
            self.msg_partner["values"] = merged_m
        self._update_connection_badge()

    def on_add_user(self):
        name = self._get_entry_val(self.new_user_entry)
        role = self._get_entry_val(self.new_role_entry) or "LinkedIn Member"
        if not name:
            messagebox.showwarning("Input Required", "Please enter a member name.")
            return
        if self.graph_engine.add_user(name, role):
            self._inc_ops()
            self.last_mutual_data = None
            self._refresh_user_combos()
            self.conn_user_a.set(name)
            self._update_connection_badge()
            self._clear_placeholder_entry(self.new_user_entry)
            self._update_hud_metadata("network")
            self.status_lbl.config(text=f"▸  Added member '{name}' ({role}). V={len(self.graph_engine.adj)}")
            self.animate_node_spawn(name)
        else:
            messagebox.showinfo("Duplicate", f"'{name}' already exists in the graph.")

    def on_remove_user(self):
        target = self.conn_user_a.get()
        if not target:
            messagebox.showwarning("Select Member", "Choose a member in the left selector to remove.")
            return
        deg = len(self.graph_engine.adj.get(target, set()))
        if deg > 0:
            ok = messagebox.askyesno(
                "Remove Member",
                f"Remove '{target}' and all {deg} of their connection(s) from the graph?",
            )
            if not ok:
                return
        if self.graph_engine.remove_user(target):
            self.cancel_active_animation()
            self._stop_pulse()
            self._inc_ops()
            self.last_mutual_data = None
            self._refresh_user_combos()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self.status_lbl.config(text=f"▸  Removed '{target}'. V={len(self.graph_engine.adj)}, E={self.graph_engine.edge_count()}")
            self.draw_graph()

    def on_add_connection(self):
        u = self.conn_user_a.get()
        v = self.conn_user_b.get()
        if not u or not v:
            messagebox.showwarning("Select Users", "Pick two users to connect.")
            return
        if u == v:
            messagebox.showinfo("Self-Loop", "Cannot connect a user to themselves.")
            return
        if self.graph_engine.add_connection(u, v):
            self._inc_ops()
            self.last_mutual_data = None
            self._update_connection_badge()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self.status_lbl.config(
                text=f"▸  Connected '{u.split()[0]}' ↔ '{v.split()[0]}'. E={self.graph_engine.edge_count()}")
            self.animate_edge_link(u, v)
        else:
            messagebox.showinfo("Exists", "Connection already exists or users not found.")

    def on_remove_connection(self):
        u = self.conn_user_a.get()
        v = self.conn_user_b.get()
        if not u or not v:
            messagebox.showwarning("Select Users", "Pick two users to disconnect.")
            return
        if self.graph_engine.remove_connection(u, v):
            self._inc_ops()
            self.last_mutual_data = None
            self._update_connection_badge()
            self._refresh_network_inspector()
            self._update_hud_metadata("network")
            self.status_lbl.config(
                text=f"▸  Unlinked '{u.split()[0]}' and '{v.split()[0]}'. E={self.graph_engine.edge_count()}")
            self.animate_edge_unlink(u, v)
        else:
            messagebox.showinfo("Not Found", "No connection exists between these users.")

    def _quick_pair(self, a, b):
        users = self.graph_engine.get_users()
        if a in users and b in users:
            self.combo_user_a.set(a)
            self.combo_user_b.set(b)
            self.conn_user_a.set(a)
            self.conn_user_b.set(b)
            self._update_connection_badge()
            self.on_check_mutuals()

    def on_check_mutuals(self):
        u1, u2 = self.combo_user_a.get(), self.combo_user_b.get()
        if not u1 or not u2:
            messagebox.showwarning("Selection Required", "Pick both Member A and Member B.")
            return
        for w in self.mutual_tags_frame.winfo_children():
            w.destroy()
        if u1 == u2:
            self.last_mutual_data = None
            self.mutual_count_badge.config(text="Same User", bg="#FEF3C7", fg="#92400E")
            self.mutual_result_lbl.config(text=f"Member A and B are both {u1}. Select two distinct members.")
            self.cancel_active_animation()
            self._stop_pulse()
            self.draw_graph(selected_a=u1, selected_b=u2, mutuals=set())
            return
        self._inc_ops()
        self._update_hud_metadata("network")
        mutuals = self.graph_engine.get_mutual_connections(u1, u2)
        if mutuals:
            self.mutual_count_badge.config(text=f"{len(mutuals)} Mutual", bg="#DCFCE7", fg="#166534")
            self.mutual_result_lbl.config(
                text=f"Shared connections between {u1} and {u2}:")
            self.mutual_tags_frame.columnconfigure(0, weight=1)
            self.mutual_tags_frame.columnconfigure(1, weight=1)
            for idx, m in enumerate(sorted(mutuals)):
                pill = tk.Label(self.mutual_tags_frame, text=f"✓ {m}",
                                bg="#DCFCE7", fg="#166534",
                                font=("Segoe UI", 8, "bold"),
                                padx=8, pady=3, bd=0,
                                highlightthickness=1, highlightbackground="#86EFAC")
                pill.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
            self.status_lbl.config(
                text=f"▸  Intersection: {len(mutuals)} mutual(s) — {', '.join(sorted(mutuals))}")
        else:
            self.mutual_count_badge.config(text="0 Mutuals", bg="#FEE2E2", fg="#991B1B")
            self.mutual_result_lbl.config(
                text=f"No mutual connections between {u1} and {u2} (disjoint neighbor sets).")
            self.status_lbl.config(text="▸  Intersection → ∅ (0 mutual connections)")

        self.animate_mutual_discovery(u1, u2, mutuals)

    # ---- Graph Animations ---------------------------------------------------
    def _graph_layout_coords(self, users, w, h, has_banner=False):
        n = len(users)
        if n == 0:
            return {}, {}, 24
        legend_items = [
            (COLOR_BLUE,   "Selected Members (A & B)"),
            (COLOR_GREEN,  "Mutual Connection(s)"),
            (COLOR_YELLOW, "Shared Edges"),
        ]
        _, legend_h, _ = self._legend_dimensions(legend_items)
        safe_top = 52
        safe_bottom = max(54, legend_h - 10)
        cx = w / 2
        cy = safe_top + (h - safe_top - safe_bottom) / 2
        rx = max(100, min(w * 0.36, w / 2 - 115))
        ry = max(85, min((h - safe_top - safe_bottom) * 0.39, (h - safe_top - safe_bottom) / 2 - 48))
        base_radius = min(26, max(14, int((2 * math.pi * min(rx, ry)) / (max(n, 1) * 3.1))))
        coords = {}
        angles = {}
        for i, user in enumerate(users):
            angle = 2 * math.pi * i / n - math.pi / 2
            angles[user] = angle
            coords[user] = (cx + rx * math.cos(angle), cy + ry * math.sin(angle))
        return coords, angles, base_radius

    def animate_mutual_discovery(self, u1, u2, mutuals):
        """Cinematic O(min(deg(A), deg(B))) traversal & set-intersection animation."""
        self.last_mutual_data = (u1, u2, mutuals)

        adj_a = self.graph_engine.adj.get(u1, set())
        adj_b = self.graph_engine.adj.get(u2, set())
        mutual_set = set(mutuals)
        a_smaller = len(adj_a) <= len(adj_b)
        small_u, large_u = (u1, u2) if a_smaller else (u2, u1)
        small_adj = adj_a if a_smaller else adj_b
        small_col = COLOR_BLUE if a_smaller else COLOR_CYAN
        large_col = COLOR_CYAN if a_smaller else COLOR_BLUE

        def draw_p1(t):
            eased = ease_out_quart(t)
            waves = [(u1, eased, COLOR_BLUE), (u2, eased, COLOR_CYAN)]
            scale = 1.0 + 0.28 * math.sin(t * math.pi)
            scales = {u1: scale, u2: scale}
            self.status_lbl.config(
                text=f"[Phase 1/3] |adj[{u1.split()[0]}]|={len(adj_a)} vs |adj[{u2.split()[0]}]|={len(adj_b)} — Selecting smaller set '{small_u.split()[0]}'…")
            banner = f"SCANNING: |adj[{u1.split()[0]}]|={len(adj_a)} vs |adj[{u2.split()[0]}]|={len(adj_b)}  ->  Probing '{small_u.split()[0]}'"
            self.draw_graph(selected_a=u1, selected_b=u2, mutuals=set(),
                            shockwaves=waves, node_scales=scales,
                            shared_edge_progress=0.0, banner_text=banner)

        def draw_p2(t):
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

            self.status_lbl.config(
                text=f"[Phase 2/3] Probing {len(small_adj)} neighbor(s) of '{small_u.split()[0]}' in O(1) hash lookup…")
            banner = f"INTERSECTING: Probing {len(small_adj)} edge(s) of '{small_u.split()[0]}' against adj[{large_u.split()[0]}]"
            self.draw_graph(selected_a=u1, selected_b=u2, mutuals=set(),
                            active_pulses=pulses, highlight_tint=scan_tint,
                            shockwaves=sparks, shared_edge_progress=0.0,
                            banner_text=banner)

        def draw_p3(t):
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
                    waves.append((m, t, COLOR_GREEN))
                    bounce = 1.0 + 0.30 * (1.0 - ease_out_bounce(min(1.0, t * 1.15)))
                    scales[m] = bounce
                banner = f"✓ MUTUAL DISCOVERY: {len(mutual_set)} Mutual(s) in O(min(deg(A), deg(B)))"
                self.status_lbl.config(
                    text=f"✓ [Phase 3/3] Found {len(mutual_set)} mutual connection(s): {', '.join(sorted(mutual_set))}")
            else:
                waves.append((u1, t, COLOR_RED))
                waves.append((u2, t, COLOR_RED))
                banner = f"✗ EMPTY SET: adj[{u1.split()[0]}] ∩ adj[{u2.split()[0]}] = ∅"
                self.status_lbl.config(
                    text=f"▸  Intersection → ∅ (No shared connections between '{u1.split()[0]}' and '{u2.split()[0]}').")

            self.draw_graph(selected_a=u1, selected_b=u2, mutuals=mutual_set,
                            shockwaves=waves, node_scales=scales,
                            highlight_tint=fade_tint,
                            shared_edge_progress=eased,
                            revealed_mutuals=mutual_set if t > 0.08 else set(),
                            banner_text=banner)

        stages = [(0.48, draw_p1), (0.72, draw_p2), (0.76, draw_p3)]
        self._run_anim_stages(
            "network", stages,
            on_complete=lambda: self._start_graph_pulse(u1, u2, mutual_set),
            finalize_fn=lambda: self.draw_graph(selected_a=u1, selected_b=u2, mutuals=mutual_set, shared_edge_progress=1.0),
        )

    def _start_graph_pulse(self, u1, u2, mutuals):
        """Ambient breathing pulse loop for active mutual discovery state."""
        self._stop_pulse()
        if self.current_tab != "network":
            return

        last_now = time.perf_counter()
        elapsed = 0.0

        def pulse():
            nonlocal last_now, elapsed
            if self.current_tab != "network" or self.last_mutual_data != (u1, u2, mutuals):
                return
            now = time.perf_counter()
            elapsed += max(0.0, now - last_now) * self.animation_speed
            last_now = now
            t_wave = (math.sin(elapsed * 3.0) + 1.0) / 2.0

            scales = {}
            for m in mutuals:
                scales[m] = 1.0 + 0.09 * t_wave
            scales[u1] = 1.0 + 0.05 * math.cos(elapsed * 3.0)
            scales[u2] = 1.0 + 0.05 * math.cos(elapsed * 3.0)

            self.draw_graph(selected_a=u1, selected_b=u2, mutuals=mutuals,
                            node_scales=scales, shared_edge_progress=1.0,
                            pulse_offset=elapsed * 55.0)
            self.pulse_job = self.after(33, pulse)

        pulse()

    def animate_node_spawn(self, user):
        """Smoothly interpolate existing nodes to new ring slots while new member pops in."""
        prev_coords = dict(self._prev_graph_coords)
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        users = self.graph_engine.get_users()
        target_coords, _, _ = self._graph_layout_coords(users, w, h, has_banner=True)

        def draw_step(t):
            eased_pos = ease_out_quart(t)
            interp_coords = {}
            for u, (tx, ty) in target_coords.items():
                if u in prev_coords:
                    ox, oy = prev_coords[u]
                    interp_coords[u] = (lerp(ox, tx, eased_pos), lerp(oy, ty, eased_pos))
                else:
                    interp_coords[u] = (tx, ty)

            scale = max(0.05, ease_out_back(t))
            waves = [(user, t, COLOR_CYAN)]
            scales = {user: scale}
            banner = f"MEMBER ADDED: '{user}' inserted into Adjacency List in O(1)"
            self.draw_graph(shockwaves=waves, node_scales=scales,
                            override_coords=interp_coords, banner_text=banner)

        self._run_anim_stages(
            "network", [(0.45, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
        )

    def animate_edge_link(self, u, v):
        """Twin comet beams collide at midpoint with shockwave burst, then unfurl edge."""
        def draw_step(t):
            if t < 0.55:
                p = ease_out_quart(t / 0.55) * 0.5
                pulses = [(u, v, p, COLOR_CYAN), (v, u, p, COLOR_BLUE)]
                self.draw_graph(active_pulses=pulses, suppressed_edge=(u, v),
                                banner_text=f"LINKING: Adding undirected edge '{u.split()[0]}' <-> '{v.split()[0]}'")
            else:
                bt = (t - 0.55) / 0.45
                coords = self._prev_graph_coords
                waves = [(u, bt, COLOR_BLUE), (v, bt, COLOR_CYAN)]
                if u in coords and v in coords:
                    mx = (coords[u][0] + coords[v][0]) / 2
                    my = (coords[u][1] + coords[v][1]) / 2
                    waves.append(((mx, my), bt, COLOR_YELLOW))
                self.draw_graph(shockwaves=waves,
                                highlighted_edge=(u, v, COLOR_CYAN, 1.0 - bt * 0.4),
                                banner_text=f"✓ LINKED: O(1) symmetric insert into adj[{u.split()[0]}] & adj[{v.split()[0]}]")

        self._run_anim_stages(
            "network", [(0.56, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
        )

    def animate_edge_unlink(self, u, v):
        """Red laser edge snaps at midpoint and retracts back to endpoints."""
        def draw_step(t):
            waves = [(u, t, COLOR_RED), (v, t, COLOR_RED)]
            self.draw_graph(shockwaves=waves, severing_edge=(u, v, t),
                            banner_text=f"UNLINKING: Removing edge '{u.split()[0]}' <-> '{v.split()[0]}' in O(1)")

        self._run_anim_stages(
            "network", [(0.42, draw_step)],
            on_complete=self.draw_graph,
            finalize_fn=self.draw_graph,
        )

    # ---- Graph Drawing -------------------------------------------------------
    def draw_graph(self, selected_a=None, selected_b=None, mutuals=None,
                   active_pulses=None, shockwaves=None, node_scales=None,
                   shared_edge_progress=1.0, revealed_mutuals=None,
                   highlight_tint=None, pulse_offset=0, banner_text=None,
                   override_coords=None, suppressed_edge=None,
                   highlighted_edge=None, severing_edge=None):
        if self.current_tab != "network":
            return
        mutuals = mutuals or set()
        active_mutuals = revealed_mutuals if revealed_mutuals is not None else mutuals
        node_scales = node_scales or {}
        highlight_tint = highlight_tint or {}

        self._begin_scene()

        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540

        users = self.graph_engine.get_users()
        n = len(users)
        if n == 0:
            self._prev_graph_coords = {}
            self.canvas.create_text(w / 2, h / 2, text="[ Graph is empty — add members on the left ]",
                                    fill=TEXT_DIM, font=("Segoe UI", 11))
            self._end_scene()
            return

        legend_items = [
            (COLOR_BLUE,   "Selected Members (A & B)"),
            (COLOR_GREEN,  "Mutual Connection(s)"),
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

        # Base Edges
        drawn = set()
        for u in users:
            for v in self.graph_engine.adj.get(u, set()):
                key = tuple(sorted([u, v]))
                if key in drawn or key == suppressed_key:
                    continue
                drawn.add(key)
                if u not in coords or v not in coords:
                    continue
                x1, y1 = coords[u]
                x2, y2 = coords[v]

                is_shared = False
                if selected_a and selected_b and active_mutuals:
                    if ((u == selected_a or u == selected_b) and v in active_mutuals) or \
                       ((v == selected_a or v == selected_b) and u in active_mutuals):
                        is_shared = True
                is_direct = (selected_a and selected_b and
                             key == tuple(sorted([selected_a, selected_b])))
                touches_a = selected_a and (u == selected_a or v == selected_a)
                touches_b = selected_b and (u == selected_b or v == selected_b)

                if key == hl_key:
                    _, _, h_col, h_str = highlighted_edge
                    glow_c = lerp_color("#334155", h_col, max(0.0, min(1.0, h_str)))
                    self.canvas.create_line(x1, y1, x2, y2, fill=glow_c, width=4.0)
                    self.canvas.create_line(x1, y1, x2, y2, fill=h_col, width=2.2)
                elif is_shared:
                    pass
                elif is_direct:
                    self.canvas.create_line(x1, y1, x2, y2, fill=COLOR_BLUE, width=2.5, dash=(6, 3))
                elif selected_a and selected_b:
                    if touches_a:
                        self.canvas.create_line(x1, y1, x2, y2, fill="#0369A1", width=1.6)
                    elif touches_b:
                        self.canvas.create_line(x1, y1, x2, y2, fill="#155E75", width=1.6)
                    else:
                        self.canvas.create_line(x1, y1, x2, y2, fill="#1E293B", width=1.2)
                else:
                    self.canvas.create_line(x1, y1, x2, y2, fill="#334155", width=1.5)

        # Severing / Retracting Edge during Unlink
        if severing_edge:
            su, sv, st = severing_edge
            if su in coords and sv in coords:
                x1, y1 = coords[su]
                x2, y2 = coords[sv]
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                retract = ease_out_quart(st)
                sx1, sy1 = lerp(mx, x1, retract), lerp(my, y1, retract)
                sx2, sy2 = lerp(mx, x2, retract), lerp(my, y2, retract)
                rcol = lerp_color(COLOR_RED, ENGINE_BG, min(1.0, st * 0.7))
                if st < 0.92:
                    self.canvas.create_line(x1, y1, sx1, sy1, fill=rcol, width=3.0)
                    self.canvas.create_line(x2, y2, sx2, sy2, fill=rcol, width=3.0)
                    self._draw_particle(sx1, sy1, 3.5, COLOR_ORANGE, halo=True, alpha=1.0 - st)
                    self._draw_particle(sx2, sy2, 3.5, COLOR_ORANGE, halo=True, alpha=1.0 - st)

        # Active Signal Comet Pulses
        if active_pulses:
            for from_u, to_u, prog, p_col in active_pulses:
                if from_u in coords and to_u in coords:
                    x1, y1 = coords[from_u]
                    x2, y2 = coords[to_u]
                    self._draw_comet_beam(x1, y1, x2, y2, prog, p_col, width=2.8, head_r=4.6)

        # Overlay: Shared Golden Laser Edges
        if selected_a and selected_b and active_mutuals and shared_edge_progress > 0:
            for m in active_mutuals:
                for src in (selected_a, selected_b):
                    if src in coords and m in coords and self.graph_engine.has_connection(src, m):
                        x1, y1 = coords[src]
                        x2, y2 = coords[m]
                        ex = lerp(x1, x2, shared_edge_progress)
                        ey = lerp(y1, y2, shared_edge_progress)
                        self.canvas.create_line(x1, y1, ex, ey, fill=GLOW_YELLOW, width=7.5, capstyle=tk.ROUND)
                        self.canvas.create_line(x1, y1, ex, ey, fill=COLOR_YELLOW, width=3.2, capstyle=tk.ROUND)
                        if shared_edge_progress < 1.0:
                            self._draw_particle(ex, ey, 5.5, "#FFFFFF", halo=True)
                        elif pulse_offset > 0:
                            spark_t = ((pulse_offset + (hash(src + m) % 50)) % 100) / 100.0
                            sx = lerp(x1, x2, spark_t)
                            sy = lerp(y1, y2, spark_t)
                            self._draw_particle(sx, sy, 3.8, "#FFFFFF", halo=True)

        # Shockwaves
        self._draw_shockwaves(coords, shockwaves)

        # Nodes & Radial Pill Labels
        mutual_badges = []
        for user, (x, y) in coords.items():
            is_a = (user == selected_a)
            is_b = (user == selected_b)
            is_sel = is_a or is_b
            is_mut = user in active_mutuals
            sc = node_scales.get(user, 1.0)
            radius = base_radius * sc

            if is_a:
                self._draw_glow(x, y, radius, COLOR_BLUE, 3)
                fill, outline, ow = "#0C4A6E", COLOR_BLUE, 3.2
            elif is_b:
                self._draw_glow(x, y, radius, COLOR_CYAN, 3)
                fill, outline, ow = "#164E63", COLOR_CYAN, 3.2
            elif is_mut:
                self._draw_glow(x, y, radius, COLOR_GREEN, 3)
                fill, outline, ow = "#14532D", COLOR_GREEN, 3.2
                badge_y = (y + radius + 16) if (math.sin(angles[user]) < -0.35 or y - radius < 68) else (y - radius - 16)
                mutual_badges.append((x, badge_y))
            elif user in highlight_tint:
                fill, outline, ow = highlight_tint[user], COLOR_CYAN, 2.5
            else:
                fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.8

            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                    fill=fill, outline=outline, width=ow)
            if sc > 0.35:
                initials = "".join(p[0].upper() for p in user.split()[:2])
                fs = max(7, int(10 * min(1.25, sc)))
                t_col = lerp_color(fill, "#FFFFFF", min(1.0, (sc - 0.35) / 0.45))
                self.canvas.create_text(x, y, text=initials, fill=t_col,
                                        font=("Segoe UI", fs, "bold"))

            if is_sel:
                tag_txt = "A" if is_a else "B"
                tag_col = COLOR_BLUE if is_a else COLOR_CYAN
                bx, by = x + radius * 0.72, y - radius * 0.72
                self.canvas.create_oval(bx - 8, by - 8, bx + 8, by + 8,
                                        fill="#0F172A", outline=tag_col, width=1.4)
                self.canvas.create_text(bx, by, text=tag_txt, fill=tag_col,
                                        font=("Consolas", 7, "bold"))

            # Radial outward label with dark backdrop pill so edges never cut text
            ang = angles[user]
            ca, sa = math.cos(ang), math.sin(ang)
            lbl_dist = radius + 12
            lx = x + ca * lbl_dist
            ly = y + sa * lbl_dist
            if abs(ca) < 0.35:
                anchor = "s" if sa < 0 else "n"
            elif ca > 0:
                anchor = "w"
            else:
                anchor = "e"

            lbl_w = self._measure_text(user, "Segoe UI", 9, "bold") + 10
            lbl_h = 17
            px1 = lx if anchor == "w" else (lx - lbl_w if anchor == "e" else lx - lbl_w / 2)
            py1 = ly if anchor == "n" else (ly - lbl_h if anchor == "s" else ly - lbl_h / 2)
            self._create_rounded_rect(px1, py1, px1 + lbl_w, py1 + lbl_h, r=5,
                                      fill=ENGINE_BG, outline="")
            name_col = TEXT_BRIGHT if (is_sel or is_mut) else TEXT_DIM
            self.canvas.create_text(lx, ly, text=user, fill=name_col,
                                    font=("Segoe UI", 9, "bold"), anchor=anchor)

            deg = len(self.graph_engine.adj.get(user, set()))
            role = self.graph_engine.roles.get(user, "LinkedIn Member")
            self._add_hitbox(
                "circle", (x, y, radius), "graph_node", user, user,
                [role, f"Connections (deg): {deg}", "Click: Select A  |  Shift+Click: Select B"],
            )

        # Post-node overlay pass for MUTUAL badges
        for bx, by in mutual_badges:
            self._draw_floating_badge(bx, by, "✓ MUTUAL",
                                      bg_col="#064E3B", fg_col=COLOR_GREEN, border_col=COLOR_GREEN)

        if banner_text:
            self._draw_floating_badge(w / 2, 24, banner_text,
                                      bg_col="#0F172A", fg_col=COLOR_CYAN, border_col=COLOR_BLUE)

        self._draw_legend(legend_items)
        self._end_scene()

    # ==========================================================================
    # 2. FEED TAB — BUILD & LOGIC
    # ==========================================================================
    def _build_feed_tab(self):
        parent = self._make_scrollable_tab(self.tab_feed)

        hdr = tk.Frame(parent, bg=LI_BG)
        hdr.pack(fill=tk.X, padx=10, pady=(10, 6))
        tk.Label(hdr, text="Feed Ranking & Max-Heap Priority Queue",
                 bg=LI_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        feed_sub = tk.Label(hdr, text="Posts ranked dynamically by engagement score in O(log N).",
                            bg=LI_BG, fg=LI_TEXT_MUTED, font=("Segoe UI", 9),
                            justify=tk.LEFT, anchor="w")
        feed_sub.pack(fill=tk.X, anchor="w")
        self._wrap_labels.append(feed_sub)

        # ---- Card 1: Publish Post ----
        _, form_body = self._make_card_section(parent, "+  Submit New Post", accent_color=LI_BLUE)
        form_body.columnconfigure(0, weight=0)
        form_body.columnconfigure(1, weight=1)

        tk.Label(form_body, text="Author", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        authors = list(dict.fromkeys(
            self.graph_engine.get_users() + ["Alex Morgan", "Sarah Connor", "Indrajit (Student)"]
        ))
        self.feed_author = ttk.Combobox(form_body, values=authors, width=16, font=("Segoe UI", 9))
        self.feed_author.grid(row=0, column=1, sticky="ew", pady=3)
        self.feed_author.set("Alex Morgan")

        tk.Label(form_body, text="Content", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="nw", padx=(0, 8), pady=(6, 3))
        txt_border = tk.Frame(form_body, bg="#FFFFFF", bd=0,
                              highlightthickness=1, highlightbackground=LI_INPUT_BORDER)
        txt_border.grid(row=1, column=1, sticky="ew", pady=3)
        self.feed_content = tk.Text(txt_border, width=20, height=3, wrap=tk.WORD, bg="#FFFFFF",
                                    fg=LI_TEXT_MAIN, font=("Segoe UI", 9),
                                    relief=tk.FLAT, bd=0, insertbackground=LI_BLUE)
        self.feed_content.pack(fill=tk.BOTH, expand=True, padx=7, pady=5)
        self.feed_content.insert("1.0", "Excited to share our breakthrough in distributed graphs!")
        self.feed_content.bind("<FocusIn>", lambda e: txt_border.config(highlightbackground=LI_BLUE))
        self.feed_content.bind("<FocusOut>", lambda e: txt_border.config(highlightbackground=LI_INPUT_BORDER))
        self.feed_content.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus(), "break")[1])

        tk.Label(form_body, text="Score", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", padx=(0, 8), pady=3)
        score_row = tk.Frame(form_body, bg=LI_CARD_BG)
        score_row.grid(row=2, column=1, sticky="ew", pady=3)
        self.feed_score = ttk.Spinbox(score_row, from_=50, to=2000, increment=25,
                                      width=10, font=("Segoe UI", 9))
        self.feed_score.pack(side=tk.LEFT)
        self.feed_score.set("880")
        tk.Label(score_row, text="Likes + Reposts", bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8)).pack(side=tk.LEFT, padx=8)

        btn_row = tk.Frame(form_body, bg=LI_CARD_BG)
        btn_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        btn_row.columnconfigure(0, weight=2)
        btn_row.columnconfigure(1, weight=1)
        ttk.Button(btn_row, text="Publish & Heapify-Up", style="Primary.TButton",
                   command=self.on_publish_post).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(btn_row, text="★ Viral Post", style="Accent.TButton",
                   command=self.on_random_post).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        # ---- Card 2: Served Top Post + Live Heap Queue ----
        _, serve_body, serve_slot = self._make_card_section(
            parent, "Served Top Post & Priority Queue", accent_color=LI_TEXT_MAIN, right_widget=True)

        self.feed_count_badge = tk.Label(
            serve_slot, text=f"{len(self.feed_engine.tree_nodes)} posts",
            bg="#F3E8FF", fg="#6B21A8", font=("Segoe UI", 8, "bold"), padx=7, pady=1)
        self.feed_count_badge.pack()

        top_banner = tk.Frame(serve_body, bg="#F0FDF4", bd=0,
                              highlightthickness=1, highlightbackground="#BBF7D0")
        top_banner.pack(fill=tk.X, pady=(0, 6))
        tk.Frame(top_banner, bg="#16A34A", width=4).pack(side=tk.LEFT, fill=tk.Y)
        top_inner = tk.Frame(top_banner, bg="#F0FDF4")
        top_inner.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=6)
        tk.Label(top_inner, text="CURRENT ROOT (PEEK MAX · O(1))", bg="#F0FDF4", fg="#166534",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.served_lbl = tk.Label(top_inner, text="", bg="#F0FDF4", fg=LI_TEXT_MAIN,
                                   font=("Segoe UI", 9), justify=tk.LEFT, anchor="w", wraplength=400)
        self.served_lbl.pack(fill=tk.X, anchor="w", pady=(2, 0))

        ttk.Button(serve_body, text="★ Extract Top Post (Pop Max)", style="Primary.TButton",
                   command=self.on_extract_top).pack(fill=tk.X, pady=(0, 6))

        tree_wrap = tk.Frame(serve_body, bg=LI_CARD_BG, bd=0,
                             highlightthickness=1, highlightbackground=LI_BORDER_SUBTLE)
        tree_wrap.pack(fill=tk.BOTH, expand=True)

        self.feed_tree = ttk.Treeview(
            tree_wrap, columns=("idx", "score", "author", "post"),
            show="headings", height=5, selectmode="browse")
        self.feed_tree.heading("idx", text="[i]")
        self.feed_tree.heading("score", text="Score")
        self.feed_tree.heading("author", text="Author")
        self.feed_tree.heading("post", text="Post Preview")
        self.feed_tree.column("idx", width=36, anchor="center", stretch=False)
        self.feed_tree.column("score", width=52, anchor="center", stretch=False)
        self.feed_tree.column("author", width=110, anchor="w", stretch=False)
        self.feed_tree.column("post", width=180, anchor="w", stretch=True)

        ft_sb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self.feed_tree.yview)
        self.feed_tree.configure(yscrollcommand=ft_sb.set)
        self.feed_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ft_sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.feed_tree.bind("<<TreeviewSelect>>", self._on_feed_tree_select)

        self._make_dsa_card(
            parent,
            "Max-Heap Priority Queue (Complete Binary Tree)",
            [
                "• Parent(i)=(i-1)//2  |  Left=2i+1  |  Right=2i+2",
                "• Heapify-Up: leaf bubbles up via O(log N) swaps",
                "• Heapify-Down: root sifts down to restore invariant",
            ],
            accent=COLOR_PURPLE,
        )

        self._refresh_top_post_card()

    def _on_feed_tree_select(self, event):
        sel = self.feed_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self.feed_engine.tree_nodes):
            p = self.feed_engine.tree_nodes[idx]
            self.served_lbl.config(
                text=f"[{idx}] {p.author}  ·  Score: {p.score}\n\"{p.content}\"")
            if self.current_tab == "feed" and self.active_animation is None:
                self.draw_heap_tree(highlight_idx=idx, highlight_color=COLOR_CYAN)

    def _refresh_top_post_card(self, popped=None):
        nodes = self.feed_engine.tree_nodes
        if hasattr(self, "feed_count_badge"):
            self.feed_count_badge.config(text=f"{len(nodes)} post{'s' if len(nodes) != 1 else ''}")
        if hasattr(self, "served_lbl"):
            root = nodes[0] if nodes else None
            if popped and root:
                self.served_lbl.config(
                    text=f"Popped: {popped.author} (Score {popped.score})\n"
                         f"New Root: {root.author} (Score {root.score}) — \"{root.content}\"")
            elif popped and not root:
                self.served_lbl.config(
                    text=f"Popped: {popped.author} (Score {popped.score})\nFeed queue is now empty.")
            elif root:
                self.served_lbl.config(
                    text=f"Root [0]: {root.author}  ·  Score: {root.score}\n\"{root.content}\"")
            else:
                self.served_lbl.config(text="Feed priority queue is empty.")
        if hasattr(self, "feed_tree"):
            for item in self.feed_tree.get_children():
                self.feed_tree.delete(item)
            for i, p in enumerate(nodes):
                snippet = p.content if len(p.content) <= 44 else p.content[:41] + "…"
                self.feed_tree.insert("", tk.END, iid=str(i),
                                      values=(f"[{i}]", p.score, p.author, snippet))

    # ---- Feed callbacks ------------------------------------------------------
    def on_publish_post(self):
        author  = self.feed_author.get().strip() or "Anonymous"
        content = self.feed_content.get("1.0", tk.END).strip() or "Update."
        try:
            score = int(self.feed_score.get())
        except ValueError:
            messagebox.showerror("Invalid", "Score must be an integer.")
            return
        self.cancel_active_animation()
        self._inc_ops()
        pre_nodes = list(self.feed_engine.tree_nodes)
        post, swaps = self.feed_engine.prepare_insert(author, content, score)
        for i, j in swaps:
            self.feed_engine.execute_single_swap(i, j)
        self._refresh_top_post_card()
        self._update_hud_metadata("feed")
        self.status_lbl.config(
            text=f"▸  New post at leaf (score={score}). Heapify-Up: {len(swaps)} swap(s)…")
        self.animate_heapify_up(post, swaps, pre_nodes + [post])

    def on_random_post(self):
        authors = ["Satya Nadella", "Sundar Pichai", "Sam Altman",
                   "Yann LeCun", "Demis Hassabis", "Mira Murati"]
        topics = [
            "Announcing our next-gen neural architecture for real-time reasoning!",
            "Honored to collaborate with our global distributed systems team.",
            "Scaling laws continue to unlock remarkable efficiency gains.",
            "Excited to open-source our high-throughput inference engine.",
        ]
        author = random.choice(authors)
        content = random.choice(topics)
        score = random.randint(850, 1350)
        self.cancel_active_animation()
        self._inc_ops()
        pre_nodes = list(self.feed_engine.tree_nodes)
        post, swaps = self.feed_engine.prepare_insert(author, content, score)
        for i, j in swaps:
            self.feed_engine.execute_single_swap(i, j)
        self._refresh_top_post_card()
        self._update_hud_metadata("feed")
        self.status_lbl.config(
            text=f"▸  Viral post by {author} (score={score})! Heapify-Up: {len(swaps)} swap(s)…")
        self.animate_heapify_up(post, swaps, pre_nodes + [post])

    def on_extract_top(self):
        self.cancel_active_animation()
        pre_nodes = list(self.feed_engine.tree_nodes)
        top, swaps = self.feed_engine.prepare_extract()
        if not top:
            messagebox.showinfo("Empty", "Feed priority queue is empty.")
            return
        for i, j in swaps:
            self.feed_engine.execute_single_swap(i, j)
        self._inc_ops()
        self._update_hud_metadata("feed")
        self._refresh_top_post_card(popped=top)
        self.status_lbl.config(
            text=f"▸  Extracted max: {top.author} (score={top.score}). Heapify-down: {len(swaps)} swap(s)…")
        self.animate_heapify_down(top, swaps, pre_nodes)

    # ---- Heap Drawing --------------------------------------------------------
    def _heap_positions(self, n, w, h, top_y=78, bottom_pad=116):
        if n == 0:
            return []
        d_max = math.floor(math.log2(n)) if n > 0 else 0
        avail_h = max(140, h - top_y - bottom_pad)
        v_gap = min(82, avail_h / max(1.0, d_max + 0.8))
        positions = []
        for i in range(n):
            depth = math.floor(math.log2(i + 1))
            level_idx = i - ((1 << depth) - 1)
            num_in_lvl = 1 << depth
            slot_w = (w - 36) / num_in_lvl
            x = 18 + (level_idx + 0.5) * slot_w
            y = top_y + depth * v_gap
            positions.append((x, y))
        return positions

    def draw_heap_tree(self, highlight_idx=None, highlight_color=COLOR_PURPLE,
                       swap_pair=None, t_anim=1.0, arc_dir=1,
                       comparison_pair=None, compare_prog=1.0, sibling_idx=None,
                       popped_post=None, popped_y_offset=0, popped_alpha=1.0,
                       node_scales=None, shockwaves=None, banner_text=None,
                       override_nodes=None, hidden_indices=None, flying_node=None):
        if self.current_tab != "feed":
            return
        self._begin_scene()

        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        nodes = override_nodes if override_nodes is not None else self.feed_engine.tree_nodes
        n = len(nodes)
        node_scales = node_scales or {}
        hidden_indices = hidden_indices or set()

        if n == 0 and not popped_post and not flying_node:
            self.canvas.create_text(w / 2, h / 2, text="[ Feed Priority Queue is Empty ]",
                                    fill=TEXT_DIM, font=("Segoe UI", 11))
            self._end_scene()
            return

        legend_items = [
            (COLOR_GREEN,  "Root (Max Score Post)"),
            (COLOR_YELLOW, "Heapify Swapping Nodes"),
            (COLOR_PURPLE, "Newly Inserted / Sifting"),
        ]
        legend_w, legend_h, _ = self._legend_dimensions(legend_items)

        top_y = 78
        bottom_pad = max(112, legend_h + 24)
        pos = self._heap_positions(n, w, h, top_y=top_y, bottom_pad=bottom_pad)

        d_max = math.floor(math.log2(n)) if n > 0 else 0
        max_lvl = 1 << d_max
        slot_w = (w - 36) / max(1, max_lvl)
        radius = min(24, max(12, int(slot_w * 0.34)))

        # Edges between parent and children
        for i in range(1, n):
            if i in hidden_indices or ((i - 1) // 2) in hidden_indices:
                continue
            parent = (i - 1) // 2
            px, py = pos[parent]
            cx, cy = pos[i]
            is_comp = comparison_pair and ((parent, i) == comparison_pair or (i, parent) == comparison_pair)
            is_sib = sibling_idx is not None and i == sibling_idx and comparison_pair and parent == comparison_pair[0]
            if is_comp:
                self.canvas.create_line(px, py, cx, cy, fill=COLOR_YELLOW, width=3.2)
            elif is_sib:
                self.canvas.create_line(px, py, cx, cy, fill=COLOR_CYAN, width=2.2, dash=(4, 3))
            else:
                self.canvas.create_line(px, py, cx, cy, fill="#334155", width=2)

        # Dissolving Popped Post (all colors fade cleanly to ENGINE_BG)
        if popped_post and pos:
            drift_x = min(96, w * 0.16) * (1.0 - popped_alpha)
            rx = max(radius + 18, pos[0][0] - drift_x)
            ry = max(56, pos[0][1] - popped_y_offset * 0.48)
            r_col = lerp_color(ENGINE_BG, COLOR_YELLOW, popped_alpha)
            f_col = lerp_color(ENGINE_BG, "#78350F", popped_alpha)
            t_col = lerp_color(ENGINE_BG, "#FFFFFF", popped_alpha)
            self._draw_glow(rx, ry, radius, COLOR_YELLOW, 3, alpha=popped_alpha)
            self.canvas.create_oval(rx - radius, ry - radius, rx + radius, ry + radius,
                                    fill=f_col, outline=r_col, width=3.0)
            self.canvas.create_text(rx, ry, text=str(popped_post.score), fill=t_col,
                                    font=("Consolas", 10, "bold"))
            self.canvas.create_text(rx, max(44, ry - radius - 10), text="★ POPPED",
                                    fill=r_col, font=("Consolas", 8, "bold"))
            self._draw_shockwaves({}, [((rx, ry), 1.0 - popped_alpha, COLOR_YELLOW)])

        # Comparison Beam + Traveling Spark Indicator
        if comparison_pair and len(pos) > max(comparison_pair):
            p1, p2 = pos[comparison_pair[0]], pos[comparison_pair[1]]
            if sibling_idx is not None and sibling_idx < len(pos):
                ps = pos[sibling_idx]
                self._draw_comet_beam(p1[0], p1[1], ps[0], ps[1], compare_prog, COLOR_CYAN, width=2.0, head_r=3.5)
            self._draw_comet_beam(p1[0], p1[1], p2[0], p2[1], compare_prog, COLOR_YELLOW, width=3.0, head_r=4.8)

        self._draw_shockwaves(pos, shockwaves)

        # Draw Tree Nodes
        for i, post in enumerate(nodes):
            if i in hidden_indices:
                continue
            x, y = pos[i]

            if swap_pair and (i == swap_pair[0] or i == swap_pair[1]):
                a_idx, b_idx = swap_pair
                ax, ay = pos[a_idx]
                bx, by = pos[b_idx]
                t = ease_in_out_cubic(t_anim)
                dx, dy = bx - ax, by - ay
                dist = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / dist, dx / dist
                arc_h = min(40, dist * 0.35) * math.sin(t * math.pi) * arc_dir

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
                    sub_arch = min(40, dist * 0.35) * math.sin(sub_t * math.pi) * arc_dir
                    if i == a_idx:
                        tx = lerp(ax, bx, sub_t) + nx * sub_arch
                        ty = lerp(ay, by, sub_t) + ny * sub_arch
                    else:
                        tx = lerp(bx, ax, sub_t) - nx * sub_arch
                        ty = lerp(by, ay, sub_t) - ny * sub_arch
                    fade = 0.65 - k * 0.18
                    tr_r = radius * (0.84 - k * 0.12)
                    tr_col = lerp_color(ENGINE_BG, COLOR_YELLOW, fade)
                    self.canvas.create_oval(tx - tr_r, ty - tr_r, tx + tr_r, ty + tr_r,
                                            fill="", outline=tr_col, width=1.4)

            sc = node_scales.get(i, 1.0)
            r = radius * sc
            is_swapping = swap_pair and (i in swap_pair)
            is_comp_node = comparison_pair and (i in comparison_pair)
            is_sib_node = sibling_idx is not None and i == sibling_idx

            if is_swapping or is_comp_node:
                self._draw_glow(x, y, r, COLOR_YELLOW, 3)
                fill, outline, ow = "#7C2D12", COLOR_YELLOW, 3.0
            elif is_sib_node:
                self._draw_glow(x, y, r, COLOR_CYAN, 2)
                fill, outline, ow = "#164E63", COLOR_CYAN, 2.4
            elif i == highlight_idx:
                self._draw_glow(x, y, r, highlight_color, 3)
                fill = "#3B0764" if highlight_color == COLOR_PURPLE else "#14532D"
                outline, ow = highlight_color, 3.0
            elif i == 0:
                self._draw_glow(x, y, r, COLOR_GREEN, 2)
                fill, outline, ow = "#1E293B", COLOR_GREEN, 2.5
            else:
                fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.8

            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    fill=fill, outline=outline, width=ow)
            if sc > 0.35:
                self.canvas.create_text(x, y, text=str(post.score), fill="#FFFFFF",
                                        font=("Consolas", max(8, int(10 * min(1.25, sc))), "bold"))

            # Array index micro-badge at top-left rim
            ix, iy = x - r * 0.72, y - r * 0.72
            self._create_rounded_rect(ix - 10, iy - 8, ix + 10, iy + 8, r=4,
                                      fill="#0F172A", outline=outline, width=1)
            self.canvas.create_text(ix, iy, text=str(i), fill=COLOR_CYAN,
                                    font=("Consolas", 7, "bold"))

            # Author label with dark pill backdrop
            first_name = post.author.split()[0]
            lbl_w = self._measure_text(first_name, "Segoe UI", 9, "bold") + 10
            ly = y + r + 13
            self._create_rounded_rect(x - lbl_w / 2, ly - 8, x + lbl_w / 2, ly + 8, r=4,
                                      fill=ENGINE_BG, outline="")
            self.canvas.create_text(x, ly, text=first_name, fill=TEXT_BRIGHT,
                                    font=("Segoe UI", 9, "bold"))

            p_idx = (i - 1) // 2 if i > 0 else None
            l_idx = 2 * i + 1 if 2 * i + 1 < n else None
            r_idx = 2 * i + 2 if 2 * i + 2 < n else None
            snippet = post.content if len(post.content) <= 58 else post.content[:55] + "…"
            self._add_hitbox(
                "circle", (x, y, r), "heap_node", (i, post),
                f"[{i}] {post.author}  ·  Score {post.score}",
                [f"\"{snippet}\"", f"Parent: {p_idx}  |  Left: {l_idx}  |  Right: {r_idx}"],
            )

        # Flying Last-Leaf-to-Root Node (Extract-Max completeness step)
        if flying_node and pos:
            f_post, from_idx, to_idx, f_t = flying_node
            if 0 <= from_idx < len(pos) and 0 <= to_idx < len(pos):
                fx1, fy1 = pos[from_idx]
                fx2, fy2 = pos[to_idx]
                et = ease_in_out_cubic(f_t)
                arc_x = math.sin(et * math.pi) * min(55, w * 0.10)
                fx = lerp(fx1, fx2, et) + arc_x
                fy = lerp(fy1, fy2, et)
                self._draw_comet_beam(fx1, fy1, fx, fy, 1.0, COLOR_PURPLE, width=2.4, head_r=4.0, trail_len=0.35)
                self._draw_glow(fx, fy, radius, COLOR_PURPLE, 3)
                self.canvas.create_oval(fx - radius, fy - radius, fx + radius, fy + radius,
                                        fill="#3B0764", outline=COLOR_PURPLE, width=3.0)
                self.canvas.create_text(fx, fy, text=str(f_post.score), fill="#FFFFFF",
                                        font=("Consolas", 10, "bold"))
                self._draw_floating_badge(fx, fy - radius - 14, f"[{from_idx}] -> [0]",
                                          bg_col="#3B0764", fg_col=COLOR_PURPLE, border_col=COLOR_PURPLE)

        # ---- Synchronized Heap Array Strip (Bottom-Left) ----
        strip_max_w = max(180, w - legend_w - 36)
        max_cells = min(n, max(1, int((strip_max_w - 30) // 42)))
        cell_w = min(58, max(34, int((strip_max_w - 34 - max(0, max_cells - 1) * 4) / max_cells)))
        cell_h = 36
        strip_y = h - cell_h - 14
        self.canvas.create_text(14, strip_y - 12, text="HEAP ARRAY BACKING (tree_nodes[])",
                                fill=TEXT_MUTED, font=("Consolas", 8, "bold"), anchor="w")
        for idx in range(max_cells):
            if idx in hidden_indices:
                continue
            post = nodes[idx]
            cx1 = 14 + idx * (cell_w + 4)
            cx2 = cx1 + cell_w
            is_sw = swap_pair and idx in swap_pair
            is_cp = comparison_pair and idx in comparison_pair
            is_hl = idx == highlight_idx
            c_out = COLOR_YELLOW if (is_sw or is_cp) else (highlight_color if is_hl else (COLOR_GREEN if idx == 0 else ENGINE_BORDER))
            c_bg = "#3B0764" if is_hl and highlight_color == COLOR_PURPLE else (
                "#7C2D12" if (is_sw or is_cp) else ("#14532D" if idx == 0 else ENGINE_CARD))
            self._create_rounded_rect(cx1, strip_y, cx2, strip_y + cell_h, r=5,
                                      fill=c_bg, outline=c_out, width=1.5)
            self.canvas.create_text((cx1 + cx2) / 2, strip_y + 11, text=f"[{idx}]",
                                    fill=COLOR_CYAN, font=("Consolas", 7, "bold"))
            self.canvas.create_text((cx1 + cx2) / 2, strip_y + 25, text=str(post.score),
                                    fill="#FFFFFF", font=("Consolas", 9, "bold"))
            self._add_hitbox(
                "rect", (cx1, strip_y, cx2, strip_y + cell_h), "heap_node", (idx, post),
                f"Array [{idx}] {post.author}  ·  Score {post.score}",
                [post.content[:58] + ("…" if len(post.content) > 58 else "")],
            )
        if n > max_cells:
            self.canvas.create_text(14 + max_cells * (cell_w + 4) + 4, strip_y + cell_h / 2,
                                    text=f"+{n - max_cells}", fill=TEXT_DIM,
                                    font=("Consolas", 8, "bold"), anchor="w")

        if banner_text:
            self._draw_floating_badge(w / 2, 24, banner_text, bg_col="#0F172A",
                                      fg_col=COLOR_CYAN, border_col=COLOR_PURPLE)

        self._draw_legend(legend_items)
        self._end_scene()

    # ---- Heap Animations (Orbital Arcs, Pop-in & Comparisons) ----------------
    def animate_heapify_up(self, post, swaps, initial_nodes=None):
        """Cinematic 3-phase heapify-up: leaf spawn, traveling compare spark, and arced swaps."""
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
            def fn(t):
                sc = max(0.05, ease_out_back(t))
                self.draw_heap_tree(
                    highlight_idx=leaf, highlight_color=COLOR_PURPLE,
                    node_scales={leaf: sc}, shockwaves=[(leaf, t, COLOR_PURPLE)],
                    override_nodes=nodes_seq[0],
                    banner_text=f"NEW POST: '{post.author.split()[0]}' (Score {post.score}) enters leaf [{leaf}]",
                )
            return (0.40, fn)

        stages.append(make_spawn())

        for si, (c_idx, p_idx) in enumerate(swaps):
            snap = nodes_seq[si]
            c_post, p_post = snap[c_idx], snap[p_idx]

            def make_cmp(sn=snap, ci=c_idx, pi=p_idx, cp=c_post, pp=p_post):
                def fn(t):
                    pulse = 1.0 + 0.08 * math.sin(t * math.pi * 2)
                    banner = f"COMPARE [{ci}] vs [{pi}]: {cp.score} > {pp.score}  ->  SWAP"
                    self.status_lbl.config(
                        text=f"▸  Invariant Check: Child ({cp.score}) > Parent ({pp.score}) → Heapify-Up Swap!")
                    self.draw_heap_tree(
                        comparison_pair=(ci, pi), compare_prog=ease_out_quart(t),
                        highlight_idx=ci, highlight_color=COLOR_YELLOW,
                        node_scales={ci: pulse, pi: pulse},
                        override_nodes=sn, banner_text=banner,
                    )
                return (0.34, fn)

            def make_swap(sn=snap, ci=c_idx, pi=p_idx):
                def fn(t):
                    banner = f"SWAPPING: Sifting node up [{ci}] -> [{pi}]"
                    self.draw_heap_tree(
                        swap_pair=(ci, pi), t_anim=t, arc_dir=1,
                        override_nodes=sn, banner_text=banner,
                    )
                return (0.42, fn)

            stages.append(make_cmp())
            stages.append(make_swap())

        def make_settle():
            settled_snap = nodes_seq[-1]
            def fn(t):
                sc = 1.0 + 0.24 * (1.0 - ease_out_bounce(t))
                self.status_lbl.config(text=f"▸  Heapify-Up settled at index [{final_idx}]. Max-heap invariant restored.")
                self.draw_heap_tree(
                    highlight_idx=final_idx, highlight_color=COLOR_GREEN,
                    node_scales={final_idx: sc},
                    shockwaves=[(final_idx, t, COLOR_GREEN)],
                    override_nodes=settled_snap,
                    banner_text=f"✓ MAX-HEAP INVARIANT RESTORED at index [{final_idx}]",
                )
            return (0.38, fn)

        stages.append(make_settle())
        self._run_anim_stages(
            "feed", stages,
            on_complete=lambda: (self._refresh_top_post_card(), self._start_feed_pulse()),
            finalize_fn=self._refresh_top_post_card,
        )

    def animate_heapify_down(self, popped, swaps, pre_nodes=None):
        """Cinematic heapify-down: root dissolves as last leaf arcs to root, 3-way compare, arced sift-downs."""
        if pre_nodes is None:
            pre_nodes = [popped] + list(self.feed_engine.tree_nodes)

        n_pre = len(pre_nodes)
        stages = []

        # Phase 1: Popped root fades/lifts while last leaf flies into vacant [0]
        def make_pop_and_fill():
            last_idx = n_pre - 1
            last_post = pre_nodes[last_idx] if n_pre > 1 else None
            def fn(t):
                y_off = ease_out_quart(t) * 34
                alpha = max(0.0, 1.0 - t)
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
                    popped_post=popped, popped_y_offset=y_off, popped_alpha=alpha,
                    override_nodes=pre_nodes,
                    hidden_indices=hidden, flying_node=flying,
                    banner_text=banner,
                )
            return (0.58, fn)

        stages.append(make_pop_and_fill())

        # Post-fill heap array before sift-down swaps
        if n_pre <= 1:
            self._run_anim_stages(
                "feed", stages,
                on_complete=lambda: (self._refresh_top_post_card(popped=popped), self.draw_heap_tree()),
                finalize_fn=lambda: self._refresh_top_post_card(popped=popped),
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
                def fn(t):
                    pulse = 1.0 + 0.08 * math.sin(t * math.pi * 2)
                    banner = f"SIFT-DOWN [{pi}] ({pp.score}) < Larger Child [{ci}] ({cp.score})  ->  SWAP"
                    self.status_lbl.config(
                        text=f"▸  Invariant Check: Parent ({pp.score}) < Child ({cp.score}) → Sifting Down!")
                    self.draw_heap_tree(
                        comparison_pair=(pi, ci), compare_prog=ease_out_quart(t),
                        sibling_idx=sb, highlight_idx=pi, highlight_color=COLOR_YELLOW,
                        node_scales={pi: pulse, ci: pulse},
                        override_nodes=sn, banner_text=banner,
                    )
                return (0.36, fn)

            def make_swap(sn=snap, pi=p_idx, ci=c_idx):
                def fn(t):
                    banner = f"SIFTING DOWN: Swapping [{pi}] -> [{ci}]"
                    self.draw_heap_tree(
                        swap_pair=(pi, ci), t_anim=t, arc_dir=-1,
                        override_nodes=sn, banner_text=banner,
                    )
                return (0.42, fn)

            stages.append(make_cmp())
            stages.append(make_swap())

        settled_idx = swaps[-1][1] if swaps else 0

        def make_settle():
            settled_snap = nodes_seq[-1]
            def fn(t):
                sc = 1.0 + 0.24 * (1.0 - ease_out_bounce(t))
                self.status_lbl.config(text="▸  Heapify-Down complete. New max root established.")
                self.draw_heap_tree(
                    highlight_idx=0, highlight_color=COLOR_GREEN,
                    node_scales={settled_idx: sc, 0: 1.0 + 0.14 * math.sin(t * math.pi)},
                    shockwaves=[(0, t, COLOR_GREEN), (settled_idx, t, COLOR_GREEN)],
                    override_nodes=settled_snap,
                    banner_text="✓ HEAP PROPERTY RESTORED: New Max Root Established",
                )
            return (0.38, fn)

        stages.append(make_settle())
        self._run_anim_stages(
            "feed", stages,
            on_complete=lambda: (self._refresh_top_post_card(popped=popped), self._start_feed_pulse()),
            finalize_fn=lambda: self._refresh_top_post_card(popped=popped),
        )

    def _start_feed_pulse(self):
        """Ambient breathing pulse on max root post."""
        self._stop_pulse()
        if self.current_tab != "feed":
            return

        last_now = time.perf_counter()
        elapsed = 0.0

        def pulse():
            nonlocal last_now, elapsed
            if self.current_tab != "feed" or not self.feed_engine.tree_nodes:
                return
            now = time.perf_counter()
            elapsed += max(0.0, now - last_now) * self.animation_speed
            last_now = now
            t_wave = (math.sin(elapsed * 3.0) + 1.0) / 2.0
            scales = {0: 1.0 + 0.09 * t_wave}
            self.draw_heap_tree(node_scales=scales)
            self.pulse_job = self.after(33, pulse)

        pulse()

    # ==========================================================================
    # 3. MESSAGING TAB — BUILD & LOGIC
    # ==========================================================================
    def _build_messaging_tab(self):
        parent = self._make_scrollable_tab(self.tab_messaging)

        hdr = tk.Frame(parent, bg=LI_BG)
        hdr.pack(fill=tk.X, padx=10, pady=(10, 6))
        tk.Label(hdr, text="Direct Messaging & FIFO Transmission",
                 bg=LI_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        msg_sub = tk.Label(hdr, text="Packets buffered in a double-ended queue (collections.deque).",
                           bg=LI_BG, fg=LI_TEXT_MUTED, font=("Segoe UI", 9),
                           justify=tk.LEFT, anchor="w")
        msg_sub.pack(fill=tk.X, anchor="w")
        self._wrap_labels.append(msg_sub)

        # ---- Card 1: Send Message ----
        _, send_body = self._make_card_section(parent, "Enqueue Direct Message", accent_color=LI_BLUE)
        send_body.columnconfigure(0, weight=0)
        send_body.columnconfigure(1, weight=1)

        tk.Label(send_body, text="Sender", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        partners = list(dict.fromkeys(
            self.graph_engine.get_users() + ["Google Recruiter", "Indrajit"]
        ))
        self.msg_partner = ttk.Combobox(send_body, values=partners, state="readonly",
                                        width=16, font=("Segoe UI", 9))
        self.msg_partner.grid(row=0, column=1, sticky="ew", pady=3)
        self.msg_partner.set("Satya Nadella" if "Satya Nadella" in partners else partners[0])

        tk.Label(send_body, text="Message", bg=LI_CARD_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="nw", padx=(0, 8), pady=(6, 3))
        msg_border = tk.Frame(send_body, bg="#FFFFFF", bd=0,
                              highlightthickness=1, highlightbackground=LI_INPUT_BORDER)
        msg_border.grid(row=1, column=1, sticky="ew", pady=3)
        self.msg_text = tk.Text(msg_border, width=20, height=2, wrap=tk.WORD, bg="#FFFFFF",
                                fg=LI_TEXT_MAIN, font=("Segoe UI", 9),
                                relief=tk.FLAT, bd=0, insertbackground=LI_BLUE)
        self.msg_text.pack(fill=tk.BOTH, expand=True, padx=7, pady=5)
        self.msg_text.insert("1.0", "Hi team, excited about the latest distributed AI integration!")
        self.msg_text.bind("<FocusIn>", lambda e: msg_border.config(highlightbackground=LI_BLUE))
        self.msg_text.bind("<FocusOut>", lambda e: msg_border.config(highlightbackground=LI_INPUT_BORDER))
        self.msg_text.bind("<Return>", self._on_msg_return)
        self.msg_text.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus(), "break")[1])

        btn_row = tk.Frame(send_body, bg=LI_CARD_BG)
        btn_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        btn_row.columnconfigure(0, weight=1, uniform="msgbtn")
        btn_row.columnconfigure(1, weight=1, uniform="msgbtn")
        ttk.Button(btn_row, text="Send (Enqueue Tail)", style="Primary.TButton",
                   command=self.on_send_msg).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(btn_row, text="Deliver Next (Dequeue)", style="Success.TButton",
                   command=self.on_dequeue_msg).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        # ---- Card 2: Delivered Conversation ----
        _, chat_body, chat_slot = self._make_card_section(
            parent, "Delivered Conversation (FIFO Processed)",
            accent_color=LI_TEXT_MAIN, right_widget=True)

        self.queue_lbl = tk.Label(
            chat_slot, text=f"{len(self.messaging_engine.queue)} pending",
            bg="#DCFCE7", fg="#166534", font=("Segoe UI", 8, "bold"), padx=7, pady=1)
        self.queue_lbl.pack()

        chat_wrap = tk.Frame(chat_body, bg=LI_SECTION_BG, bd=0,
                             highlightthickness=1, highlightbackground=LI_BORDER_SUBTLE)
        chat_wrap.pack(fill=tk.BOTH, expand=True)

        self.chat_list = tk.Text(
            chat_wrap, width=20, height=7, wrap=tk.WORD, bg=LI_SECTION_BG, fg=LI_TEXT_MAIN,
            font=("Segoe UI", 9), relief=tk.FLAT, bd=0, padx=10, pady=8,
            state=tk.DISABLED, cursor="arrow", spacing1=2, spacing3=5)
        self.chat_list.tag_configure("ts", font=("Consolas", 8), foreground="#64748B")
        self.chat_list.tag_configure("sender", font=("Segoe UI", 9, "bold"), foreground=LI_BLUE)
        self.chat_list.tag_configure("body", font=("Segoe UI", 9), foreground=LI_TEXT_MAIN)

        scroll = ttk.Scrollbar(chat_wrap, orient=tk.VERTICAL, command=self.chat_list.yview)
        self.chat_list.configure(yscrollcommand=scroll.set)
        self.chat_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._append_chat_entry("10:20:00", "Indrajit", "Initialized handshake with messaging server.")

        self._make_dsa_card(
            parent,
            "FIFO Queue (collections.deque — Doubly Linked List)",
            [
                "• Enqueue: deque.append(packet)  ->  strict O(1) tail push",
                "• Dequeue: deque.popleft()       ->  strict O(1) head pop",
                "• Guarantees in-order FIFO delivery across the pipeline",
            ],
            accent=LI_GREEN,
        )

    def _on_msg_return(self, event):
        if event.state & 0x0001:  # Shift+Return inserts newline
            return None
        self.on_send_msg()
        return "break"

    def _append_chat_entry(self, ts, sender, text):
        self.chat_list.configure(state=tk.NORMAL)
        self.chat_list.insert(tk.END, f"✓ [{ts}] ", ("ts",))
        self.chat_list.insert(tk.END, f"{sender}: ", ("sender",))
        self.chat_list.insert(tk.END, f"{text}\n", ("body",))
        self.chat_list.see(tk.END)
        self.chat_list.configure(state=tk.DISABLED)

    def _refresh_queue_badge(self):
        cnt = len(self.messaging_engine.queue)
        self.queue_lbl.config(
            text=f"{cnt} pending",
            bg="#DCFCE7" if cnt > 0 else "#F1F5F9",
            fg="#166534" if cnt > 0 else LI_TEXT_MUTED)

    # ---- Messaging callbacks -------------------------------------------------
    def on_send_msg(self):
        sender = self.msg_partner.get().strip() or "Member"
        text = self.msg_text.get("1.0", tk.END).strip()
        if not text:
            return
        self._inc_ops()
        msg = self.messaging_engine.enqueue(sender, text)
        self.msg_text.delete("1.0", tk.END)
        self._refresh_queue_badge()
        self._update_hud_metadata("messaging")
        self.status_lbl.config(text=f"▸  Enqueued Msg #{msg.msg_id} ({sender}) to tail. Sliding in…")
        self.animate_enqueue(msg)

    def on_dequeue_msg(self):
        popped = self.messaging_engine.dequeue()
        if not popped:
            messagebox.showinfo("Empty", "No messages in the FIFO pipeline.")
            return
        self._inc_ops()
        self._refresh_queue_badge()
        self._update_hud_metadata("messaging")
        self._append_chat_entry(popped.timestamp, popped.sender, popped.text)
        self.status_lbl.config(text=f"▸  Dequeued Msg #{popped.msg_id} ({popped.sender}) from head. Delivering…")
        self.animate_dequeue(popped)

    # ---- Messaging Shared Layout & Drawing -----------------------------------
    def _messaging_layout(self, w, h, n_items):
        """Single source of truth for messaging pipeline card dimensions and positions."""
        rail_x1 = 40
        rail_x2 = max(rail_x1 + 220, w - 40)
        avail_w = rail_x2 - rail_x1 - 24
        sp = max(34, min(46, int(w * 0.055)))

        target_slots = 4
        bw = max(114, min(164, int((avail_w - (target_slots - 1) * sp) / target_slots)))
        bh = min(124, max(106, int(h * 0.25)))
        max_vis = max(1, int((avail_w + sp) // (bw + sp)))
        if n_items > max_vis:
            max_vis = max(1, int((max(120, avail_w - 84) + sp) // (bw + sp)))
        # Anchor start_x consistently at left rail padding so dequeue never jumps start_x
        start_x = rail_x1 + bw / 2 + 12
        py = max(135, (h - 70) / 2)
        return rail_x1, rail_x2, py, bw, bh, sp, start_x, max_vis

    def draw_messaging_pipeline(self, incoming=None, in_x=None, in_scale=1.0, in_link_prog=1.0,
                                dequeued=None, out_off=0, out_scale=1.0, out_alpha=1.0,
                                sever_prog=None, queue_shift=0.0, shockwaves=None, floating_tag=None,
                                head_glow=False, new_tail_docked=False, chevron_phase=0.0):
        if self.current_tab != "messaging":
            return
        self._begin_scene()

        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        items = list(self.messaging_engine.queue)
        n = len(items)

        rail_x1, rail_x2, py, bw, bh, sp, sx, max_vis = self._messaging_layout(w, h, n)
        pipe_h = bh + 74
        pipe_top, pipe_bot = py - pipe_h / 2, py + pipe_h / 2

        # Outer guide rail glow + crisp rails
        self.canvas.create_line(rail_x1 - 4, pipe_top - 1, rail_x2 + 4, pipe_top - 1, fill="#0369A1", width=5)
        self.canvas.create_line(rail_x1 - 4, pipe_bot + 1, rail_x2 + 4, pipe_bot + 1, fill="#0369A1", width=5)
        self.canvas.create_line(rail_x1, pipe_top, rail_x2, pipe_top, fill="#38BDF8", width=2.5)
        self.canvas.create_line(rail_x1, pipe_bot, rail_x2, pipe_bot, fill="#38BDF8", width=2.5)

        # Directional markers
        self.canvas.create_text(rail_x1 + 4, pipe_top - 16, text="◀ DEQUEUE [HEAD / EXIT]",
                                fill=COLOR_GREEN, font=("Consolas", 9, "bold"), anchor="w")
        self.canvas.create_text(rail_x2 - 4, pipe_top - 16, text="[TAIL / ENQUEUE] ◀",
                                fill=COLOR_BLUE, font=("Consolas", 9, "bold"), anchor="e")

        # Animated conveyor chevrons moving continuously left along bottom rail
        step_x = 68
        shift_x = (chevron_phase * step_x) % step_x
        ax = rail_x1 + 28 + step_x - shift_x
        while ax < rail_x2 - 16:
            dist_norm = (ax - rail_x1) / max(1.0, rail_x2 - rail_x1)
            c_col = lerp_color("#172554", "#1D4ED8", 0.35 + 0.65 * math.sin(dist_norm * math.pi))
            self.canvas.create_text(ax, pipe_bot + 14, text="◀", fill=c_col,
                                    font=("Consolas", 10, "bold"))
            ax += step_x

        if n == 0 and not dequeued:
            self.canvas.create_text(w / 2, py, text="[ Pipeline Empty — Send a message to enqueue at Tail ]",
                                    fill=TEXT_DIM, font=("Segoe UI", 10))

        # Visible slice
        if n <= max_vis:
            vis_items = items
            hidden_cnt = 0
        else:
            vis_items = items[:max_vis]
            hidden_cnt = n - max_vis

        tail_idx = len(vis_items) - 1
        card_centers = []
        for i, msg in enumerate(vis_items):
            cx = sx + i * (bw + sp) + (queue_shift if dequeued else -queue_shift)
            cy = py
            card_scale = 1.0

            if incoming and msg.msg_id == incoming.msg_id and in_x is not None:
                cx = in_x
                card_scale = in_scale
                trail_fade = max(0.0, 1.0 - max(0.0, (in_link_prog - 0.35) / 0.65))
                trail_start = min(w + bw, cx + bw * 0.9)
                if trail_start > cx + 6 and trail_fade > 0.05:
                    t_col = lerp_color(ENGINE_BG, COLOR_CYAN, trail_fade)
                    self._draw_comet_beam(trail_start, py, cx + bw * 0.45, py, 1.0, t_col, width=2.4, head_r=3.5)

            is_head = (i == 0 and not dequeued)
            is_tail = (i == tail_idx and hidden_cnt == 0 and not dequeued)

            if is_head and head_glow:
                self._draw_glow(cx, cy, bh * 0.45, COLOR_GREEN, 3)
            if is_tail and new_tail_docked:
                self._draw_glow(cx, cy, bh * 0.45, COLOR_BLUE, 2)

            self._draw_msg_card(cx, cy, bw, bh, msg, highlighted=(is_head and head_glow), scale=card_scale)
            card_centers.append((cx, cy, msg))

            # Persistent HEAD / TAIL pointer badges neatly inside the top rail
            if is_head and is_tail:
                self._draw_floating_badge(cx, cy - bh / 2 - 16, "HEAD / TAIL",
                                          bg_col="#064E3B", fg_col=COLOR_GREEN, border_col=COLOR_BLUE)
            elif is_head:
                self._draw_floating_badge(cx, cy - bh / 2 - 16, "HEAD",
                                          bg_col="#064E3B", fg_col=COLOR_GREEN, border_col=COLOR_GREEN)
            elif is_tail:
                self._draw_floating_badge(cx, cy - bh / 2 - 16, "TAIL",
                                          bg_col="#0C4A6E", fg_col=COLOR_BLUE, border_col=COLOR_BLUE)

            # Doubly-Linked List Pointers (next / prev)
            if i > 0:
                prev_x = card_centers[i - 1][0]
                is_inc = bool(incoming and msg.msg_id == incoming.msg_id)
                link_p = in_link_prog if is_inc else 1.0
                if link_p > 0.05:
                    lx1 = prev_x + (bw * 0.5) + 3
                    lx2 = cx - (bw * 0.5) - 3
                    if lx2 - lx1 >= 10:
                        ex2 = lerp(lx1, lx2, link_p)
                        ex1 = lerp(lx2, lx1, link_p)
                        self.canvas.create_line(lx1, py - 5, ex2, py - 5,
                                                fill=COLOR_YELLOW, width=2, arrow=tk.LAST,
                                                arrowshape=(7, 9, 3))
                        self.canvas.create_line(lx2, py + 5, ex1, py + 5,
                                                fill=COLOR_CYAN, width=2, arrow=tk.LAST,
                                                arrowshape=(7, 9, 3))

        # Dequeued card at HEAD (Phase 1 lift/sever or Phase 2 slide-out & fade)
        if dequeued:
            dx = sx - out_off
            dy = py - 6.0 * out_alpha
            self._draw_glow(dx, dy, bh * 0.45, COLOR_GREEN, 3, alpha=out_alpha)
            self._draw_msg_card(dx, dy, bw, bh, dequeued, highlighted=True, scale=out_scale, alpha=out_alpha)
            if out_alpha > 0.25:
                b_fg = lerp_color(ENGINE_BG, COLOR_GREEN, out_alpha)
                b_bg = lerp_color(ENGINE_BG, "#166534", out_alpha)
                self._draw_floating_badge(dx, dy - (bh * out_scale) / 2 - 16,
                                          "HEAD -> POP" if head_glow else "POPPED O(1)",
                                          bg_col=b_bg, fg_col=b_fg, border_col=b_fg)
            # Severing DLL pointer between dequeued head and new head (vis_items[0])
            if sever_prog is not None and card_centers:
                nx = card_centers[0][0]
                lx1 = dx + (bw * out_scale * 0.5) + 3
                lx2 = nx - (bw * 0.5) - 3
                if lx2 - lx1 >= 10 and sever_prog < 0.95:
                    mx = (lx1 + lx2) / 2
                    scol = lerp_color(COLOR_YELLOW, COLOR_RED, min(1.0, sever_prog * 1.4))
                    scol = lerp_color(scol, ENGINE_BG, max(0.0, (sever_prog - 0.5) * 2.0))
                    cut = ease_out_quart(sever_prog)
                    self.canvas.create_line(lx1, py, lerp(mx, lx1, cut), py, fill=scol, width=2.4)
                    self.canvas.create_line(lx2, py, lerp(mx, lx2, cut), py, fill=scol, width=2.4)
                    self._draw_particle(mx, py, 3.6, COLOR_RED, halo=True, alpha=1.0 - sever_prog)

        if hidden_cnt > 0:
            last_cx = card_centers[-1][0] if card_centers else sx
            hx = min(rail_x2 - 40, last_cx + bw / 2 + 44)
            self._draw_floating_badge(hx, py, f"+{hidden_cnt} more",
                                      bg_col="#1E293B", fg_col=COLOR_BLUE, border_col=COLOR_BLUE)

        self._draw_shockwaves({}, shockwaves)

        if floating_tag:
            fx, fy, f_text, f_col = floating_tag
            self._draw_floating_badge(fx, fy, f_text, bg_col="#0F172A", fg_col=f_col, border_col=f_col)

        self._draw_legend([
            (COLOR_GREEN,  "Head (Oldest — First Out)"),
            (COLOR_BLUE,   "Tail (Newest — Enqueued)"),
            (COLOR_YELLOW, "Doubly-Linked Pointers (next / prev)"),
        ])
        self._end_scene()

    def _draw_msg_card(self, x, y, w, h, msg, highlighted=False, scale=1.0, alpha=1.0):
        cw, ch = w * scale, h * scale
        x1, y1, x2, y2 = x - cw / 2, y - ch / 2, x + cw / 2, y + ch / 2
        bc = lerp_color(ENGINE_BG, COLOR_YELLOW if highlighted else msg.color, alpha)
        fill_c = lerp_color(ENGINE_BG, ENGINE_CARD, alpha)
        hdr_c = lerp_color(ENGINE_BG, msg.color, alpha)
        hdr_h = 22 * scale

        self._create_rounded_rect(x1, y1, x2, y2, r=8, fill=fill_c, outline=bc, width=2.2)
        self._create_rounded_rect(x1 + 3, y1 + 3, x2 - 3, y1 + hdr_h, r=5, fill=hdr_c, outline="")

        id_fs = max(7, int(8 * scale))
        txt_w = lerp_color(ENGINE_BG, "#FFFFFF", alpha)
        txt_ts = lerp_color(ENGINE_BG, "#F8FAFC", alpha)
        txt_cyn = lerp_color(ENGINE_BG, COLOR_CYAN, alpha)
        txt_brt = lerp_color(ENGINE_BG, TEXT_BRIGHT, alpha)

        self.canvas.create_text(x1 + 8 * scale, y1 + hdr_h / 2 + 1, text=f"#{msg.msg_id}",
                                fill=txt_w, font=("Consolas", id_fs, "bold"), anchor="w")
        if scale >= 0.72:
            self.canvas.create_text(x2 - 8 * scale, y1 + hdr_h / 2 + 1, text=msg.timestamp,
                                    fill=txt_ts, font=("Consolas", 7), anchor="e")

        sender_txt = msg.sender if len(msg.sender) <= 18 else msg.sender[:16] + "…"
        self.canvas.create_text(x1 + 8 * scale, y1 + hdr_h + 12 * scale, text=sender_txt,
                                fill=txt_cyn, font=("Segoe UI", max(7, int(8 * scale)), "bold"), anchor="w")

        if scale >= 0.72:
            max_chars = 48
            short = msg.text if len(msg.text) <= max_chars else msg.text[:max_chars - 3] + "…"
            self.canvas.create_text(x1 + 8 * scale, y1 + hdr_h + 23 * scale, text=short,
                                    fill=txt_brt, font=("Segoe UI", 8),
                                    width=max(60, cw - 16 * scale), anchor="nw")

        if alpha > 0.35:
            self._add_hitbox(
                "rect", (x1, y1, x2, y2), "msg_card", msg,
                f"Packet #{msg.msg_id}  ·  {msg.sender}",
                [f"Time: {msg.timestamp}", f"\"{msg.text[:90]}\""],
            )

    # ---- Messaging Animations (Elastic Docking & Conveyor Slides) ------------
    def animate_enqueue(self, msg):
        """Cinematic enqueue: packet flies into pipeline with comet trail, spring dock & growing DLL link."""
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        items = list(self.messaging_engine.queue)
        _, _, py, bw, bh, sp, sx, max_vis = self._messaging_layout(w, h, len(items))
        tail = min(len(items) - 1, max_vis - 1)
        if len(items) > max_vis:
            self.cancel_active_animation()
            self.draw_messaging_pipeline(new_tail_docked=True)
            self.status_lbl.config(text=f"▸  Msg #{msg.msg_id} enqueued at tail slot {len(items) - 1} in O(1).")
            self._start_messaging_pulse()
            return

        target_x = sx + tail * (bw + sp)
        start_x = w + bw * 0.65

        def draw_fly(t):
            eased_t = ease_out_back(t)
            cx = lerp(start_x, target_x, eased_t)
            scale = 1.0 + 0.14 * math.sin(t * math.pi)
            link_p = ease_out_quart(max(0.0, (t - 0.56) / 0.44))
            waves = [((target_x, py), (t - 0.72) / 0.28, COLOR_BLUE)] if t > 0.72 else []
            tag = (target_x, py - bh / 2 - 50 - t * 8, f"-> ENQUEUED #{msg.msg_id} [TAIL O(1)]", COLOR_CYAN)
            chev = self._next_chevron_phase()
            self.draw_messaging_pipeline(
                incoming=msg, in_x=cx, in_scale=scale, in_link_prog=link_p,
                shockwaves=waves, floating_tag=tag if t > 0.18 else None,
                new_tail_docked=(t >= 0.95), chevron_phase=chev,
            )

        def done():
            chev = self._next_chevron_phase()
            self.draw_messaging_pipeline(new_tail_docked=True, chevron_phase=chev)
            self.status_lbl.config(text=f"▸  Msg #{msg.msg_id} docked at tail slot {tail}. O(1) append.")
            self._start_messaging_pulse()

        self._run_anim_stages(
            "messaging", [(0.52, draw_fly)],
            on_complete=done, finalize_fn=self.draw_messaging_pipeline,
        )

    def animate_dequeue(self, popped):
        """Cinematic dequeue: head lifts & severs link, glides out fading as queue shifts forward."""
        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        n = len(self.messaging_engine.queue)
        _, _, py, bw, bh, sp, sx, _ = self._messaging_layout(w, h, n + 1)
        total_shift = bw + sp

        def draw_p1(t):
            chev = self._next_chevron_phase()
            waves = [((sx, py), t, COLOR_GREEN)]
            tag = (sx, py - bh / 2 - 50, f"<- DEQUEUEING #{popped.msg_id} [HEAD O(1)]", COLOR_GREEN)
            self.draw_messaging_pipeline(
                dequeued=popped, out_off=0.0, sever_prog=t,
                queue_shift=total_shift, head_glow=True,
                shockwaves=waves, floating_tag=tag, chevron_phase=chev,
            )

        def draw_p2(t):
            chev = self._next_chevron_phase()
            eased_t = ease_in_out_cubic(t)
            eased_out = ease_out_quart(t)
            out_offset = (total_shift + 48) * eased_out
            out_scale = max(0.55, 1.0 - t * 0.42)
            out_alpha = max(0.0, 1.0 - max(0.0, (t - 0.18) / 0.82))
            shift = total_shift * (1.0 - eased_t)
            tag = (max(96, sx - out_offset * 0.25), py - bh / 2 - 50 - t * 8,
                   f"✓ DELIVERED #{popped.msg_id} -> CHAT", COLOR_GREEN)
            self.draw_messaging_pipeline(
                dequeued=popped, out_off=out_offset, out_scale=out_scale,
                out_alpha=out_alpha, queue_shift=shift,
                floating_tag=tag, chevron_phase=chev,
            )

        def done():
            chev = self._next_chevron_phase()
            self.draw_messaging_pipeline(chevron_phase=chev)
            self.status_lbl.config(text=f"▸  Msg #{popped.msg_id} delivered to chat. FIFO Head advanced in O(1).")
            self._start_messaging_pulse()

        self._run_anim_stages(
            "messaging", [(0.36, draw_p1), (0.52, draw_p2)],
            on_complete=done, finalize_fn=self.draw_messaging_pipeline,
        )

    def _start_messaging_pulse(self):
        """Smooth continuous conveyor chevron animation for messaging pipeline."""
        self._stop_pulse()
        if self.current_tab != "messaging":
            return

        self._chevron_last_t = time.perf_counter()

        def pulse():
            if self.current_tab != "messaging":
                return
            self.draw_messaging_pipeline(chevron_phase=self._next_chevron_phase())
            self.pulse_job = self.after(33, pulse)

        pulse()

    # ==========================================================================
    # 4. SEARCH TAB — BUILD & LOGIC (BOTTOM-UP TIDY TRIE VISUALIZATION)
    # ==========================================================================
    def _build_search_tab(self):
        parent = self._make_scrollable_tab(self.tab_search)

        hdr = tk.Frame(parent, bg=LI_BG)
        hdr.pack(fill=tk.X, padx=10, pady=(10, 6))
        tk.Label(hdr, text="Search Typeahead & Prefix Tree",
                 bg=LI_BG, fg=LI_TEXT_MAIN,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        srch_sub = tk.Label(hdr, text="Instant auto-complete powered by a Trie with O(L) traversal.",
                            bg=LI_BG, fg=LI_TEXT_MUTED, font=("Segoe UI", 9),
                            justify=tk.LEFT, anchor="w")
        srch_sub.pack(fill=tk.X, anchor="w")
        self._wrap_labels.append(srch_sub)

        # ---- Card 1: Search Bar & Quick Tests ----
        _, s_body = self._make_card_section(parent, "Type to Search LinkedIn", accent_color=LI_BLUE)

        sr = tk.Frame(s_body, bg=LI_CARD_BG)
        sr.pack(fill=tk.X, pady=(0, 6))

        mag_cv = tk.Canvas(sr, width=22, height=22, bg=LI_CARD_BG, highlightthickness=0)
        mag_cv.pack(side=tk.LEFT, padx=(0, 6))
        mag_cv.create_oval(3, 3, 14, 14, outline=LI_BLUE, width=2)
        mag_cv.create_line(13, 13, 19, 19, fill=LI_BLUE, width=2.2)

        se_frame, self.search_entry = self._make_entry(sr, width=22, font=("Segoe UI", 10))
        se_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._attach_placeholder(self.search_entry, "Search roles, skills, or people…")
        self.search_entry.bind("<KeyRelease>", self.on_search_key)
        self.search_entry.bind("<Down>", self._focus_first_suggestion)
        self.search_entry.bind("<Return>", self._accept_top_suggestion)

        ttk.Button(sr, text="Clear", style="Secondary.TButton",
                   command=self.on_clear_search).pack(side=tk.LEFT, padx=(6, 0))

        # Quick test chips across 2 rows (zero clipping)
        qt_wrap = tk.Frame(s_body, bg=LI_CARD_BG)
        qt_wrap.pack(fill=tk.X, pady=(0, 6))
        tk.Label(qt_wrap, text="Quick Tests:", bg=LI_CARD_BG, fg=LI_TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 2))
        qt_grid = tk.Frame(qt_wrap, bg=LI_CARD_BG)
        qt_grid.pack(fill=tk.X)
        presets = ["soft", "data", "prod", "py", "mach", "satya", "dev"]
        for i, s in enumerate(presets):
            r_idx, c_idx = divmod(i, 4)
            qt_grid.columnconfigure(c_idx, weight=1)
            ttk.Button(qt_grid, text=s, style="Chip.TButton",
                       command=lambda q=s: self._set_search(q)).grid(
                row=r_idx, column=c_idx, sticky="ew", padx=2, pady=2)

        # Add custom dictionary term
        add_row = tk.Frame(s_body, bg=LI_CARD_BG)
        add_row.pack(fill=tk.X)
        at_frame, self.add_term_entry = self._make_entry(add_row, width=18, font=("Segoe UI", 9))
        at_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self._attach_placeholder(self.add_term_entry, "Add custom term to Trie…")
        self.add_term_entry.bind("<Return>", lambda e: self.on_add_trie_term())
        ttk.Button(add_row, text="+ Insert Term", style="Success.TButton",
                   command=self.on_add_trie_term).pack(side=tk.LEFT)

        # ---- Card 2: Live Suggestions ----
        _, sugg_body, sugg_slot = self._make_card_section(
            parent, "Live Suggestions (Trie Matches)", accent_color=LI_TEXT_MAIN, right_widget=True)

        self.trie_count_badge = tk.Label(
            sugg_slot, text=f"{len(self.trie_engine.root.full_words)} matches",
            bg="#EFF6FF", fg=LI_BLUE, font=("Segoe UI", 8, "bold"), padx=7, pady=1)
        self.trie_count_badge.pack()

        sugg_wrap = tk.Frame(sugg_body, bg=LI_SECTION_BG, bd=0,
                             highlightthickness=1, highlightbackground=LI_BORDER_SUBTLE)
        sugg_wrap.pack(fill=tk.BOTH, expand=True)

        self.sugg_list = tk.Listbox(
            sugg_wrap, height=8, bg=LI_SECTION_BG, fg=LI_TEXT_MAIN,
            font=("Segoe UI", 9), relief=tk.FLAT, bd=0, highlightthickness=0,
            selectbackground=LI_LIGHT_BLUE, selectforeground=LI_DARK_BLUE,
            activestyle="none")
        self.sugg_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.sugg_list.bind("<ButtonRelease-1>", self.on_sugg_select)
        self.sugg_list.bind("<Return>", self.on_sugg_select)
        self.sugg_list.bind("<Up>", self._on_sugg_up)
        ss = ttk.Scrollbar(sugg_wrap, orient=tk.VERTICAL, command=self.sugg_list.yview)
        ss.pack(side=tk.RIGHT, fill=tk.Y)
        self.sugg_list.config(yscrollcommand=ss.set)

        self.trie_metrics = tk.Label(
            sugg_body, text="L=0  ·  Path: [ROOT]  ·  Ready",
            bg=LI_CARD_BG, fg=LI_BLUE, font=("Consolas", 8, "bold"),
            justify=tk.LEFT, anchor="w", wraplength=410)
        self.trie_metrics.pack(fill=tk.X, anchor="w", pady=(6, 0))

        self._make_dsa_card(
            parent,
            "Trie / Prefix Tree Traversal",
            [
                "• O(L) node lookups — independent of dictionary size N",
                "• Tidy bottom-up layout prevents sibling overlap at depth",
                "• Green outer rings mark complete indexed dictionary words",
            ],
            accent=LI_BLUE,
        )

        self._populate_suggestions("")

    def _populate_suggestions(self, query: str):
        traversed, suggestions, is_valid = self.trie_engine.search_prefix(query)
        self.sugg_list.delete(0, tk.END)
        if suggestions:
            for s in suggestions:
                self.sugg_list.insert(tk.END, f"  ▸  {s}")
        elif query.strip():
            self.sugg_list.insert(tk.END, f"  ✕  No dictionary match for '{query.strip()}'")

        if len(traversed) > 7:
            path_str = "'[ROOT]' → … → " + " → ".join(f"'{n.char}'" for n in traversed[-4:])
        else:
            path_str = " → ".join(f"'{n.char}'" for n in traversed)
        status = "✓ Valid" if is_valid else "✗ Miss"
        self.trie_metrics.config(
            text=f"L={len(query.strip())}  |  Path: {path_str}  |  {status}",
            fg=LI_BLUE if is_valid else "#DC2626")
        self.trie_count_badge.config(
            text=f"{len(suggestions)} match{'es' if len(suggestions) != 1 else ''}",
            bg="#DCFCE7" if (is_valid and suggestions) else "#FEE2E2",
            fg="#166534" if (is_valid and suggestions) else "#991B1B")
        return traversed, suggestions, is_valid

    # ---- Search callbacks ----------------------------------------------------
    def _set_search(self, q):
        self._placeholder_map[self.search_entry] = (self._placeholder_map[self.search_entry][0], False)
        self.search_entry.config(fg=LI_TEXT_MAIN)
        self.search_entry.delete(0, tk.END)
        self.search_entry.insert(0, q)
        self.on_search_key(None)

    def on_clear_search(self):
        self._clear_placeholder_entry(self.search_entry)
        self.on_search_key(None)

    def on_add_trie_term(self):
        term = self._get_entry_val(self.add_term_entry)
        if not term:
            return
        self.trie_engine.insert(term)
        self._inc_ops()
        self._clear_placeholder_entry(self.add_term_entry)
        self._update_hud_metadata("search")
        self._set_search(term)
        self.status_lbl.config(text=f"▸  Inserted '{term}' into Trie. Total nodes={self.trie_engine.total_nodes()}.")

    def _focus_first_suggestion(self, event):
        if self.sugg_list.size() > 0:
            self.sugg_list.focus_set()
            self.sugg_list.selection_clear(0, tk.END)
            self.sugg_list.selection_set(0)
            self.sugg_list.activate(0)
        return "break"

    def _accept_top_suggestion(self, event):
        q = self._get_entry_val(self.search_entry)
        _, suggestions, _ = self.trie_engine.search_prefix(q)
        if suggestions:
            self._set_search(suggestions[0])
        return "break"

    def on_search_key(self, event):
        if event is not None and event.keysym in {
            "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
            "Left", "Right", "Up", "Down", "Caps_Lock", "Tab", "Escape"
        }:
            return
        query = self._get_entry_val(self.search_entry)
        traversed, suggestions, is_valid = self._populate_suggestions(query)
        self.status_lbl.config(
            text=f"▸  Trie traversed {len(traversed)} node(s) in O(L). {len(suggestions)} suggestion(s).")
        self.animate_trie_search(query, traversed, is_valid, suggestions)

    def _on_sugg_up(self, event):
        sel = self.sugg_list.curselection()
        if not sel or sel[0] == 0:
            self.search_entry.focus_set()
            return "break"
        return None

    def on_sugg_select(self, event):
        sel = self.sugg_list.curselection()
        if sel:
            raw = self.sugg_list.get(sel[0])
            if raw.strip().startswith("✕"):
                return
            word = raw.replace("▸", "").strip()
            self._set_search(word)

    # ---- Trie Animations (Incremental Edge Laser & Tip Radiant Bursts) -------
    def animate_trie_search(self, query, traversed, is_valid, suggestions):
        """Incremental laser cascade down new Trie edges with arrival shockwave or miss shake."""
        self.last_trie_data = (query, traversed, is_valid, suggestions)
        prev = self._prev_trie_traversed
        self._prev_trie_traversed = list(traversed)

        if not query:
            self.cancel_active_animation()
            self._stop_pulse()
            self.draw_trie_tree(query="", traversed_nodes=[self.trie_engine.root], is_valid=True)
            return

        shared = 0
        while shared < len(prev) and shared < len(traversed) and prev[shared] is traversed[shared]:
            shared += 1
        start_idx = max(1, shared)
        tip_node = traversed[-1]
        n_hops = max(1, len(traversed) - start_idx)
        hop_dur = min(0.14, 0.42 / n_hops)
        stages = []

        for step_idx in range(start_idx, len(traversed)):
            p_node = traversed[step_idx - 1]
            c_node = traversed[step_idx]
            prefix_so_far = traversed[:step_idx]
            ch_lbl = "_" if c_node.char == " " else c_node.char.upper()

            def make_hop(pn=p_node, cn=c_node, pref_nodes=prefix_so_far, si=step_idx, ch=ch_lbl):
                def fn(t):
                    eased = ease_out_quart(t)
                    cur_nodes = pref_nodes + ([cn] if t >= 0.85 else [])
                    waves = [(cn, (t - 0.85) / 0.15, COLOR_CYAN)] if t >= 0.85 else []
                    banner = f"TRAVERSING TRIE: '{ch}'  (Depth {si}/{len(query)})"
                    self.draw_trie_tree(
                        query=query, traversed_nodes=cur_nodes,
                        is_valid=True, shockwaves=waves,
                        active_tip=cn if t >= 0.85 else pn,
                        active_edge_beam=(pn, cn, eased),
                        banner_tag=(banner, COLOR_CYAN),
                    )
                return (hop_dur, fn)

            stages.append(make_hop())

        def make_burst():
            def fn(t):
                if is_valid:
                    waves = [(tip_node, t, COLOR_YELLOW)]
                    sc = 1.0 + 0.28 * (1.0 - ease_out_bounce(t))
                    self.draw_trie_tree(
                        query=query, traversed_nodes=traversed,
                        is_valid=True, shockwaves=waves,
                        node_scales={tip_node: sc}, shimmer_children=True,
                        pulse_phase=1.0, active_tip=tip_node,
                        banner_tag=(f"✓ PREFIX MATCH: '{query}' -> {len(suggestions)} match(es) in O(L)", COLOR_YELLOW),
                    )
                else:
                    miss_idx = min(len(query) - 1, max(0, len(traversed) - 1))
                    miss_ch = query[miss_idx]
                    waves = [(tip_node, t, COLOR_RED)]
                    shake_x = math.sin(t * math.pi * 6.0) * 7.0 * (1.0 - t)
                    self.draw_trie_tree(
                        query=query, traversed_nodes=traversed,
                        is_valid=False, shockwaves=waves,
                        shake_offset=shake_x, active_tip=tip_node,
                        banner_tag=(f"✗ DEAD BRANCH: No edge for '{miss_ch}' in '{query}'", COLOR_RED),
                    )
            return (0.42, fn)

        stages.append(make_burst())
        self._run_anim_stages(
            "search", stages,
            on_complete=lambda: self._start_trie_pulse(query, traversed, is_valid),
            finalize_fn=lambda: self.draw_trie_tree(
                query=query, traversed_nodes=traversed, is_valid=is_valid,
                shimmer_children=is_valid, active_tip=tip_node,
            ),
        )

    def _start_trie_pulse(self, query, traversed, is_valid):
        """Ambient breathing pulse and candidate-branch shimmer for active Trie query path."""
        self._stop_pulse()
        if self.current_tab != "search" or not traversed:
            return

        last_now = time.perf_counter()
        elapsed = 0.0

        def pulse():
            nonlocal last_now, elapsed
            if self.current_tab != "search" or self.last_trie_data is None:
                return
            now = time.perf_counter()
            elapsed += max(0.0, now - last_now) * self.animation_speed
            last_now = now
            tip_node = traversed[-1]
            t_wave = (math.sin(elapsed * 3.4 + math.pi / 2) + 1.0) / 2.0
            scales = {tip_node: 1.0 + 0.11 * t_wave}
            self.draw_trie_tree(query=query, traversed_nodes=traversed,
                                is_valid=is_valid, node_scales=scales,
                                shimmer_children=is_valid, pulse_phase=t_wave,
                                active_tip=tip_node)
            self.pulse_job = self.after(33, pulse)

        pulse()

    # ---- Trie Drawing (BOTTOM-UP TIDY TREE LAYOUT — ZERO NODE OVERLAP) --------
    def draw_trie_tree(self, query="", traversed_nodes=None, is_valid=True,
                       shockwaves=None, node_scales=None, shake_offset=0,
                       shimmer_children=False, pulse_phase=1.0, active_tip=None,
                       active_edge_beam=None, banner_tag=None):
        if self.current_tab != "search":
            return
        self._begin_scene()

        w = self.canvas.winfo_width() or 600
        h = self.canvas.winfo_height() or 540
        node_scales = node_scales or {}

        if traversed_nodes is None:
            traversed_nodes, _, is_valid = self.trie_engine.search_prefix(query)

        traversed_set = set(traversed_nodes)
        tip_node = active_tip or (traversed_nodes[-1] if traversed_nodes else None)
        root = self.trie_engine.root

        legend_items = [
            (COLOR_YELLOW, "Active Traversal Tip"),
            (COLOR_BLUE,   "O(L) Traversed Path"),
            (COLOR_GREEN,  "Terminal Word / Candidate"),
            (COLOR_RED,    "Prefix Miss / Dead Branch"),
        ]
        _, legend_h, _ = self._legend_dimensions(legend_items)

        bottom_pad = legend_h + 36
        avail_h_prelim = max(180, h - 66 - bottom_pad)
        max_rows = max(4, min(7, int(avail_h_prelim // 52) + 1))

        # Sliding vertical window for deep queries
        active_depth = max(0, len(traversed_nodes) - 1)
        start_depth = 0
        if query and active_depth + 2 > max_rows:
            start_depth = min(active_depth, (active_depth + 2) - max_rows)

        top_y = 88 if start_depth > 0 else 66
        avail_h = max(160, h - top_y - bottom_pad)

        vis_root = traversed_nodes[start_depth] if start_depth < len(traversed_nodes) else root
        end_depth = start_depth + max_rows - 1

        # Build prefix lookup for click-to-search and focused visible child tree
        node_prefixes = {root: ""}
        vis_kids = {}
        collapsed_info = {}  # node -> hidden_child_count

        def build_vis(node, depth, prefix_str):
            node_prefixes[node] = prefix_str
            kids_keys = sorted(node.children.keys())
            if not kids_keys or depth >= end_depth:
                vis_kids[node] = []
                if kids_keys:
                    collapsed_info[node] = len(kids_keys)
                return

            # When idle (no query), show all root children and up to 2 levels cleanly
            if not query:
                if depth == 0:
                    chosen = kids_keys
                elif depth == 1:
                    chosen = kids_keys[:3]
                else:
                    chosen = []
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

        # Post-order: compute leaf-unit widths (single-child chains stay 1.0 -> zero exponential shrink)
        leaf_units = {}

        def compute_units(node):
            kids = vis_kids.get(node, [])
            if not kids:
                leaf_units[node] = 1.0
                return 1.0
            total = sum(compute_units(c) for c in kids)
            leaf_units[node] = max(1.0, total)
            return leaf_units[node]

        total_units = compute_units(vis_root)

        # Pre-order: assign guaranteed non-overlapping [x1, x2] spans
        coords = {}
        edges = []
        v_gap = min(74, avail_h / max(1, max_rows - 1))

        def assign_coords(node, x1, x2, rel_depth):
            cx = (x1 + x2) / 2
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

        margin_x = 24
        assign_coords(vis_root, margin_x, max(margin_x + 120, w - margin_x), 0)

        slot_px = (max(120, w - 2 * margin_x)) / max(1.0, total_units)
        base_radius = max(10, min(18, slot_px * 0.38))

        # Apply horizontal miss shake BEFORE shockwaves so ripples stay aligned
        if tip_node in coords and shake_offset != 0:
            tx, ty = coords[tip_node]
            coords[tip_node] = (tx + shake_offset, ty)

        # Top continuation indicator if sliding window shifted down (clear of y=24 banner)
        if start_depth > 0 and vis_root in coords:
            rx, _ = coords[vis_root]
            self._draw_floating_badge(rx, 50, f"↑ depth {start_depth}",
                                      bg_col="#0F172A", fg_col=COLOR_BLUE, border_col=ENGINE_BORDER)

        # Draw Edges
        cand_edge_col = lerp_color("#065F46", COLOR_GREEN, 0.35 + 0.65 * pulse_phase)
        for p_node, c_node in edges:
            if p_node in coords and c_node in coords:
                px, py = coords[p_node]
                cx, cy = coords[c_node]
                is_path = p_node in traversed_set and c_node in traversed_set
                is_candidate = shimmer_children and p_node == tip_node and c_node not in traversed_set

                if is_path:
                    self.canvas.create_line(px, py, cx, cy, fill=GLOW_YELLOW, width=5.5, capstyle=tk.ROUND)
                    self.canvas.create_line(px, py, cx, cy, fill=COLOR_YELLOW, width=3.0, capstyle=tk.ROUND)
                elif is_candidate:
                    self.canvas.create_line(px, py, cx, cy, fill=cand_edge_col, width=2.3, dash=(5, 3))
                else:
                    self.canvas.create_line(px, py, cx, cy, fill="#334155", width=1.5)

        # Active Edge Laser Comet during incremental traversal
        if active_edge_beam is not None:
            bp, bc, bprog = active_edge_beam
            if bp in coords and bc in coords:
                bx1, by1 = coords[bp]
                bx2, by2 = coords[bc]
                self._draw_comet_beam(bx1, by1, bx2, by2, bprog, COLOR_CYAN, width=3.2, head_r=4.8)

        self._draw_shockwaves(coords, shockwaves)

        # Draw Nodes
        cand_fill = lerp_color("#064E3B", "#047857", pulse_phase)
        for node, (x, y) in coords.items():
            sc = node_scales.get(node, 1.0)
            radius = base_radius * sc

            is_trav = node in traversed_set
            is_tip = (node == tip_node)
            is_candidate = shimmer_children and tip_node and node in tip_node.children.values() and not is_trav

            if is_tip:
                if is_valid:
                    self._draw_glow(x, y, radius, COLOR_YELLOW, 3)
                    fill, outline, ow = GLOW_YELLOW, COLOR_YELLOW, 3.2
                else:
                    self._draw_glow(x, y, radius, COLOR_RED, 3)
                    fill, outline, ow = "#7F1D1D", COLOR_RED, 3.2
            elif is_trav:
                self._draw_glow(x, y, radius, COLOR_BLUE, 2)
                fill, outline, ow = "#0C4A6E", COLOR_BLUE, 2.8
            elif is_candidate:
                radius *= (1.0 + 0.05 * pulse_phase)
                fill, outline, ow = cand_fill, cand_edge_col, 2.0
            else:
                fill, outline, ow = ENGINE_CARD, ENGINE_BORDER, 1.5

            # Outer terminal ring for complete words
            if node.is_terminal:
                self.canvas.create_oval(x - radius - 3.5, y - radius - 3.5,
                                        x + radius + 3.5, y + radius + 3.5,
                                        fill="", outline=COLOR_GREEN, width=1.6)

            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                    fill=fill, outline=outline, width=ow)

            if node is root:
                label = "ROOT"
                fs = max(7, int((8 if radius >= 15 else 7) * sc))
            elif node.char == " ":
                label = "_"
                fs = max(8, int(10 * sc))
            else:
                label = node.char.upper()
                fs = max(8, int((10 if radius >= 14 else 8) * sc))

            txt_col = TEXT_MUTED if (node.char == " " and not is_trav and not is_tip) else "#FFFFFF"
            self.canvas.create_text(x, y, text=label, fill=txt_col,
                                    font=("Consolas", fs, "bold"))

            if node in collapsed_info:
                more = collapsed_info[node]
                mx = x + radius + 9
                my = y + 5
                self._create_rounded_rect(mx - 10, my - 7, mx + 10, my + 7, r=4,
                                          fill=ENGINE_BG, outline=ENGINE_BORDER, width=1)
                self.canvas.create_text(mx, my, text=f"+{more}",
                                        fill=TEXT_DIM, font=("Consolas", 7, "bold"))

            pref = node_prefixes.get(node, "")
            sample_w = ", ".join(node.full_words[:3]) + ("…" if len(node.full_words) > 3 else "")
            term_line = "✓ Complete word endpoint" if node.is_terminal else f"Prefix '{pref or 'ROOT'}'"
            self._add_hitbox(
                "circle", (x, y, radius), "trie_node", pref,
                f"Trie Node '{label}'  ({len(node.full_words)} matches)",
                [term_line, f"Matches: {sample_w or 'None'}", "Click to filter by this prefix"],
            )

        # Top Status / Miss Banner (never collides with bottom-right legend)
        if banner_tag:
            b_text, b_col = banner_tag
            self._draw_floating_badge(w / 2, 24, b_text, bg_col="#0F172A", fg_col=b_col, border_col=b_col)
        elif query and not is_valid:
            self._draw_floating_badge(w / 2, 24, f"✗ Prefix '{query}' not found in Trie",
                                      bg_col="#450A0A", fg_col=COLOR_RED, border_col=COLOR_RED)

        self._draw_legend(legend_items)
        self._end_scene()


# ==============================================================================
# APPLICATION ENTRY POINT
# ==============================================================================
if __name__ == "__main__":
    app = LinkedInDSASimulator()
    app.mainloop()
