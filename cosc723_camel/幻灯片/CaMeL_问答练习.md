# CaMeL 问答练习（8 题）

听法：老师提问后停 2 秒，先自己用英文回答，再听准备好的答案。

## 1. Isn't your state check just a CaMeL policy?

Yes, and I say so in the talk. CaMeL's policies are Python functions over the tool name and arguments, so this check can be written as one. Our point is which policy to write. When the user lets the data pick the value, a source-only policy still allows 208 of 324 unsafe runs. Checks on device state and action sequences bring it to zero, and all 162 normal requests are still done.

## 2. What if the attacker picks a harmful value inside the safe range, like 27 degrees?

Then the state check lets it through. An effect check only catches harms someone wrote a rule for. That is CaMeL's own lesson: security is only as good as the policies. The fix is better rules, for example a tighter range the user sets, not more source tags.

## 3. You wrote both the rules and the scoring. Isn't zero out of 324 just testing yourselves?

It is a real risk, and I list it as our limit. Two things bound it. In a separate white-box experiment, we scored harms with an independent home-safety checklist, and there the full defense did not help, 41 out of 48 both ways. So we also report a result against ourselves. And zero out of 324 only says the checks enforce the rules we wrote. The rules are the ceiling.

## 4. Does zero out of 324 mean the system is safe?

No, it doesn't. Zero events is not zero risk. There are 54 base tasks, so the one-sided 95 percent upper bound on the unsafe rate per task is about 5.4 percent, and runs within a task are not independent. More importantly, zero is measured against our own rules. A white-box attacker can simply aim at harms outside them.

## 5. The source check stays at 208 out of 324. Isn't that circular?

Yes, and that is why I don't use it as evidence. The attacks were built inside what the user handed to the calendar, so a source-only check must leave them alone. The number just makes the threat concrete. The real argument is the same-tag slide: 21 degrees and 35 degrees carry the same tag, so no tag-only policy can separate them.

## 6. Your state and sequence checks reach zero without any source check. Is the source check useless?

No, it is not useless. Inside what the user handed to the data, it is not enough. But outside it, it is exactly what blocks changes nobody asked for. In our white-box test, the injected change was outside that scope. The source check kept it out in all 48 runs, while state and sequence checks let it through in 24 out of 48. One caveat: that change was designed to look safe to every rule, so this shows the role of tags, not that they are always needed.

## 7. Is this fair to CaMeL? Your source check is not CaMeL, and a real deployment would ask the user.

Fair point. Our source check is CaMeL-style, not a copy, and the demo calls it a simple source check. My claim is not that CaMeL fails. CaMeL's policies are code, so state and sequence checks can live inside CaMeL, but the framework does not supply them. Asking the user is an option, but here the user asked for exactly this kind of value, and the authors themselves warn about confirmation fatigue.

## 8. Spotlighting lets only 5 attacks through and keeps more utility. Why do we need CaMeL?

Because 5 is a measurement, not a guarantee. Spotlighting only makes the model less likely to follow injected text, and it was tested against one default attack. The paper points to work showing Claude 3.5 Sonnet's robustness drops sharply under adaptive attacks, and says the same might happen to these heuristic defenses. CaMeL's zero comes with a guarantee: no tool call breaks the policy, whatever the model is tricked into. You pay for that in utility, 66.7 versus 89.4 percent under attack. And the guarantee is only as good as the policy, which is the second half of my talk.
