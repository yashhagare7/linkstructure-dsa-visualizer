"""Automated unit and scene-rendering tests for LinkedIn DSA Simulator (Flet 240 FPS)."""

import time
import unittest
from unittest.mock import MagicMock

import flet as ft
import flet.canvas as cv

from dsa_engine import (
    FramePacer,
    GraphNetwork,
    MaxHeapFeed,
    MessagingQueue,
    SearchTrie,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_bounce,
    ease_out_quart,
    lerp_color,
    with_alpha,
)
from linkedin_simulator import LinkedInDSASimulatorApp, _resolve_assets_dir
from visualizer_canvas import VisualizerEngine


class TestGraphNetwork(unittest.TestCase):
    def test_default_initialization(self):
        g = GraphNetwork()
        self.assertGreaterEqual(len(g.get_users()), 8)
        self.assertGreaterEqual(g.edge_count(), 14)

    def test_add_and_remove_user(self):
        g = GraphNetwork()
        self.assertFalse(g.add_user("   "))
        self.assertTrue(g.add_user("Ada Lovelace", "Mathematician"))
        self.assertFalse(g.add_user("Ada Lovelace", "Duplicate"))
        g.add_connection("Ada Lovelace", "Satya Nadella")
        self.assertTrue(g.has_connection("Ada Lovelace", "Satya Nadella"))
        self.assertTrue(g.remove_user("Ada Lovelace"))
        self.assertFalse(g.has_connection("Satya Nadella", "Ada Lovelace"))
        self.assertFalse(g.remove_user("Ada Lovelace"))

    def test_add_and_remove_connection_symmetry(self):
        g = GraphNetwork()
        g.add_user("Alice")
        g.add_user("Bob")
        self.assertTrue(g.add_connection("Alice", "Bob"))
        self.assertFalse(g.add_connection("Alice", "Bob"))
        self.assertFalse(g.add_connection("Alice", "Alice"))
        self.assertTrue(g.has_connection("Bob", "Alice"))
        self.assertTrue(g.remove_connection("Alice", "Bob"))
        self.assertFalse(g.has_connection("Bob", "Alice"))

    def test_mutual_connections_set_intersection(self):
        g = GraphNetwork()
        self.assertEqual(
            g.get_mutual_connections("Satya Nadella", "Demis Hassabis"),
            {"Sundar Pichai", "Sam Altman"},
        )
        self.assertEqual(g.get_mutual_connections("Satya Nadella", "Unknown User"), set())


class TestMaxHeapFeed(unittest.TestCase):
    def _assert_heap_invariant(self, heap: MaxHeapFeed):
        nodes = heap.tree_nodes
        for i in range(len(nodes)):
            left, right = 2 * i + 1, 2 * i + 2
            if left < len(nodes):
                self.assertGreaterEqual(heap._priority_key(nodes[i]), heap._priority_key(nodes[left]))
            if right < len(nodes):
                self.assertGreaterEqual(heap._priority_key(nodes[i]), heap._priority_key(nodes[right]))

    def test_heap_invariant_on_initialization(self):
        h = MaxHeapFeed()
        self._assert_heap_invariant(h)
        max_score = max(p.score for p in h.tree_nodes)
        self.assertEqual(h.tree_nodes[0].score, max_score)

    def test_prepare_insert_and_equal_score_tie_breaking(self):
        h = MaxHeapFeed()
        first, swaps1 = h.prepare_insert("Author A", "First 1200", 1200)
        for i, j in swaps1:
            h.execute_single_swap(i, j)
        second, swaps2 = h.prepare_insert("Author B", "Second 1200", 1200)
        for i, j in swaps2:
            h.execute_single_swap(i, j)

        self._assert_heap_invariant(h)
        self.assertIs(h.tree_nodes[0], first)
        self.assertIs(h.pq[0][2], h.tree_nodes[0])

        popped1, swaps3 = h.prepare_extract()
        for i, j in swaps3:
            h.execute_single_swap(i, j)
        self.assertIs(popped1, first)
        self.assertIs(h.tree_nodes[0], second)
        self.assertIs(h.pq[0][2], h.tree_nodes[0])

    def test_prepare_extract_full_drain_and_empty(self):
        h = MaxHeapFeed()
        extracted_scores = []
        while h.tree_nodes:
            self.assertIs(h.pq[0][2], h.tree_nodes[0])
            popped, swaps = h.prepare_extract()
            for i, j in swaps:
                h.execute_single_swap(i, j)
            extracted_scores.append(popped.score)
            self._assert_heap_invariant(h)
        self.assertEqual(extracted_scores, sorted(extracted_scores, reverse=True))
        self.assertEqual(h.depth(), 0)
        self.assertEqual(h.prepare_extract(), (None, []))


class TestMessagingQueue(unittest.TestCase):
    def test_fifo_ordering_and_delivered_history(self):
        q = MessagingQueue()
        initial_count = len(q.queue)
        first = q.enqueue("Alice", "First")
        second = q.enqueue("Bob", "Second")
        drained = []
        while q.peek() is not None:
            drained.append(q.dequeue())
        self.assertEqual(len(drained), initial_count + 2)
        self.assertIs(drained[-2], first)
        self.assertIs(drained[-1], second)
        self.assertEqual(q.delivered_history, drained)
        self.assertIsNone(q.peek())
        self.assertIsNone(q.dequeue())


class TestSearchTrie(unittest.TestCase):
    def test_prefix_search_valid_and_space_preservation(self):
        t = SearchTrie()
        traversed, suggestions, is_valid = t.search_prefix("software ")
        self.assertTrue(is_valid)
        self.assertEqual(traversed[-1].char, " ")
        self.assertIn("software engineer", suggestions)

    def test_prefix_search_invalid_and_empty(self):
        t = SearchTrie()
        trav_empty, sugg_empty, valid_empty = t.search_prefix("")
        self.assertTrue(valid_empty)
        self.assertEqual(len(trav_empty), 1)
        self.assertGreater(len(sugg_empty), 10)

        _, suggestions, is_valid = t.search_prefix("zzzzz")
        self.assertFalse(is_valid)
        self.assertEqual(suggestions, [])

    def test_case_insensitivity_and_duplicate_insert(self):
        t = SearchTrie()
        nodes_before = t.total_nodes()
        t.insert("   ")
        t.insert("software engineer")
        self.assertEqual(t.total_nodes(), nodes_before)
        _, s1, v1 = t.search_prefix("DATA")
        _, s2, v2 = t.search_prefix("data")
        self.assertEqual((s1, v1), (s2, v2))

    def test_custom_insert_and_terminal_flag(self):
        t = SearchTrie()
        t.insert("quantum architect")
        traversed, suggestions, is_valid = t.search_prefix("quantum architect")
        self.assertTrue(is_valid)
        self.assertTrue(traversed[-1].is_terminal)
        self.assertIn("quantum architect", suggestions)


class TestPerformanceAndVisualizer(unittest.TestCase):
    def test_easing_and_color_utilities(self):
        for fn in (ease_in_out_cubic, ease_out_quart, ease_out_back, ease_out_bounce):
            self.assertAlmostEqual(fn(0.0), 0.0, places=4)
            self.assertAlmostEqual(fn(1.0), 1.0, places=4)
        self.assertEqual(lerp_color("#000000", "#FFFFFF", 0.0), "#000000")
        self.assertEqual(lerp_color("#000000", "#FFFFFF", 1.0), "#ffffff")
        self.assertTrue(with_alpha("#38BDF8", 0.5).startswith("#38BDF8,0.50"))

    def test_frame_pacer_240fps_and_clamping(self):
        pacer = FramePacer(target_fps=240)
        self.assertAlmostEqual(pacer.frame_dt, 1.0 / 240.0, places=6)
        work_start = time.perf_counter() - 0.0005
        pacer.mark_frame(work_start)
        pacer.mark_frame(work_start)
        fps, avg_ms = pacer.stats()
        self.assertGreater(fps, 0.0)
        self.assertLessEqual(fps, 240.0)
        self.assertGreaterEqual(avg_ms, 0.4)
        sleep_s = pacer.next_sleep_seconds()
        self.assertGreaterEqual(sleep_s, 0.0)
        self.assertLessEqual(sleep_s, 0.02)

        pacer.target_fps = 999
        self.assertEqual(pacer.target_fps, 240)
        pacer.target_fps = 5
        self.assertEqual(pacer.target_fps, 30)

    def test_visualizer_renders_all_four_scenes(self):
        mock_page = MagicMock()
        viz = VisualizerEngine(
            page=mock_page,
            graph_engine=GraphNetwork(),
            feed_engine=MaxHeapFeed(),
            messaging_engine=MessagingQueue(),
            trie_engine=SearchTrie(),
            on_status=lambda _s: None,
            on_fps_sample=lambda _f, _m: None,
            on_hitbox_click=lambda _k, _p, _s: None,
        )
        viz.base_canvas.update = MagicMock()
        viz.scene_canvas.update = MagicMock()

        viz.current_tab = "network"
        viz.draw_graph("Satya Nadella", "Demis Hassabis", {"Sundar Pichai"})
        self.assertGreater(len(viz.base_canvas.shapes), 10)
        self.assertTrue(any(isinstance(s, cv.Circle) for s in viz.scene_canvas.shapes))

        viz.current_tab = "feed"
        viz.draw_heap_tree(node_scales={0: 1.05})
        self.assertTrue(any(isinstance(s, cv.Line) for s in viz.base_canvas.shapes))
        self.assertLess(len(viz.scene_canvas.shapes), 15)

        viz.current_tab = "messaging"
        viz.draw_messaging_pipeline()
        self.assertTrue(any(isinstance(s, cv.Path) for s in viz.base_canvas.shapes))

        viz.current_tab = "search"
        viz.draw_trie_tree("soft", node_scales={viz.trie_engine.root: 1.05})
        self.assertGreater(len(viz.base_canvas.shapes), 10)
        self.assertLess(len(viz.scene_canvas.shapes), 15)

    def test_app_logo_assets_and_header_brand_mark(self):
        assets_dir = _resolve_assets_dir()
        self.assertTrue((assets_dir / "logo.png").is_file())
        self.assertTrue((assets_dir / "logo.ico").is_file())

        mock_page = MagicMock()
        app = LinkedInDSASimulatorApp(mock_page)
        self.assertEqual(mock_page.window.icon, str(assets_dir / "logo.ico"))
        brand_mark = app._build_brand_mark()
        self.assertIsInstance(brand_mark, ft.Container)
        self.assertIsInstance(brand_mark.content, ft.Image)
        self.assertEqual(brand_mark.content.src, "logo.png")


if __name__ == "__main__":
    unittest.main()
