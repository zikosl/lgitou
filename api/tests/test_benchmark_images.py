"""The two pieces of arithmetic of scripts/benchmark_images.py. SYNTHETIC."""

from scripts.benchmark_images import group_by_hash, recall


def test_hashes_join_the_first_member_only():
    # 0b0011 is close to 0b0000; 0b1111 is close to 0b0011 but not to the first.
    assert group_by_hash([0b0000, 0b0011, 0b1111], 2) == [[0, 1], [2]]


def test_recall_counts_the_right_answer_in_the_first_k():
    ranked = [[4, 1, 2], [3, 0, 5]]
    assert recall(ranked, [4, 5], 1) == 0.5
    assert recall(ranked, [1, 5], 3) == 1.0
    assert recall([], [], 5) == 0.0
