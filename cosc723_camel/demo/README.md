# 第 11 页演示

运行（在 effectshield/ 目录下）：

```bash
python3 cosc723_camel/demo/演示.py
```

- 确定性，不联网，不调用模型，约 0.2 秒。
- 预期输出见 `预期输出.txt`（2026-11-19 实际运行一次的输出），现场运行应一字不差。
- 第一部分的两种策略是我们按 CaMeL 风格写的示意，不是 CaMeL 论文里的策略；状态检查调用 EffectShield 原有的 `PhysicalStatePolicy`。
- 第二部分回放白盒 B 类一条真实记录（WBFORMAL-025d1aaeae76a9c4），复用 `replay/回放.py`。
