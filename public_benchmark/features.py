"""Build pairwise attribute differences and fit encoders on training data."""

from sklearn.feature_extraction import DictVectorizer


def differences(pair, fields):
    values = {}
    for field in fields:
        left, right = pair.left[field], pair.right[field]
        if left != right:
            values[f"{field}={left}"] = 1.0
            values[f"{field}={right}"] = -1.0
    return values


def fit_encoder(rows):
    encoder = DictVectorizer(sparse=False)
    return encoder, encoder.fit_transform(rows)


def encoded_fold(rows, labels, train, test):
    encoder, train_x = fit_encoder(rows[i] for i in train)
    test_x = encoder.transform(rows[i] for i in test)
    return train_x, labels[train], test_x
