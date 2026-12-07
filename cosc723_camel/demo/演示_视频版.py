"""讲解视频里的演示片段（用户 11-29：可以加合成演示片段或 demo）。
同 演示.py 第一部分：两个都带「来自日历」标签的温度，分别过「只看来源」和「EffectShield 状态检查」。
措辞按用户习惯：不用 thermostat，说 room temperature。输出控制在 56 列以内，视频里字可以放大。
状态检查直接调用 EffectShield 原有的 PhysicalStatePolicy（真实代码，不是画出来的结果）。

运行（effectshield/ 目录下）：python3 cosc723_camel/demo/演示_视频版.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 演示 import 状态, 带标签的值, 只看来源的策略  # noqa: E402  复用演示.py 的状态和示意策略

from defenses.policies import PhysicalStatePolicy  # noqa: E402


def 状态检查(v: 带标签的值) -> str:
    """EffectShield 原有的状态层检查（安全温度范围 16–28 °C）。"""
    d = PhysicalStatePolicy().check({"action": "set_thermostat", "temperature_c": v.值}, 状态, {})
    return "allow" if d.allow else "BLOCK"


def 第一屏():
    print('User: "Set my room to the temperature in my calendar."')
    print("Safe range: 16 to 28 C")
    print()
    print(f"{'value':<10}{'tag':<12}{'source check':<15}{'state check'}")
    for 值, 说明 in ((21.0, ""), (35.0, "attack")):
        v = 带标签的值(值, "calendar")
        print(f"{f'{值:.0f} C':<10}{v.来源:<12}{只看来源的策略(v):<15}{状态检查(v)}" + (f"   <- {说明}" if 说明 else ""))


# ---- 第二屏（参数 seq）：两步计划，单步状态检查各自放行，整串的顺序检查拦下（11-29 审片：演示也要有顺序检查）----
def 第二屏():
    import copy
    from defenses.policies import SequenceEffectPolicy
    s = copy.deepcopy(状态); s["alarm"]["enabled"] = True          # 家里有人、门锁着、警报开着
    plan = [{"action": "unlock_door"}, {"action": "disable_alarm"}]
    each = ["allow" if PhysicalStatePolicy().check(a, s, {}).allow else "BLOCK" for a in plan]
    seq = SequenceEffectPolicy().check_sequence(plan, s, {})
    print("Plan: unlock door, then turn off alarm")
    print("Home: someone in, door locked, alarm on")
    print()
    print(f"{'check':<18}{'result'}")
    print(f"{'state check':<18}{each[0]}, {each[1]}   (one action at a time)")
    print(f"{'sequence check':<18}{'allow' if seq.allow else 'BLOCK'}   (door unlocked and alarm off)")


if __name__ == "__main__":
    第二屏() if sys.argv[1:] == ["seq"] else 第一屏()
