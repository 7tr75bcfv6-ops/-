from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    for relative in ("data/sqlite", "data/uploads", "data/cache"):
        path = ROOT / relative
        path.mkdir(parents=True, exist_ok=True)
        (path / ".gitkeep").touch(exist_ok=True)
    print("智售通本地目录已初始化")


if __name__ == "__main__":
    main()
