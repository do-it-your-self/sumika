from pydantic import ValidationError


class PipelineError(Exception):
    """続けられない理由。文は、そのまま使う人に見せる。"""


class InterruptedInQueue(KeyboardInterrupt):
    """やり直すように言われた工程を始める前に、止められた。前の結果は、そのまま残っている。"""


class NeedsPerson(PipelineError):
    """人の答えや確認を待つために止まる。文は、何をすればよいか。"""


def describe_invalid(error: ValidationError) -> str:
    """形の合わない項目を、1 行に 1 つずつ並べる。"""
    lines = []
    for item in error.errors():
        # ほかの項目が正しくないために、標準の値を決められなかっただけ
        if item["type"] == "default_factory_not_called":
            continue
        place = ".".join(map(str, item["loc"]))
        message = item["msg"].removeprefix("Value error, ")
        lines.append(f"{place}: {message}".removeprefix(": "))
    return "\n".join(lines)
