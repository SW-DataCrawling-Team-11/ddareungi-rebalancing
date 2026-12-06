import os


def ensure_dir(path: str) -> None:
    """폴더가 없으면 만든다."""
    os.makedirs(path, exist_ok=True)