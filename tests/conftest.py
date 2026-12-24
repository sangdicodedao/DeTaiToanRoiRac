"""Cấu hình chung: Hypothesis chạy với hạt giống cố định để mọi lần chạy cho cùng kết quả."""

from __future__ import annotations

import os

from hypothesis import HealthCheck, Phase, settings

# Khi đo độ phủ, hạt nhân chạy như Python thường nên chậm hơn nhiều: dùng ít ví dụ hơn.
JIT_ENABLED = os.environ.get("NUMBA_DISABLE_JIT", "0") == "0"

settings.register_profile(
    "visearch",
    max_examples=200 if JIT_ENABLED else 40,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
# Kiểm thử đột biến chỉ cần biết có trượt hay không, nên bỏ bước thu gọn phản ví dụ.
settings.register_profile(
    "mutation", settings.get_profile("visearch"), max_examples=100, phases=[Phase.explicit, Phase.generate]
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "visearch"))
