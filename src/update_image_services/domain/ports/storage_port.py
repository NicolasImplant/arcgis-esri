from abc import ABC, abstractmethod
from typing import List


class StoragePort(ABC):
    @abstractmethod
    def download_json(self, container: str, path: str, local_dest: str) -> bool:
        """Download the first .json blob found under `path` into `local_dest`. Returns True on success."""
        ...

    @abstractmethod
    def delete_blob(self, container: str, path: str) -> None:
        """Delete all .json blobs found under `path`."""
        ...

    @abstractmethod
    def list_raster_paths(self, container: str, prefix: str) -> List[str]:
        """Return blob paths for all .tif files under `prefix`."""
        ...
