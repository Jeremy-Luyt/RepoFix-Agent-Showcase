from pathlib import Path


def inspect_file(path: Path) -> dict:
    if not path.exists():
        return {
            "name": path.name,
            "suffix": path.suffix,
            "size": None,
            "exists": False
        }


    if path.is_dir():
        raise ValueError("该路径是目录")
    size = path.stat().st_size

    return {
        "name": path.name,
        "suffix": path.suffix,
        "size": size,
        "exists": True
    }