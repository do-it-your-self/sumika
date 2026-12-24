class ProcessingError(Exception):
    """計算を続けられない理由。文は、そのまま使う人に見せる。"""


class ProgramFailed(ProcessingError):
    """外部のソフトが失敗した。文は、ソフトが最後に書いたもの。"""
