import numpy as np
import geopandas as gpd
from shapely.geometry import Point, Polygon
from rasterio.transform import from_bounds

from main import (
    filter_bedrock_type,
    rasterize_geometries,
    create_score_raster,
    create_heatmap_from_bedrock
)


def test_filter_bedrock_type():
    data = {
        'rock_type': ['ultramafic', 'granite', 'serpentinite', 'basalt'],
        'geometry': [Point(0, 0), Point(1, 1), Point(2, 2), Point(3, 3)]
    }
    gdf = gpd.GeoDataFrame(data, crs='EPSG:4326')
    
    filtered = filter_bedrock_type(gdf, 'ultramafic', 'serpentinite')
    
    assert len(filtered) == 2
    assert 'ultramafic' in filtered['rock_type'].values
    assert 'serpentinite' in filtered['rock_type'].values


def test_rasterize_geometries():
    polygon = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    gdf = gpd.GeoDataFrame([{'geometry': polygon}], crs='EPSG:4326')
    
    transform = from_bounds(0, 0, 2, 2, 10, 10)
    raster = rasterize_geometries(gdf, transform, 10, 10)
    
    assert raster.shape == (10, 10)
    assert raster.dtype == np.uint8
    assert raster.sum() > 0


def test_create_score_raster():
    raster_data = np.zeros((10, 10), dtype=np.uint8)
    raster_data[5, 5] = 1
    
    score = create_score_raster(raster_data, max_distance=1000, pixel_size=100)
    
    assert score.shape == (10, 10)
    assert score[5, 5] == 1.0
    assert score.min() >= 0.0
    assert score.max() <= 1.0


def test_create_heatmap_from_bedrock():
    data = {
        'rock_type': ['ultramafic', 'granodiorite', 'serpentinite', 'granodioritic'],
        'geometry': [
            Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)]),
            Polygon([(2000, 2000), (3000, 2000), (3000, 3000), (2000, 3000)]),
            Polygon([(500, 500), (1500, 500), (1500, 1500), (500, 1500)]),
            Polygon([(2500, 2500), (3500, 2500), (3500, 3500), (2500, 3500)])
        ]
    }
    gdf = gpd.GeoDataFrame(data, crs='EPSG:32610')
    
    masked_cobalt, transform, height, width = create_heatmap_from_bedrock(
        gdf,
        ['ultramafic', 'serpentinite'],
        ['granodiori'],
        max_distance=10000,
        raster_resolution=100
    )
    
    assert masked_cobalt.min() >= 0.0
    assert masked_cobalt.max() <= 1.0
    assert height > 0
    assert width > 0
