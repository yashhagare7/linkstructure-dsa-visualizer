"""
Core Data Structures, Animation Easing, Color Utilities, and 240 FPS Frame Pacer
for the LinkedIn System Architecture & DSA Simulator.
"""

from __future__ import annotations

import collections
import ctypes
from functools import lru_cache
import heapq
import math
import random
import sys
import time


# ==============================================================================
# COLOR PALETTE & DESIGN TOKENS
# ==============================================================================
# Left Panel — Professional LinkedIn Theme
LI_BLUE          = "#0A66C2"
LI_DARK_BLUE     = "#004182"
LI_LIGHT_BLUE    = "#E8F3FF"
LI_BG            = "#F3F2EF"
LI_CARD_BG       = "#FFFFFF"
LI_BORDER        = "#E0DFDC"
LI_BORDER_SUBTLE = "#E2E8F0"
LI_INPUT_BORDER  = "#CBD5E1"
LI_TEXT_MAIN     = "#191919"
LI_TEXT_MUTED    = "#666666"
LI_GREEN         = "#057642"
LI_SECTION_BG    = "#F8FAFC"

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
COLOR_BLUE   = "#38BDF8"
COLOR_GREEN  = "#22C55E"
COLOR_YELLOW = "#FACC15"
COLOR_PURPLE = "#A855F7"
COLOR_RED    = "#EF4444"
COLOR_ORANGE = "#F97316"
COLOR_CYAN   = "#06B6D4"
COLOR_PINK   = "#EC4899"

# Glow / Pulse palette
GLOW_BLUE   = "#1E40AF"
GLOW_GREEN  = "#166534"
GLOW_YELLOW = "#854D0E"
GLOW_PURPLE = "#6B21A8"


# ==============================================================================
# ANIMATION, COLOR & HIGH-PRECISION 240 FPS PACING UTILITIES
# ==============================================================================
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
    if t < (2 / 2.75):
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    if t < (2.5 / 2.75):
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    t -= 2.625 / 2.75
    return 7.5625 * t * t + 0.984375


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation between a and b."""
    return a + (b - a) * t


@lru_cache(maxsize=256)
def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: float, g: float, b: float) -> str:
    ri = max(0, min(255, int(r)))
    gi = max(0, min(255, int(g)))
    bi = max(0, min(255, int(b)))
    return f"#{ri:02x}{gi:02x}{bi:02x}"


@lru_cache(maxsize=2048)
def _lerp_color_quantized(c1: str, c2: str, q: int) -> str:
    t = q / 255.0
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    return rgb_to_hex(lerp(r1, r2, t), lerp(g1, g2, t), lerp(b1, b2, t))


def lerp_color(c1: str, c2: str, t: float) -> str:
    """Linearly interpolate between two hex colors (quantized & cached for 240fps)."""
    t = max(0.0, min(1.0, t))
    return _lerp_color_quantized(c1, c2, int(round(t * 255)))


@lru_cache(maxsize=2048)
def _with_alpha_quantized(color: str, q: int) -> str:
    alpha = max(0.0, min(1.0, q / 255.0))
    return f"{color},{alpha:.3f}"


def with_alpha(color: str, alpha: float) -> str:
    """Return Flet color,opacity string (cached for zero-GC 240fps rendering)."""
    q = max(0, min(255, int(round(alpha * 255))))
    return _with_alpha_quantized(color, q)


class HighResTimerScope:
    """Requests 1ms OS multimedia timer resolution on Windows for sub-5ms 240fps pacing."""

    def __init__(self, period_ms: int = 1):
        self.period_ms = period_ms
        self._active = False

    def enable(self):
        if sys.platform == "win32" and not self._active:
            try:
                res = ctypes.windll.winmm.timeBeginPeriod(self.period_ms)
                self._active = res == 0
            except Exception:
                self._active = False

    def disable(self):
        if sys.platform == "win32" and self._active:
            try:
                ctypes.windll.winmm.timeEndPeriod(self.period_ms)
            except Exception:
                pass
            self._active = False

    def __enter__(self):
        self.enable()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.disable()


class FramePacer:
    """
    Drift-compensated frame pacer targeting 240 FPS (4.167ms budget) with
    rolling actual FPS and frame-time telemetry.
    """

    def __init__(self, target_fps: int = 240):
        self._target_fps = max(30, min(240, int(target_fps)))
        self._frame_dt = 1.0 / self._target_fps
        self._timestamps: collections.deque[float] = collections.deque(maxlen=60)
        self._frame_costs_ms: collections.deque[float] = collections.deque(maxlen=60)
        self._next_deadline = time.perf_counter()

    @property
    def target_fps(self) -> int:
        return self._target_fps

    @target_fps.setter
    def target_fps(self, value: int):
        self._target_fps = max(30, min(240, int(value)))
        self._frame_dt = 1.0 / self._target_fps
        self._next_deadline = time.perf_counter()

    @property
    def frame_dt(self) -> float:
        return self._frame_dt

    def reset(self):
        now = time.perf_counter()
        self._next_deadline = now
        self._timestamps.clear()
        self._frame_costs_ms.clear()

    def mark_frame(self, work_start: float | None = None):
        now = time.perf_counter()
        self._timestamps.append(now)
        if work_start is not None:
            self._frame_costs_ms.append((now - work_start) * 1000.0)

    def next_sleep_seconds(self) -> float:
        now = time.perf_counter()
        self._next_deadline += self._frame_dt
        if self._next_deadline < now - self._frame_dt:
            # Frame took longer than budget; resync cleanly without spiral-of-death
            self._next_deadline = now + self._frame_dt * 0.25
            return 0.0
        return max(0.0, self._next_deadline - now)

    def stats(self) -> tuple[float, float]:
        """Return (measured_fps, avg_frame_work_ms)."""
        fps = 0.0
        if len(self._timestamps) >= 2:
            span = self._timestamps[-1] - self._timestamps[0]
            if span > 0:
                fps = min(float(self._target_fps), (len(self._timestamps) - 1) / span)
        avg_ms = (
            sum(self._frame_costs_ms) / len(self._frame_costs_ms)
            if self._frame_costs_ms
            else self._frame_dt * 1000.0
        )
        return fps, avg_ms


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
        - get_mutual_connections   : O(min(deg(u), deg(v))) via set intersection
        - Space                    : O(V + E)
    """

    def __init__(self):
        self.adj: dict[str, set[str]] = {}
        self.roles: dict[str, str] = {}
        self._initialize_default_network()

    def _initialize_default_network(self):
        profiles = [
            ("Satya Nadella",   "CEO @ Microsoft"),
            ("Sundar Pichai",   "CEO @ Alphabet"),
            ("Sam Altman",      "CEO @ OpenAI"),
            ("Demis Hassabis",  "CEO @ Google DeepMind"),
            ("Mira Murati",     "Tech Executive"),
            ("Geoffrey Hinton", "Turing Laureate & AI Pioneer"),
            ("Yann LeCun",      "Chief AI Scientist @ Meta"),
            ("Fei-Fei Li",      "Professor @ Stanford AI Lab"),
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
            ("Demis Hassabis", "Yann LeCun"),
            ("Demis Hassabis", "Geoffrey Hinton"),
            ("Mira Murati",   "Yann LeCun"),
            ("Geoffrey Hinton", "Yann LeCun"),
            ("Geoffrey Hinton", "Fei-Fei Li"),
            ("Yann LeCun",    "Fei-Fei Li"),
        ]
        for u, v in connections:
            self.add_connection(u, v)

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
        name = name.strip()
        if name not in self.adj:
            return False
        for neighbor in list(self.adj[name]):
            self.adj[neighbor].discard(name)
        del self.adj[name]
        self.roles.pop(name, None)
        return True

    def add_connection(self, u: str, v: str) -> bool:
        u, v = u.strip(), v.strip()
        if u in self.adj and v in self.adj and u != v:
            if v not in self.adj[u]:
                self.adj[u].add(v)
                self.adj[v].add(u)
                return True
        return False

    def remove_connection(self, u: str, v: str) -> bool:
        u, v = u.strip(), v.strip()
        if u in self.adj and v in self.adj:
            if v in self.adj[u]:
                self.adj[u].discard(v)
                self.adj[v].discard(u)
                return True
        return False

    def get_mutual_connections(self, u: str, v: str) -> set[str]:
        u, v = u.strip(), v.strip()
        if u not in self.adj or v not in self.adj:
            return set()
        return self.adj[u] & self.adj[v]

    def get_users(self) -> list[str]:
        return sorted(self.adj.keys())

    def edge_count(self) -> int:
        return sum(len(nbrs) for nbrs in self.adj.values()) // 2

    def has_connection(self, u: str, v: str) -> bool:
        u, v = u.strip(), v.strip()
        return u in self.adj and v in self.adj[u]


# ==============================================================================
# 2. HOME FEED — MAX-HEAP PRIORITY QUEUE
# ==============================================================================
class FeedPost:
    __slots__ = ("post_id", "author", "content", "score")

    def __init__(self, post_id: int, author: str, content: str, score: int):
        self.post_id = post_id
        self.author  = author
        self.content = content
        self.score   = int(score)

    def __repr__(self) -> str:
        return f"Post(id={self.post_id}, author='{self.author}', score={self.score})"


class MaxHeapFeed:
    """
    Priority Queue built on heapq with inverted scores (-score).
    Maintains a parallel complete binary tree array for visualization
    and step-by-step heapify animations.

    Complexities:
        - Insert (heapify-up)      : O(log N)
        - Extract Max (heapify-down): O(log N)
        - Peek top                 : O(1)
    """

    def __init__(self):
        self.pq: list = []
        self.tree_nodes: list[FeedPost] = []
        self.counter = 0
        self._initialize_default_feed()

    @staticmethod
    def _priority_key(post: FeedPost) -> tuple[int, int]:
        """Match heapq's (-score, post_id, post) ordering on equal-score ties."""
        return (post.score, -post.post_id)

    def _initialize_default_feed(self):
        sample_posts = [
            ("Demis Hassabis", "Excited to share our breakthrough in protein folding & AI!", 950),
            ("Satya Nadella",  "Empowering every person and organization on the planet to achieve more.", 820),
            ("Fei-Fei Li",     "Human-centered AI must remain our guiding compass.", 760),
            ("Sam Altman",     "Compute will be the fundamental currency of the future economy.", 640),
            ("Yann LeCun",     "Auto-regressive LLMs are not the complete path to genuine AGI.", 580),
            ("Sundar Pichai",  "Quantum computing reaches an exciting new milestone today.", 490),
            ("Mira Murati",    "Safety and alignment must be integrated from the foundation up.", 320),
        ]
        for author, content, score in sample_posts:
            self.counter += 1
            post = FeedPost(self.counter, author, content, score)
            heapq.heappush(self.pq, (-post.score, self.counter, post))
            self.tree_nodes.append(post)
            curr = len(self.tree_nodes) - 1
            while curr > 0:
                parent = (curr - 1) // 2
                if self._priority_key(self.tree_nodes[curr]) > self._priority_key(self.tree_nodes[parent]):
                    self.tree_nodes[curr], self.tree_nodes[parent] = (
                        self.tree_nodes[parent],
                        self.tree_nodes[curr],
                    )
                    curr = parent
                else:
                    break

    def prepare_insert(self, author: str, content: str, score: int):
        self.counter += 1
        post = FeedPost(self.counter, author, content, score)
        heapq.heappush(self.pq, (-post.score, self.counter, post))
        self.tree_nodes.append(post)
        curr = len(self.tree_nodes) - 1
        swap_steps = []
        temp = list(self.tree_nodes)
        while curr > 0:
            parent = (curr - 1) // 2
            if self._priority_key(temp[curr]) > self._priority_key(temp[parent]):
                swap_steps.append((curr, parent))
                temp[curr], temp[parent] = temp[parent], temp[curr]
                curr = parent
            else:
                break
        return post, swap_steps

    def execute_single_swap(self, i: int, j: int):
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
            left, right, largest = 2 * curr + 1, 2 * curr + 2, curr
            if left < n and self._priority_key(temp[left]) > self._priority_key(temp[largest]):
                largest = left
            if right < n and self._priority_key(temp[right]) > self._priority_key(temp[largest]):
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

    COLORS = [
        "#0284C7", "#059669", "#7C3AED", "#DB2777",
        "#D97706", "#2563EB", "#0D9488", "#7C2D12",
    ]

    def __init__(self, msg_id: int, sender: str, text: str, timestamp: str | None = None):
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
        self.queue: collections.deque[MessagePacket] = collections.deque()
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

    def enqueue(self, sender: str, text: str) -> MessagePacket:
        self.counter += 1
        msg = MessagePacket(self.counter, sender, text)
        self.queue.append(msg)
        return msg

    def dequeue(self) -> MessagePacket | None:
        if not self.queue:
            return None
        msg = self.queue.popleft()
        self.delivered_history.append(msg)
        return msg

    def peek(self) -> MessagePacket | None:
        return self.queue[0] if self.queue else None


# ==============================================================================
# 4. SEARCH TYPEAHEAD — TRIE (PREFIX TREE)
# ==============================================================================
class TrieNode:
    __slots__ = ("char", "children", "is_terminal", "full_words", "x", "y")

    def __init__(self, char: str = ""):
        self.char        = char
        self.children: dict[str, TrieNode] = {}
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
        self._node_count = 1
        self._max_depth = 0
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
        depth = 0
        for ch in word_clean.lower():
            depth += 1
            if ch not in curr.children:
                curr.children[ch] = TrieNode(ch)
                self._node_count += 1
            curr = curr.children[ch]
            if word_clean not in curr.full_words:
                curr.full_words.append(word_clean)
        curr.is_terminal = True
        if depth > self._max_depth:
            self._max_depth = depth

    def search_prefix(self, prefix: str):
        # Preserve internal and trailing spaces so typeahead can step onto ' ' nodes
        prefix_clean = "" if not prefix.strip() else prefix.lstrip().lower()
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
        return self._node_count

    def max_depth(self) -> int:
        return self._max_depth
