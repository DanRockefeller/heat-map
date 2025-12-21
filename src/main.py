from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
from sys import exit
from geopandas import GeoDataFrame, read_file
from matplotlib.pyplot import colorbar, savefig, show, subplots
from contextily import add_basemap
from numpy import ma, minimum, ndarray
from rasterio import open as rio_open
from rasterio.features import rasterize
from rasterio.transform import Affine, from_bounds
from scipy.ndimage import distance_transform_edt

DEFAULT_INPUT_FILE = "./BedrockP.gpkg"
DEFAULT_RASTER_RESOLUTION = 100
DEFAULT_MAX_DISTANCE = 10000
DEFAULT_ROCK_TYPE_1 = "ultramafic,serpentinite"
DEFAULT_ROCK_TYPE_2 = "granodiori"


def filter_bedrock_type(bedrock_data: GeoDataFrame, *args: str) -> GeoDataFrame:
    """
    Filter bedrock data for specified rock types. Items with any of the provided
    search terms in the 'rock_type' field are included.
    """
    mask = bedrock_data['rock_type'].str.contains('|'.join(args), case=False, na=False)
    return bedrock_data[mask].copy()

def rasterize_geometries(data: GeoDataFrame, transform: Affine, height: int, width: int) -> ndarray:
    """Rasterize geometries from GeoDataFrame into a raster array."""
    shapes = ((geom, 1) for geom in data.geometry)
    return rasterize(
        shapes=shapes,
        out_shape=(height, width),
        transform=transform,
        fill=0,
        dtype="uint8"
    )

def create_score_raster(raster_data: ndarray, max_distance: int, pixel_size: int) -> ndarray:
    """
    Create a raster layer where each pixel value is based on distance to features.
    
    0.0 = beyond max_distance
    1.0 = on feature
    Values in between are linearly scaled.
    """
    # Invert raster data because distance_transform_edt calculates distance to zero pixels
    inverted_data = 1 - raster_data
    # Calculate each pixel as a distance to the nearest feature pixel
    dist_data = distance_transform_edt(inverted_data)
    # Convert pixel distances to meters
    dist_data_meters = dist_data * pixel_size
    # Cap distances at max_distance
    dist_data_meters = minimum(dist_data_meters, max_distance)
    # Calculate scores based on distance
    return 1 - (dist_data_meters / max_distance)

def create_plot(masked_cobalt, bounds: list, crs: str) -> None:
    """Create and display the cobalt prospect heatmap plot."""
    _, ax = subplots(figsize=(10, 10))
    minx, miny, maxx, maxy = bounds
    extent = [minx, maxx, miny, maxy]
    im = ax.imshow(masked_cobalt, extent=extent, origin='upper', cmap='RdYlGn_r', alpha=0.4, zorder=4)
    cbar = colorbar(im, ax=ax, fraction=0.036, pad=0.04)
    cbar.set_label("Likelihood of finding cobalt")
    cbar.ax.text(1.5, 0, 'Less likely', ha='left', va='bottom', transform=cbar.ax.transAxes)
    cbar.ax.text(1.5, 1, 'Most likely', ha='left', va='top', transform=cbar.ax.transAxes)

    add_basemap(ax, crs=crs, zorder=0)

    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_title('Cobalt Prospect Heatmap')
    ax.set_aspect('equal')
    ax.legend()

def create_tiff(output_path: str, raster_data: ndarray, transform: Affine, crs: str, height: int, width: int) -> None:
        """Create a GeoTIFF file from raster data."""
        tiff_output = output_path.rsplit('.', 1)[0] + '.tif'
        with rio_open(
            tiff_output,
            'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype=raster_data.dtype,
            crs=crs,
            transform=transform,
            compress='lzw'
        ) as dst:
            dst.write(raster_data, 1)

def main() -> None:
    parser = ArgumentParser(description='Generate cobalt prospect heatmap')
    parser.add_argument('--input_file', type=str, default=DEFAULT_INPUT_FILE, 
                        help='Path to input GeoPackage file (default: %(default)s)')
    parser.add_argument('--max_distance', type=int, default=DEFAULT_MAX_DISTANCE, 
                        choices=range(5000, 10001), metavar="[5000-10000]",
                        help='Maximum distance in meters for scoring (default: %(default)s)')
    parser.add_argument('--raster_resolution', type=int, default=DEFAULT_RASTER_RESOLUTION,
                        help='Raster resolution in meters (default: %(default)s)')
    parser.add_argument('--rock_type_1', type=str, default=DEFAULT_ROCK_TYPE_1,
                        help='Comma-separated list of search terms for first rock type (default: %(default)s)')
    parser.add_argument('--rock_type_2', type=str, default=DEFAULT_ROCK_TYPE_2,
                        help='Comma-separated list of search terms for second rock type (default: %(default)s)')
    parser.add_argument('--show_plot', action='store_true', default=True,
                        help='Display the plot interactively')
    parser.add_argument('--output', type=str, default=None,
                        help='Output PNG file path (default: heat_map_<timestamp>.png in current directory)')
    parser.add_argument('--export_tiff', action='store_true', default=False,
                        help='Export the heatmap data as a GeoTIFF file (default: False)')
    args = parser.parse_args()
    
    if args.output is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        args.output = f'heat_map_{timestamp}.png'
    
    # Read and validate input file
    try:
        input_path = Path(args.input_file)
        if not input_path.exists():
            print(f"Error: Input file not found: {args.input_file}")
            exit(1)
        
        bedrock_data = read_file(args.input_file)
        
        if bedrock_data.empty:
            print(f"Error: Input file contains no data: {args.input_file}")
            exit(1)
            
    except Exception as e:
        print(f"Error reading input file '{args.input_file}': {e}")
        exit(1)
    
    # Filter bedrock data for specified rock types
    type1_data = filter_bedrock_type(bedrock_data, *[term.strip() for term in args.rock_type_1.split(',')])
    type2_data = filter_bedrock_type(bedrock_data, *[term.strip() for term in args.rock_type_2.split(',')])

    # Rasterize filtered geometries
    minx, miny, maxx, maxy = bedrock_data.total_bounds
    width = int((maxx - minx) / args.raster_resolution)
    height = int((maxy - miny) / args.raster_resolution)
    transform = from_bounds(minx, miny, maxx, maxy, width, height)
    
    type1_raster = rasterize_geometries(type1_data, transform, height, width)
    type2_raster = rasterize_geometries(type2_data, transform, height, width)
    
    # Create score rasters based on distance to features
    type1_score_raster = create_score_raster(type1_raster, args.max_distance, args.raster_resolution)
    type2_score_raster = create_score_raster(type2_raster, args.max_distance, args.raster_resolution)

    # Combine score rasters to create cobalt prospect raster
    cobalt_prospect_raster = type1_score_raster * type2_score_raster
    masked_cobalt = ma.masked_where(cobalt_prospect_raster == 0, cobalt_prospect_raster)   

    # Plot the heatmap data on a basemap of the area
    create_plot(masked_cobalt, bedrock_data.total_bounds, bedrock_data.crs.to_string())
    
    # Save the plot to file
    savefig(args.output, dpi=300, bbox_inches='tight')
    print(f"Map saved to: {args.output}")

    if args.export_tiff:
        create_tiff(args.output, cobalt_prospect_raster, transform, bedrock_data.crs.to_string(), height, width)
    
    if args.show_plot:
        show()
    

if __name__ == "__main__":
    main()
