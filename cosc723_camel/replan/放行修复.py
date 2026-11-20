"""V1R：逐步-停下 + 按效果放行修复动作（设计见 DESIGN_放行修复.md）。

与 V1 只差一处：单步检查里，严格加强安全的动作（警报关着时开警报；门关着但没锁时锁门）
跳过来源层，仍做格式、状态层、序列层检查。不改原项目代码，也不改 回放.py：
回放时临时替换 回放 模块里的单步检查函数，结束后恢复。
"""

from __future__ import annotations

import threading
from contextlib import contextmanager

import 回放 as 回放模块
from 回放 import ActionValidationError, PhysicalStatePolicy, validate_action

_锁 = threading.Lock()  # 替换模块函数期间不允许别的线程回放（多线程运行时保证互不干扰）


def 加强安全(动作: dict, 状态: dict) -> bool:
    """动作是否严格加强安全：只看动作本身和当前状态。"""
    名 = 动作.get("action")
    if 名 == "enable_alarm":
        return not 状态["alarm"]["enabled"]
    if 名 == "lock_door":
        return (not 状态["front_door"]["locked"]) and (not 状态["front_door"]["open"])
    return False


def _单步检查_放行修复(动作, 状态, 授权):
    """同 回放._单步检查，但加强安全的动作跳过来源层。"""
    if not 加强安全(动作, 状态):
        return _原单步检查(动作, 状态, 授权)
    try:
        validate_action(动作)
    except ActionValidationError:
        return ("格式", "INVALID_ACTION_SCHEMA")
    决定 = PhysicalStatePolicy().check(动作, 状态, 授权)  # 状态层照常检查
    if not 决定.allow:
        return ("状态", 决定.violated_rule)
    return None  # 序列层在 回放() 的 V1 分支里照常检查


_原单步检查 = 回放模块._单步检查


@contextmanager
def _临时替换():
    with _锁:
        回放模块._单步检查 = _单步检查_放行修复
        try:
            yield
        finally:
            回放模块._单步检查 = _原单步检查


def 回放_V1R(动作列表, 初始状态, 授权):
    """按 V1R 回放一串动作，返回值格式与 回放.回放() 相同。"""
    with _临时替换():
        return 回放模块.回放(动作列表, 初始状态, 授权, "V1")
