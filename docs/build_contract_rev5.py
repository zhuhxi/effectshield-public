"""仅生成Rev5项目计划版合同；不覆盖历史PDF、不运行实验。"""

from build_contract_rev4 import render


if __name__ == "__main__":
    render(
        "research-contract-rev5.md",
        "effectshield_research_contract_rev5.pdf",
        True,
        revision="5",
    )
