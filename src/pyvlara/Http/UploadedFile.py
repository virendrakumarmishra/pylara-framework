import mimetypes
import secrets
from pathlib import Path


class UploadedFile:
    def __init__(
        self,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ):
        self.original_name = Path(filename).name if filename else "upload.bin"
        self.content = content
        self.content_type = content_type or "application/octet-stream"

    def get_client_original_name(self) -> str:
        return self.original_name

    def extension(self) -> str:
        ext = Path(self.original_name).suffix.lstrip(".").lower()
        if ext:
            return ext
        guessed = mimetypes.guess_extension(self.content_type) or ".bin"
        return guessed.lstrip(".")

    def mime_type(self) -> str:
        return self.content_type

    def size(self) -> int:
        return len(self.content)

    def is_valid(self) -> bool:
        return bool(self.original_name) and len(self.content) > 0

    def store(self, folder: str = "", disk: str = "public") -> str:
        """Store the file with a unique generated filename and return its relative path."""
        ext = self.extension()
        unique_name = f"{secrets.token_hex(16)}.{ext}" if ext else secrets.token_hex(16)
        return self.store_as(folder, unique_name, disk=disk)

    def store_as(self, folder: str, name: str, disk: str = "public") -> str:
        """Store the file with a specific filename and return its relative path."""
        from pyvlara.Support.Facades.Storage import Storage

        clean_folder = folder.strip("/")
        relative_path = f"{clean_folder}/{name}" if clean_folder else name
        return Storage.disk(disk).put(relative_path, self.content)

    def to_dict(self) -> dict:
        return {
            "original_name": self.original_name,
            "mime_type": self.content_type,
            "size": self.size(),
            "extension": self.extension(),
        }