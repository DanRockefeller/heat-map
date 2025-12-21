import geopandas
import matplotlib.pyplot as plt
import contextily as cx
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.features import rasterize
import warnings
from scipy.ndimage import distance_transform_edt
warnings.filterwarnings('ignore')

INPUT_FILE = "./BedrockP.gpkg"
RASTER_RESOLUTION = 100  # meters per pixel
MAX_DISTANCE = 10000  # maximum distance for scoring (10km)


def filter_bedrock_type(bedrock_data: geopandas.GeoDataFrame, *args: str) -> geopandas.GeoDataFrame:
    """Filter bedrock data for specified rock types"""
    mask = bedrock_data['rock_type'].str.contains('|'.join(args), case=False, na=False)
    return bedrock_data[mask].copy()

def rasterize_geometries(data, transform, height, width):
    """Rasterize geometries into a binary raster"""
    shapes = ((geom, 1) for geom in data.geometry)

    raster = rasterize(
        shapes=shapes,
        out_shape=(height, width),
        transform=transform,
        fill=0,
        dtype="uint8"
        )

    return raster

def create_distance_raster(raster_data: np.ndarray, transform: rasterio.transform.Affine) -> np.ndarray:
    pixel_size = abs(transform.a)
    # distance_transform_edt wants 0 pixels as features, so we invert array values
    inverted = 1 - raster_data
    dist_pixels = distance_transform_edt(inverted)
    dist_meters = dist_pixels * pixel_size
    dist_meters = np.minimum(dist_meters, MAX_DISTANCE)
    return dist_meters.astype("float32")

def create_score_raster(distance_raster: np.ndarray) -> np.ndarray:
    scores = 1 - (distance_raster / MAX_DISTANCE)
    scores[scores < 0] = 0
    return scores.astype("float32")


def main():
    bedrock_data = geopandas.read_file(INPUT_FILE)
    print(bedrock_data.crs)
    # Step 1: Isolate bedrock types
    ultramafic_data = filter_bedrock_type(bedrock_data, 'ultramafic', 'serpentinite')
    granodioritic_data = filter_bedrock_type(bedrock_data, 'granodiori')

    bedrock_data = bedrock_data.to_crs("EPSG:3857")
    ultramafic_data = ultramafic_data.to_crs("EPSG:3857")
    granodioritic_data = granodioritic_data.to_crs("EPSG:3857")

    pixel_size = 250
    minx, miny, maxx, maxy = bedrock_data.total_bounds
    width = int((maxx - minx) / pixel_size)
    height = int((maxy - miny) / pixel_size)

    transform = from_bounds(
        minx, miny, maxx, maxy,
        width, height
        )
    
    ultramafic_raster = rasterize_geometries(ultramafic_data, transform, height, width)
    granodioritic_raster = rasterize_geometries(granodioritic_data, transform, height, width)

    # Step 3: Create distance rasters
    ultramafic_distance_raster = create_distance_raster(ultramafic_raster, transform)
    granodioritic_distance_raster = create_distance_raster(granodioritic_raster, transform)

    # Step 4: Create score rasters
    ultramafic_score_raster = create_score_raster(ultramafic_distance_raster)
    granodioritic_score_raster = create_score_raster(granodioritic_distance_raster)

    cobalt_prospect_raster = ultramafic_score_raster * granodioritic_score_raster
    masked_cobalt = np.ma.masked_where(cobalt_prospect_raster == 0, cobalt_prospect_raster)

    fig, ax = plt.subplots(figsize=(10, 10))

    ultramafic_data.plot(ax=ax, alpha=0.5, color='purple', edgecolor='darkviolet', label='Ultramafic', zorder=2)
    granodioritic_data.plot(ax=ax, alpha=0.5, color='orange', edgecolor='darkorange', label='Granodioritic', zorder=3)

    extent = [minx, maxx, miny, maxy]
    im = ax.imshow(masked_cobalt, extent=extent, origin='upper', cmap='RdYlGn_r', alpha=0.4, zorder=4)
    cbar = plt.colorbar(im, ax=ax, fraction=0.036, pad=0.04)
    cbar.set_label("Likelihood of finding cobalt")
    cbar.ax.text(1.5, 0, 'Less likely', ha='left', va='bottom', transform=cbar.ax.transAxes)
    cbar.ax.text(1.5, 1, 'Most likely', ha='left', va='top', transform=cbar.ax.transAxes)

    cx.add_basemap(ax, crs=bedrock_data.crs.to_string(), zorder=0)

    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_title('Cobalt Prospect Heatmap')
    ax.set_aspect('equal')
    ax.legend()
    plt.show()
    

if __name__ == "__main__":
    main()


