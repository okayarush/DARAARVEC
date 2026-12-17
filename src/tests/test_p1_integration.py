import itertools

import numpy as np
import pytest


@pytest.mark.integration
def test_real_model_crosslingual_crack():
    from daraarvec.embed import embed_texts, model_info
    texts = ["deewar mein crack", "wall has a fracture", "দেয়ালে ফাটল", "peeling paint"]
    x = embed_texts(texts)
    assert x.shape[0] == 4
    c = x @ x.T
    print("\nmodel:", model_info())
    for i, j in itertools.combinations(range(4), 2):
        print(f"  cos({texts[i]!r}, {texts[j]!r}) = {c[i, j]:.4f}")
    crack_pairs = [c[i, j] for i, j in itertools.combinations(range(3), 2)]
    to_paint = [c[i, 3] for i in range(3)]
    assert min(crack_pairs) > max(to_paint), (crack_pairs, to_paint)
