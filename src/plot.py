from matplotlib.pyplot import colorbar, subplots
from matplotlib_scalebar.scalebar import ScaleBar
from contextily import add_basemap
from contextily import providers
import mplcursors
from numpy import ma
from pyproj import Transformer

def create_plot(masked_cobalt, bounds: list, crs: str, max_distance: int = None, 
                raster_resolution: int = None, rock_type_1: str = None, rock_type_2: str = None) -> None:
    """Create and display the cobalt prospect heatmap plot."""
    _, ax = subplots(figsize=(10, 10))
    minx, miny, maxx, maxy = bounds
    extent = [minx, maxx, miny, maxy]
    im = ax.imshow(masked_cobalt, extent=extent, origin='upper', cmap='RdYlGn_r', alpha=0.4, zorder=4)
    cbar = colorbar(im, ax=ax, fraction=0.036, pad=0.04)
    cbar.set_label("Likelihood of finding cobalt")
    cbar.ax.text(1.5, 0, 'Less likely', ha='left', va='bottom', transform=cbar.ax.transAxes)
    cbar.ax.text(1.5, 1, 'Most likely', ha='left', va='top', transform=cbar.ax.transAxes)

    add_basemap(ax, crs=crs, zorder=0, source=providers.OpenStreetMap.Mapnik, zoom='auto')

    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_title('Cobalt Prospect Heatmap')
    ax.set_aspect('equal')
    ax.set_xticks([])
    ax.set_yticks([])
    
    # Add scale bar
    scalebar = ScaleBar(
        dx=1,
        units="m",
        location="lower right",
        scale_loc="top",
        length_fraction=0.25,
        box_alpha=0.7,
        color='black'
    )
    ax.add_artist(scalebar)
    
    # Add parameter information text
    if max_distance is not None or raster_resolution is not None or rock_type_1 is not None or rock_type_2 is not None:
        param_text_parts = []
        if max_distance is not None:
            param_text_parts.append(f"Max Distance: {max_distance:,} m")
        if raster_resolution is not None:
            param_text_parts.append(f"Pixel Resolution: {raster_resolution} m")
        if rock_type_1 is not None:
            param_text_parts.append(f"Rock Type 1: {rock_type_1}")
        if rock_type_2 is not None:
            param_text_parts.append(f"Rock Type 2: {rock_type_2}")
        
        param_text = "\n".join(param_text_parts)
        ax.text(0.5, -0.05, param_text, transform=ax.transAxes, 
                ha='center', va='top', fontsize=9, 
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    transformer = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    cursor = mplcursors.cursor(im, hover=True)
    
    @cursor.connect("add")
    def on_add(sel):
        x, y = sel.target
        lon, lat = transformer.transform(x, y)
        
        # Convert map coordinates to array indices
        col = int((x - minx) / (maxx - minx) * masked_cobalt.shape[1])
        row = int((maxy - y) / (maxy - miny) * masked_cobalt.shape[0])
        
        # Check bounds and get value
        if 0 <= row < masked_cobalt.shape[0] and 0 <= col < masked_cobalt.shape[1]:
            value = masked_cobalt[row, col]
            if ma.is_masked(value):
                sel.annotation.set_text(f"No prospect\nLat: {lat:.6f}°\nLon: {lon:.6f}°")
            else:
                sel.annotation.set_text(f"Cobalt Prospect: {value:.1f}\nLat: {lat:.6f}°\nLon: {lon:.6f}°")
        else:
            sel.annotation.set_text(f"Out of bounds\nLat: {lat:.6f}°\nLon: {lon:.6f}°")
    
    def _zoom(event, base_scale=1.25):
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return
        cur_xlim = ax.get_xlim()
        cur_ylim = ax.get_ylim()
        xdata = event.xdata
        ydata = event.ydata
        scale_factor = 1 / base_scale if event.button == 'up' else base_scale if event.button == 'down' else 1
        new_width = (cur_xlim[1] - cur_xlim[0]) * scale_factor
        new_height = (cur_ylim[1] - cur_ylim[0]) * scale_factor
        relx = (xdata - cur_xlim[0]) / (cur_xlim[1] - cur_xlim[0])
        rely = (ydata - cur_ylim[0]) / (cur_ylim[1] - cur_ylim[0])
        ax.set_xlim(xdata - relx * new_width, xdata + (1 - relx) * new_width)
        ax.set_ylim(ydata - rely * new_height, ydata + (1 - rely) * new_height)
        # refresh basemap for new extent (reset_extent=False keeps current axis limits)
        add_basemap(ax, crs=crs, source=providers.OpenStreetMap.Mapnik, reset_extent=False, zorder=0)
        ax.figure.canvas.draw_idle()

    ax.figure.canvas.mpl_connect('scroll_event', _zoom)