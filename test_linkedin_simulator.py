"""Automated unit and scene-rendering tests for LinkedIn DSA Simulator (Flet 240 FPS)."""

import unittest
from unittest.mock import MagicMock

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
from visualizer_canvas import VisualizerEngine


class TestGraphNetwork(unittest.TestCase):
    def test_default_initialization(self):
        g = GraphNetwork()
        self.assertGreaterEqual(len(g.get_users()), 8)
        self.assertGreaterEqual(g.edge_count(), 14)

    def test_add_and_remove_user(self):
        g = GraphNetwork()
        self.assertTrue(g.add_user("Ada Lovelace", "Mathematician"))
        self.assertFalse(g.add_user("Ada Lovelace", "Duplicate"))
        g.add_connection("Ada Lovelace", "Satya Nadella")
        self.assertTrue(g.has_connection("Ada Lovelace", "Satya Nadella"))
        self.assertTrue(g.remove_user("Ada Lovelace"))
        self.assertFalse(g.has_connection("Satya Nadella", "Ada Lovelace"))
        self.assertFalse(g.remove_user("Ada Lovelace"))

    def test_add_and_remove_connection(self):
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
        expected = g.adj["Satya Nadella"] & g.adj["Demis Hassabis"]
        self.assertEqual(g.get_mutual_connections("Satya Nadella", "Demis Hassabis"), expected)
        self.assertEqual(g.get_mutual_connections("Satya Nadella", "Unknown User"), set())


class TestMaxHeapFeed(unittest.TestCase):
    def _assert_heap_invariant(self, heap: MaxHeapFeed):
        nodes = heap.tree_nodes
        for i in range(len(nodes)):
            left, right = 2 * i + 1, 2 * i + 2
            if left < len(nodes):
                self.assertGreaterEqual(nodes[i].score, nodes[left].score)
            if right < len(nodes):
                self.assertGreaterEqual(nodes[i].score, nodes[right].score)

    def test_heap_invariant_on_initialization(self):
        h = MaxHeapFeed()
        self._assert_heap_invariant(h)
        max_score = max(p.score for p in h.tree_nodes)
        self.assertEqual(h.tree_nodes[0].score, max_score)

    def test_prepare_insert_heapify_up(self):
        h = MaxHeapFeed()
        post, swaps = h.prepare_insert("Tester", "Top viral post", 9999)
        for i, j in swaps:
            h.execute_single_swap(i, j)
        self._assert_heap_invariant(h)
        self.assertIs(h.tree_nodes[0], post)

    def test_prepare_extract_heapify_down(self):
        h = MaxHeapFeed()
        expected_top = h.tree_nodes[0]
        popped, swaps = h.prepare_extract()
        for i, j in swaps:
            h.execute_single_swap(i, j)
        self.assertIs(popped, expected_top)
        self._assert_heap_invariant(h)

    def test_depth_calculation(self):
        h = MaxHeapFeed()
        self.assertEqual(h.depth(), 3)
        while h.tree_nodes:
            _, swaps = h.prepare_extract()
            for i, j in swaps:
                h.execute_single_swap(i, j)
        self.assertEqual(h.depth(), 0)


class TestMessagingQueue(unittest.TestCase):
    def test_fifo_ordering(self):
        q = MessagingQueue()
        first = q.enqueue("Alice", "First")
        second = q.enqueue("Bob", "Second")
        while q.peek() is not first:
            q.dequeue()
        self.assertIs(q.dequeue(), first)
        self.assertIs(q.dequeue(), second)
        self.assertIsNone(q.dequeue())

    def test_peek(self):
        q = MessagingQueue()
        head = q.peek()
        self.assertIsNotNone(head)
        self.assertIs(q.dequeue(), head)


class TestSearchTrie(unittest.TestCase):
    def test_prefix_search_valid(self):
        t = SearchTrie()
        traversed, suggestions, is_valid = t.search_prefix("soft")
        self.assertTrue(is_valid)
        self.assertEqual(len(traversed), 5)
        self.assertTrue(any("software engineer" in s for s in suggestions))

    def test_prefix_search_invalid(self):
        t = SearchTrie()
        _, suggestions, is_valid = t.search_prefix("zzzzz")
        self.assertFalse(is_valid)
        self.assertEqual(suggestions, [])

    def test_case_insensitivity(self):
        t = SearchTrie()
        _, s1, v1 = t.search_prefix("DATA")
        _, s2, v2 = t.search_prefix("data")
        self.assertEqual((s1, v1), (s2, v2))

    def test_custom_insert_and_retrieval(self):
        t = SearchTrie()
        t.insert("quantum architect")
        _, suggestions, is_valid = t.search_prefix("quantum")
        self.assertTrue(is_valid)
        self.assertIn("quantum architect", suggestions)


class TestPerformanceAndVisualizer(unittest.TestCase):
    def test_easing_and_color_utilities(self):
        for fn in (ease_in_out_cubic, ease_out_quart, ease_out_back, ease_out_bounce):
            self.assertAlmostEqual(fn(0.0), 0.0, places=4)
            self.assertAlmostEqual(fn(1.0), 1.0, places=4)
        self.assertEqual(lerp_color("#000000", "#FFFFFF", 0.0), "#000000")
        self.assertEqual(lerp_color("#000000", "#FFFFFF", 1.0), "#ffffff")
        self.assertEqual(with_alpha("#38BDF8", 0.5), "#38BDF8,0.502")

    def test_frame_pacer_240fps_budget(self):
        pacer = FramePacer(target_fps=240)
        self.assertAlmostEqual(pacer.frame_dt, 1.0 / 240.0, places=6)
        pacer.mark_frame()
        sleep_s = pacer.next_sleep_seconds()
        self.assertGreaterEqual(sleep_s, 0.0)
        self.assertLessEqual(sleep_s, 0.02)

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
        viz.scene_canvas.update = MagicMock()

        viz.current_tab = "network"
        viz.draw_graph("Satya Nadella", "Demis Hassabis", {"Sundar Pichai"})
        self.assertTrue(any(isinstance(s, cv.Circle) for s in viz.scene_canvas.shapes))

        viz.current_tab = "feed"
        viz.draw_heap_tree()
        self.assertTrue(any(isinstance(s, cv.Rect) for s in viz.scene_canvas.shapes))

        viz.current_tab = "messaging"
        viz.draw_messaging_pipeline()
        self.assertTrue(any(isinstance(s, cv.Path) for s in viz.scene_canvas.shapes))

        viz.current_tab = "search"
        viz.draw_trie_tree("soft")
        self.assertTrue(any(isinstance(s, cv.Text) for s in viz.scene_canvas.shapes))


if __name__ == "__main__":
    unittest.main()
