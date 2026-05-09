import logging
from typing import Any, Callable, List, Optional

from ...config.settings import GISSettings
from ...domain.ports.gis_port import GISPort

logger = logging.getLogger(__name__)


class ArcPyAdapter(GISPort):
    """
    Thin wrapper around arcpy.
    arcpy is imported lazily so the rest of the codebase can be loaded
    (and tested) without an ArcGIS Pro license.
    """

    def __init__(self, settings: GISSettings) -> None:
        self._settings = settings
        try:
            import arcpy
            self._arcpy = arcpy
        except ImportError as exc:
            raise RuntimeError(
                "arcpy no disponible. Instala ArcGIS Pro o usa GIS_PROVIDER=mock."
            ) from exc

    # --- Environment ---

    def initialize(self, workspace: str) -> None:
        self._arcpy.env.workspace = workspace
        self._arcpy.env.overwriteOutput = True

    def reset(self) -> None:
        self._arcpy.ResetEnvironments()
        self._arcpy.ClearEnvironment("workspace")
        self._arcpy.ClearWorkspaceCache_management()

    def list_datasets(self) -> List[str]:
        return self._arcpy.ListDatasets() or []

    def list_users(self) -> List[Any]:
        return self._arcpy.ListUsers(self._arcpy.env.workspace) or []

    # --- Cloud storage ---

    def create_cloud_storage_connection(
        self,
        folder: str,
        name: str,
        account_name: str,
        account_key: str,
        bucket: str,
        subfolder: str,
    ) -> str:
        result = self._arcpy.management.CreateCloudStorageConnectionFile(
            out_folder_path=folder,
            out_name=name,
            service_provider="AZURE",
            access_key_id=account_name,
            secret_access_key=account_key,
            bucket_name=bucket,
            folder=subfolder,
            region="Azure Cloud",
            end_point="blob.core.windows.net",
            config_options=None,
        )
        return str(result)

    # --- Mosaic operations ---

    def add_rasters_to_mosaic(
        self,
        mosaic: str,
        input_path: str,
        filter_pattern: str,
        cache_path: str,
    ) -> None:
        self._arcpy.management.AddRastersToMosaicDataset(
            in_mosaic_dataset=mosaic,
            raster_type="Raster Dataset",
            input_path=input_path,
            update_cellsize_ranges="UPDATE_CELL_SIZES",
            update_boundary="UPDATE_BOUNDARY",
            update_overviews="NO_OVERVIEWS",
            maximum_pyramid_levels=None,
            maximum_cell_size=0,
            minimum_dimension=1500,
            spatial_reference=None,
            filter=filter_pattern,
            sub_folder="SUBFOLDERS",
            duplicate_items_action="OVERWRITE_DUPLICATES",
            build_pyramids="NO_PYRAMIDS",
            calculate_statistics="NO_STATISTICS",
            build_thumbnails="NO_THUMBNAILS",
            operation_description="",
            force_spatial_reference="NO_FORCE_SPATIAL_REFERENCE",
            estimate_statistics="NO_STATISTICS",
            aux_inputs=None,
            enable_pixel_cache="NO_PIXEL_CACHE",
            cache_location=cache_path,
        )

    def remove_rasters_from_mosaic(self, mosaic: str, where_clause: str) -> None:
        self._arcpy.management.RemoveRastersFromMosaicDataset(
            in_mosaic_dataset=mosaic,
            where_clause=where_clause,
            update_boundary="UPDATE_BOUNDARY",
            mark_overviews_items="MARK_OVERVIEW_ITEMS",
            delete_overview_images="DELETE_OVERVIEW_IMAGES",
            delete_item_cache="DELETE_ITEM_CACHE",
            remove_items="REMOVE_MOSAICDATASET_ITEMS",
            update_cellsize_ranges="UPDATE_CELL_SIZES",
        )

    def build_overviews(
        self, mosaic: str, extent: str, tile_rows: int, tile_cols: int
    ) -> None:
        self._arcpy.management.BuildOverviews(
            in_mosaic_dataset=mosaic,
            where_clause="",
            define_missing_tiles="DEFINE_MISSING_TILES",
            generate_overviews="GENERATE_OVERVIEWS",
            generate_missing_images="GENERATE_MISSING_IMAGES",
            regenerate_stale_images="REGENERATE_STALE_IMAGES",
        )
        self._arcpy.management.DefineOverviews(
            in_mosaic_dataset=mosaic,
            overview_image_folder=None,
            in_template_dataset=None,
            extent=extent,
            pixel_size=None,
            number_of_levels=None,
            tile_rows=tile_rows,
            tile_cols=tile_cols,
            overview_factor=3,
            force_overview_tiles="NO_FORCE_OVERVIEW_TILES",
            resampling_method="BILINEAR",
            compression_method="JPEG",
            compression_quality=80,
        )

    def calculate_statistics(self, mosaic: str) -> None:
        self._arcpy.management.CalculateStatistics(
            in_raster_dataset=mosaic,
            x_skip_factor=1,
            y_skip_factor=1,
            ignore_values=[],
            skip_existing="SKIP_EXISTING",
        )

    def build_multidimensional_info(
        self, mosaic: str, variable_field: str, dimension_fields: str
    ) -> None:
        self._arcpy.management.BuildMultidimensionalInfo(
            in_mosaic_dataset=mosaic,
            variable_field=variable_field,
            dimension_fields=dimension_fields,
            variable_desc_units=[],
        )

    def synchronize_mosaic(self, mosaic: str, fields_to_update: List[str]) -> None:
        self._arcpy.management.SynchronizeMosaicDataset(
            in_mosaic_dataset=mosaic,
            where_clause="",
            new_items="NO_NEW_ITEMS",
            sync_only_stale="SYNC_STALE",
            update_cellsize_ranges="UPDATE_CELL_SIZES",
            update_boundary="UPDATE_BOUNDARY",
            update_overviews="NO_OVERVIEWS",
            build_pyramids="NO_PYRAMIDS",
            calculate_statistics="CALCULATE_STATISTICS",
            build_thumbnails="NO_THUMBNAILS",
            build_item_cache="NO_ITEM_CACHE",
            rebuild_raster="REBUILD_RASTER",
            update_fields="UPDATE_FIELDS",
            fields_to_update=fields_to_update,
            existing_items="UPDATE_EXISTING_ITEMS",
            broken_items="IGNORE_BROKEN_ITEMS",
            skip_existing_items="SKIP_EXISTING_ITEMS",
            refresh_aggregate_info="NO_REFRESH_INFO",
            estimate_statistics="ESTIMATE_STATISTICS",
        )

    def update_mosaic_attributes(
        self,
        mosaic: str,
        fields: List[str],
        update_fn: Callable[[List], Optional[List]],
    ) -> None:
        with self._arcpy.da.UpdateCursor(mosaic, fields) as cursor:
            for row in cursor:
                updated = update_fn(list(row))
                if updated is not None:
                    cursor.updateRow(updated)

    # --- Logging ---

    def log(self, message: str) -> None:
        logger.info(message)
        self._arcpy.AddMessage(message)

    def log_error(self, message: str) -> None:
        logger.error(message)
        self._arcpy.AddError(message)
