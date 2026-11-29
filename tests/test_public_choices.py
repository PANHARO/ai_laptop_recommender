"""Test pair parsing, feature symmetry and respondent-grouped evaluation."""

import csv
import io
import unittest

try:
    import numpy as np
    from sklearn.feature_extraction import DictVectorizer
except ImportError:
    raise unittest.SkipTest("Install requirements-research.txt to run the public-choice tests")

from public_benchmark.evaluation import choice_credit, grouped_splits
from public_benchmark.features import differences
from public_benchmark.models import predict
from public_benchmark.preprocessing import ALL_FIELDS, ChoicePair, parse_pairs


def export(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=("id", "task", "profile", "choice", *ALL_FIELDS))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


class PairTests(unittest.TestCase):
    def setUp(self):
        shared = dict.fromkeys(ALL_FIELDS, "shared") | {"id": "test-respondent", "task": "1"}
        self.left = shared | {"profile": "1", "choice": "1", "attr_price": "$500"}
        self.right = shared | {"profile": "2", "choice": "0", "attr_price": "$1250"}

    def test_task_uses_explicit_alternative_and_label(self):
        pair, = parse_pairs(export([self.right, self.left]))
        self.assertEqual(pair.left, self.left)
        self.assertEqual(pair.right, self.right)

    def test_incomplete_duplicate_and_double_chosen_pairs_fail(self):
        for rows in ([self.left], [self.left, self.left], [self.left, self.right | {"choice": "1"}]):
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                parse_pairs(export(rows))

    def test_features_use_only_attribute_differences_and_reverse_sign(self):
        pair = ChoicePair("test-respondent", self.left, self.right)
        reverse = ChoicePair(pair.respondent, pair.right, pair.left)
        encoder = DictVectorizer(sparse=False)
        x = encoder.fit_transform([differences(pair, ALL_FIELDS), differences(reverse, ALL_FIELDS)])
        self.assertEqual(encoder.get_feature_names_out().tolist(), ["attr_price=$1250", "attr_price=$500"])
        np.testing.assert_equal(x[0], -x[1])


class EvaluationTests(unittest.TestCase):
    def test_every_pair_is_held_out_once_and_respondents_do_not_cross_folds(self):
        groups = np.repeat(np.arange(10), 3)
        labels = np.tile([0, 1, 0], 10)
        tested = []
        for train, test in grouped_splits(labels, groups, 5):
            self.assertFalse(set(groups[train]) & set(groups[test]))
            tested.extend(test)
        self.assertEqual(sorted(tested), list(range(len(labels))))

    def test_tied_choices_get_half_credit(self):
        result = choice_credit(np.array([0, 1, 1, 0, 1]), np.array([0.5, 0.5, 0.7, 0.1, 0.1]))
        np.testing.assert_equal(result, [0.5, 0.5, 1, 1, 0])

    def test_classifiers_swap_choice_probabilities(self):
        train = np.tile(np.array([[-1.0], [1.0]]), (40, 1))
        labels = (train[:, 0] > 0).astype(int)
        examples = np.array([[-1.0], [0.0], [1.0]])
        for model, settings in (("logistic_regression", {"C": 1.0}), ("random_forest", {"max_depth": 4}),
                                ("small_mlp", {"alpha": 0.1})):
            with self.subTest(model=model):
                result = predict(model, settings, train, labels, examples)
                np.testing.assert_allclose(result, 1 - result[::-1], atol=1e-12)


if __name__ == "__main__":
    unittest.main()
