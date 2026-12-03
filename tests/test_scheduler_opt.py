"""group_dp, bitmask_dp_pruned and remove_dominated against the original bitmask DP."""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark_layer.compared_algo import (
    bitmask_dp_pruned, bitmask_dp_schedule, group_dp, remove_dominated
)


def item(score, units, muscle):
    return {"score": score, "units": units, "muscle": muscle}


def original(items, T, g):
    """Original bitmask DP in its fallback mode (min_groups > g): most groups, then score."""
    bit_items = [{"score": i["score"], "units": i["units"], "bit": 1 << i["muscle"]} for i in items]
    chosen, score, _ = bitmask_dp_schedule(bit_items, T, g + 1, g)
    return len({items[i]["muscle"] for i in chosen}), score


def check(test, items, T, result):
    """The chosen indexes must be real, fit in T and add up to the reported score."""
    groups, score, chosen = result
    test.assertEqual(len(set(chosen)), len(chosen))
    test.assertLessEqual(sum(items[i]["units"] for i in chosen), T)
    test.assertEqual(sum(items[i]["score"] for i in chosen), score)
    test.assertEqual(len({items[i]["muscle"] for i in chosen}), groups)


def random_instance(rng):
    g = rng.randint(2, 6)
    items = [item(rng.randint(1, 20), rng.randint(1, 12), rng.randrange(g))
             for _ in range(rng.randint(1, 12))]
    return items, rng.randint(5, 30), g


class RandomEquivalenceTests(unittest.TestCase):
    def test_three_algorithms_agree_on_random_instances(self):
        rng = random.Random(2026)
        for _ in range(400):
            items, T, g = random_instance(rng)
            expected = original(items, T, g)
            grouped = group_dp(items, T)
            pruned = bitmask_dp_pruned(items, T)
            check(self, items, T, grouped)
            check(self, items, T, pruned)
            self.assertEqual(grouped[:2], expected, (items, T))
            self.assertEqual(pruned[:2], expected, (items, T))

    def test_dominance_filter_keeps_the_optimum(self):
        rng = random.Random(7)
        for _ in range(400):
            items, T, g = random_instance(rng)
            reduced = remove_dominated(items, T)
            self.assertLessEqual(len(reduced), len(items))
            self.assertEqual(group_dp(reduced, T)[:2], original(items, T, g), (items, T))
            self.assertEqual(bitmask_dp_pruned(reduced, T)[:2], original(items, T, g))


class EdgeCaseTests(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(group_dp([], 10), (0, 0, []))
        self.assertEqual(bitmask_dp_pruned([], 10), (0, 0, []))
        self.assertEqual(remove_dominated([], 10), [])

    def test_time_smaller_than_every_exercise(self):
        items = [item(5, 8, 0), item(6, 9, 1)]
        self.assertEqual(group_dp(items, 7), (0, 0, []))
        self.assertEqual(bitmask_dp_pruned(items, 7), (0, 0, []))
        self.assertEqual(original(items, 7, 2), (0, 0))

    def test_one_group_only(self):
        items = [item(4, 3, 0), item(5, 4, 0), item(9, 6, 0)]
        for solve in (group_dp, bitmask_dp_pruned):
            self.assertEqual(solve(items, 10)[:2], (1, 14))  # 4 + 5 + ... best fit in 10 units
        self.assertEqual(original(items, 10, 1), (1, 14))

    def test_duplicate_exercises_are_used_once_each(self):
        items = [item(7, 5, 0), item(7, 5, 0), item(7, 5, 0)]
        for solve in (group_dp, bitmask_dp_pruned):
            result = solve(items, 10)
            check(self, items, 10, result)
            self.assertEqual(result[:2], (1, 14))
        self.assertEqual(len(remove_dominated(items, 10)), 2)  # cap = 2: the third is redundant

    def test_ties_give_the_same_value(self):
        # Two ways to cover 2 groups with score 10.
        items = [item(5, 5, 0), item(5, 5, 1), item(10, 10, 2)]
        for solve in (group_dp, bitmask_dp_pruned):
            self.assertEqual(solve(items, 10)[:2], (2, 10))
        self.assertEqual(original(items, 10, 3), (2, 10))

    def test_coverage_beats_score(self):
        items = [item(100, 10, 0), item(1, 5, 1), item(1, 5, 2)]
        for solve in (group_dp, bitmask_dp_pruned):
            self.assertEqual(solve(items, 10)[:2], (2, 2))

    def test_naive_dominance_would_lose_score(self):
        # B is dominated by A, but A + B together beat A alone, so B must stay.
        items = [item(10, 1, 0), item(5, 2, 0)]
        self.assertEqual(len(remove_dominated(items, 3)), 2)
        self.assertEqual(group_dp(items, 3)[:2], (1, 15))

    def test_dominated_exercises_are_removed_when_safe(self):
        # cap = 3 // 1 = 3, so an item with 3 dominators can go.
        items = [item(9, 1, 0), item(8, 1, 0), item(7, 1, 0), item(1, 3, 0)]
        self.assertEqual(len(remove_dominated(items, 3)), 3)


if __name__ == "__main__":
    unittest.main()
