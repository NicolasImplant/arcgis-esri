import os
import shutil
from typing import List

from ...domain.ports.storage_port import StoragePort


class LocalStorageAdapter(StoragePort):
    """
    Filesystem adapter for fully-offline development.
    Mirrors the container/path structure of Azure Blob Storage on disk:
      <base_path>/<container>/<path>/file.json
    """

    def __init__(self, base_path: str) -> None:
        self._base = base_path

    def download_json(self, container: str, path: str, local_dest: str) -> bool:
        src_dir = os.path.join(self._base, container, path)
        if not os.path.isdir(src_dir):
            return False
        for name in os.listdir(src_dir):
            if name.endswith(".json"):
                shutil.copy(
                    os.path.join(src_dir, name),
                    os.path.join(local_dest, name),
                )
                return True
        return False

    def delete_blob(self, container: str, path: str) -> None:
        target = os.path.join(self._base, container, path)
        if not os.path.isdir(target):
            return
        for name in os.listdir(target):
            if name.endswith(".json"):
                os.remove(os.path.join(target, name))

    def list_raster_paths(self, container: str, prefix: str) -> List[str]:
        root = os.path.join(self._base, container, prefix)
        result: List[str] = []
        for dirpath, _, files in os.walk(root):
            for f in files:
                if f.lower().endswith(".tif"):
                    result.append(os.path.join(dirpath, f))
        return result
