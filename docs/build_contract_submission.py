"""生成教师提交版合同，保留旧版PDF与全部实验文件。"""

from build_contract_rev4 import render


if __name__ == "__main__":
    render(
        "research-contract-submission.md",
        "COSC_723_EffectShield_Research_Contract.pdf",
        True,
        submission=True,
    )
