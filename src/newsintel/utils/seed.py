import random

import numpy as np


def set_seed(seed: int, deterministic: bool = False) -> None:
    if not 0 <= seed <= 2**32 - 1:
        raise ValueError("Seed outside NumPy supported range")
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch
    except ModuleNotFoundError as exc:
        if exc.name != "torch":
            raise
        return
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(deterministic)
    torch.backends.cudnn.deterministic = deterministic
    torch.backends.cudnn.benchmark = False
