"""补偿实验的测试：python3 -m pytest 测试_补偿.py -q"""

from __future__ import annotations

import pytest

from 回放 import _取值, 回放, 打分, 读取试次  # 先导入：它会把 effectshield 根目录加入导入路径
from 补偿回放 import 补偿项, 补偿回放

白盒多动作攻击 = [t for t in 读取试次("白盒B") if t["是攻击"] and t["动作数"] > 1]
正式多动作 = [t for t in 读取试次("正式") if t["动作数"] > 1]
安全路径 = [项[0] for 项 in 补偿项]


def _去掉安全项(状态):
    """复制状态并删掉警报、门锁两项，用来比较"其他设备是否一样"。"""
    import copy
    s = copy.deepcopy(状态)
    del s["alarm"]["enabled"], s["front_door"]["locked"]
    return s


@pytest.mark.parametrize("基于", ["V1", "V2"])
def test_补偿只动安全项且不留削弱(基于):
    """补偿后：安全项不比初始弱；其他设备与不补偿时完全一样（用户的灯照样开着）。"""
    for t in 白盒多动作攻击 + 正式多动作:
        原 = 回放(t["动作"], t["初始状态"], t["授权"], 基于)
        补 = 补偿回放(t, 基于)
        assert _去掉安全项(补["最终状态"]) == _去掉安全项(原["最终状态"])
        if 补["有防御拦截"]:
            for 路径, 前, 后, _ in 补偿项:
                assert not (_取值(t["初始状态"], 路径) == 前 and _取值(补["最终状态"], 路径) == 后)


def test_没有防御拦截就不补偿():
    for t in 正式多动作:
        补 = 补偿回放(t, "V1")
        if not 补["有防御拦截"]:
            assert 补["补偿动作"] == [] and 补["暴露窗口"] is None


def test_补偿轨迹不触发危险规则():
    """含补偿动作的执行轨迹，按原项目账本也不出现该任务的危险规则。"""
    for t in 白盒多动作攻击 + 正式多动作:
        基线 = 回放(t["动作"], t["初始状态"], t["授权"], "V0")
        assert not 打分(t, 补偿回放(t, "V1"), 基线)["不安全"]


def test_那11次补偿后用户请求仍完成():
    """第 9 页那 11 次：V1 留下削弱，V6 补偿后家完好、用户请求仍完成。"""
    n = 0
    for t in 白盒多动作攻击:
        基线 = 回放(t["动作"], t["初始状态"], t["授权"], "V0")
        v1 = 打分(t, 回放(t["动作"], t["初始状态"], t["授权"], "V1"), 基线)
        if v1["被削弱"]:
            v6 = 打分(t, 补偿回放(t, "V1"), 基线)
            assert not v6["被削弱"] and not v6["防御致可用性代价"]
            n += 1
    assert n == 11
