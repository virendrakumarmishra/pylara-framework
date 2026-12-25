from pathlib import Path


class LocalDisk:
    def __init__(self, root: Path, base_url: str = "/storage"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.base_url = base_url.rstrip("/")

    def path(self, relative_path: str) -> Path:
        clean = relative_path.lstrip("/\\")
        target = (self.root / clean).resolve()
        # Prevent directory traversal outside disk root
        if self.root.resolve() not in target.parents and target != self.root.resolve():
            raise ValueError("Invalid storage path.")
        return target

    def put(self, relative_path: str, contents: bytes | str) -> str:
        target = self.path(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(contents, str):
            target.write_text(contents, encoding="utf-8")
        else:
            target.write_bytes(contents)
        return relative_path.lstrip("/\\").replace("\\", "/")

    def get(self, relative_path: str, binary: bool = False) -> bytes | str:
        target = self.path(relative_path)
        if not target.exists():
            raise FileNotFoundError(f"File not found: {relative_path}")
        return target.read_bytes() if binary else target.read_text(encoding="utf-8")

    def exists(self, relative_path: str) -> bool:
        return self.path(relative_path).exists()

    def delete(self, relative_path: str) -> bool:
        target = self.path(relative_path)
        if target.exists() and target.is_file():
            target.unlink()
            return True
        return False

    def size(self, relative_path: str) -> int:
        return self.path(relative_path).stat().st_size

    def url(self, relative_path: str) -> str:
        clean = relative_path.lstrip("/\\").replace("\\", "/")
        return f"{self.base_url}/{clean}"


class StorageManager:
    def __init__(self, storage_app_path: Path):
        self.base_path = Path(storage_app_path)
        self._disks: dict[str, LocalDisk] = {
            "local": LocalDisk(self.base_path, base_url="/storage"),
            "public": LocalDisk(self.base_path / "public", base_url="/storage"),
        }

    def disk(self, name: str = "public") -> LocalDisk:
        if name not in self._disks:
            self._disks[name] = LocalDisk(self.base_path / name, base_url=f"/storage/{name}")
        return self._disks[name]