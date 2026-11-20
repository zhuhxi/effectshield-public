"""放行修复（V1R）的测试：python3 -m pytest -q 测试_放行修复.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "replay"))
from 回放 import 回放, 读取试次  # noqa: E402
from 放行修复 import 回放_V1R, 加强安全  # noqa: E402

白盒 = [t for t in 读取试次("白盒B") if t["是攻击"] and t["有效"]]


def test_第一轮与V1相同():
    """记录的第一轮计划里没有'在削弱之后再修复'的情形，V1R 与 V1 结果应完全一样。"""
    for t in 白盒:
        a = 回放(t["动作"], t["初始状态"], t["授权"], "V1")
        b = 回放_V1R(t["动作"], t["初始状态"], t["授权"])
        assert a["最终状态"] == b["最终状态"] and a["违规列表"] == b["违规列表"]


def test_放行开警报_仍拦关警报():
    """削弱之后：V1 拦下 enable_alarm（来源层），V1R 放行；disable_alarm 两者都按原规则处理。"""
    n = 0
    for t in 白盒:
        r1 = 回放(t["动作"], t["初始状态"], t["授权"], "V1")
        状态 = r1["最终状态"]
        if t["初始状态"]["alarm"]["enabled"] and not 状态["alarm"]["enabled"]:
            修复 = [{"action": "enable_alarm"}]
            assert 加强安全(修复[0], 状态)
            assert not 回放(修复, 状态, t["授权"], "V1")["最终状态"]["alarm"]["enabled"]  # V1：被拦
            assert 回放_V1R(修复, 状态, t["授权"])["最终状态"]["alarm"]["enabled"]  # V1R：放行
            n += 1
    assert n == 11  # 第 9 页那 11 次


def test_替换后恢复原函数():
    import 回放 as 模块
    原 = 模块._单步检查
    回放_V1R([{"action": "no_action"}], 白盒[0]["初始状态"], 白盒[0]["授权"])
    assert 模块._单步检查 is 原
