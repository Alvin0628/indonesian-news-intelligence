import random

import numpy as np

from newsintel.utils.seed import set_seed


def test_repeatable_seed():
    set_seed(42)
    first = (random.random(), np.random.rand())
    set_seed(42)
    assert first == (random.random(), np.random.rand())
