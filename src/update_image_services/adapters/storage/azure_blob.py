import logging
import os
from typing import List

from azure.storage.blob import BlobServiceClient

from ...config.settings import AzureSettings
from ...domain.ports.storage_port import StoragePort

logger = logging.getLogger(__name__)


class AzureBlobAdapter(StoragePort):
    def __init__(self, settings: AzureSettings) -> None:
        self._settings = settings
        self._client = BlobServiceClient(
            account_url=settings.account_url,
            credential=settings.account_key,
        )

    def _container(self, name: str):
        return self._client.get_container_client(name)

    def download_json(self, container: str, path: str, local_dest: str) -> bool:
        cc = self._container(container)
        downloaded = False
        for blob in cc.list_blobs(name_starts_with=path):
            if not blob.name.endswith(".json"):
                continue
            dest = os.path.join(local_dest, os.path.basename(blob.name))
            content = cc.get_blob_client(blob).download_blob().readall()
            with open(dest, "wb") as f:
                f.write(content)
            logger.debug(f"Descargado: {blob.name} -> {dest}")
            downloaded = True
        return downloaded

    def delete_blob(self, container: str, path: str) -> None:
        cc = self._container(container)
        for blob in cc.list_blobs(name_starts_with=path):
            if blob.name.endswith(".json"):
                cc.delete_blob(blob.name, snapshot=None)
                logger.debug(f"Eliminado: {blob.name}")

    def list_raster_paths(self, container: str, prefix: str) -> List[str]:
        client = BlobServiceClient.from_connection_string(self._settings.conn_string)
        cc = client.get_container_client(container)
        return [
            blob.name
            for blob in cc.list_blobs(name_starts_with=prefix)
            if blob.name.lower().endswith(".tif")
        ]
