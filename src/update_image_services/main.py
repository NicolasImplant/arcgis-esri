import logging
import sys

from .config.settings import AppSettings
from .infrastructure.adapter_factory import AdapterFactory
from .application.update_use_case import UpdateMosaicsUseCase


def main() -> None:
    settings = AppSettings.from_env()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    db = AdapterFactory.create_database(settings)
    storage = AdapterFactory.create_storage(settings)
    gis = AdapterFactory.create_gis(settings)

    try:
        UpdateMosaicsUseCase(db=db, storage=storage, gis=gis, settings=settings).execute()
    finally:
        db.close()


if __name__ == "__main__":
    main()
