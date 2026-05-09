from dataclasses import dataclass
from enum import Enum
from typing import Optional


class MosaicType(str, Enum):
    HISTORICAL = "Historico"
    PREVIOUS = "Anterior"
    CURRENT = "Actual"


@dataclass(frozen=True)
class MosaicDataset:
    name: str
    mosaic_type: MosaicType


@dataclass
class MosaicUpdateConfig:
    image_to_add: Optional[str] = None
    image_to_del: Optional[str] = None
