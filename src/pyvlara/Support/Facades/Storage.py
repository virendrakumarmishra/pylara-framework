from pyvlara.Filesystem.StorageManager import LocalDisk, StorageManager
from pyvlara.Support.helpers import app


class Storage:
    @staticmethod
    def disk(name: str = "public") -> LocalDisk:
        return app(StorageManager).disk(name)

    @staticmethod
    def put(relative_path: str, contents: bytes | str, disk: str = "public") -> str:
        return Storage.disk(disk).put(relative_path, contents)

    @staticmethod
    def get(relative_path: str, binary: bool = False, disk: str = "public") -> bytes | str:
        return Storage.disk(disk).get(relative_path, binary=binary)

    @staticmethod
    def exists(relative_path: str, disk: str = "public") -> bool:
        return Storage.disk(disk).exists(relative_path)

    @staticmethod
    def delete(relative_path: str, disk: str = "public") -> bool:
        return Storage.disk(disk).delete(relative_path)

    @staticmethod
    def url(relative_path: str, disk: str = "public") -> str:
        return Storage.disk(disk).url(relative_path)