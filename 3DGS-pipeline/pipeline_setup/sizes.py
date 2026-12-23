def gigabytes(size_bytes: int) -> str:
    """大きさを、画面に出す文にする。"""
    return f"{size_bytes / 1_000_000_000:.1f} GB"
