# Cobalt Prospect Heatmap Creator

This tool generates a heatmap representing the likelihood of finding cobalt based on the closeness of two types of bedrock. It does this by creating a 2d raster with a value representing how close that pixel is to each type of bedrock provided. 

![Heatmap Image](./heat_map_sample.png)

By running the script without specifying `--show_plot False`, an interactive map 
will display after output files are generated. This map can be manipulated using 
the controls at the bottom of the window. To view the chance of finding cobalt at 
a specific location, hover over that location on the map with your cursor and it 
will display a box showing the likelihood score and the exact latitude and longitude.

## Installation

Install required packages using pip:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python src/main.py [OPTIONS]
```

>Note that the default data package `BedrockP.gpkg` is not present in the active directory by default and must be added or otherwise specified with the `--input_file` flag.

## Arguments

| Argument | Type | Default | Description | Example |
|----------|------|---------|-------------|---------|
| `--input_file` | string | `./BedrockP.gpkg` | Path to input GeoPackage file | `--input_file data/bedrock.gpkg` |
| `--max_distance` | integer | `10000` | Maximum distance in meters for scoring (range: 5000-10000) | `--max_distance 8000` |
| `--raster_resolution` | integer | `100` | Raster resolution in meters | `--raster_resolution 50` |
| `--rock_type_1` | string | `ultramafic,serpentinite` | Comma-separated search terms for first rock type | `--rock_type_1 "basalt,gabbro"` |
| `--rock_type_2` | string | `granodioritic,granodiorite` | Comma-separated search terms for second rock type | `--rock_type_2 "granite,granitic"` |
| `--show_plot` | flag | `True` | Display the plot interactively | `--show_plot` |
| `--output` | string | `heat_map_<timestamp>.png` | Output PNG file path | `--output results/map.png` |
| `--export_tiff` | flag | `False` | Export heatmap data as GeoTIFF | `--export_tiff` |

## Examples

### Basic usage with defaults:
```bash
python src/main.py
```

### Custom rock types without displaying plot:
```bash
python src/main.py --rock_type_1 "basalt,gabbro" --rock_type_2 "granite,diorite" --show_plot=False
```

## Running Tests

Run tests using pytest:

```bash
pytest
```

# Design and Documentation

## Summary

I took the following steps to solve the problem.

1. Inspected data in QGIS and identified `rock_type` as required data.
2. Identified the solution as similar to a topographical map or a temperature gradient map, so decided to create a raster heat map where each pixel is weighted based on distance from both rock types.
3. Broke down a plan to isolate bedrock layers, rasterize them, create distance gradients, multiply the distance gradients to get a final dataset, then project the final dataset onto a basemap.
4. Created a python script with tests that followed the above.
5. Validated the results against a QGIS implementation of the same process.

The following sections include a more detailed breakdown.

## Discovery

To begin understanding the problem, I used QGIS to inspect the data. I identified the relevant data to be the `rock_type` field and the geometry data. To get an idea of where I should see heat map hotspots, I isolated `rock_type`s that include the string `granodioritic` and types that include the string `ultramafic`. This covered the requirement of checking granodiorite and serpentinite based on how they are represented in the datafile.

The term "Heat Map" is a bit misleading here as they usually measure point geometry density. We are not working with points or density. Instead we are creating a map similar to a temperature gradient map in which measurements are taken at stations across them map and a gradient is formed based on station distance and temperature measurements. Actually, we are doing something even simpler. We only have to use distance here and don't need to give any geometry or pixel different weights.

## Approach

My plan is to create a gradient raster similar to a temperature map. I can measure each pixel's distance from both types of rocks and assign a likelihood measurement based on how far each pixel is from both types of rocks.

I will do this by creating two rasters, one for each type of rock where each pixel has a value between 0 and 1 based on how far it is from the bedrock. We can use the 5k to 10k falloff requirement to calculate our score. For example, if we use 10k, a pixel on a geometry = 1, a pixel 5k from any geometry = 0.5, and a pixel 10k away = 0.

Bedrock_A            |  Bedrock_B
:-------------------------:|:-------------------------:
![Qgis Image](./qgisa.png)  |  ![Qgis Image](./qgisb.png)

We can then multiply these rasters. If any point is greater than 10k away from either rock, we'll multiply by zero, allowing us to meet the requirement that we ignore any point that is more than 10k away from any given type of bedrock. This also makes overlapping geometries the hot parts of the map since we'll end up with the highest score of 1.

Then we just have to project the raster onto a basemap, ignore 0 values, and color nonzero values on a scale from 0 to 1.

To have something to sanity check against, I roughly replicated this approach in QGIS.

![Qgis Image](./qgis.png)

The hotspot raster (depicted black hotspots on white) looks about right. I am happy with this approach and just need to translate this to python.

## Design

I will create a script that follows the following steps. 

1. Read the bedrock data from the file
2. Use a mask to isolate the two types of bedrock we are interested in
3. Create raster datasets for each type of bedrock
4. Create distance rasters using each bedrock raster
5. Multiply the distance rasters creating the likelihood raster
6. Create a pyplot map
7. Write an image of the pyplot map

To keep it simple, I think this can be accomplished in a single file python script. I can extract cohesive operations into testable functions. I will isolate argument and I/O code to make tests easier. I will create basic pytest tests for the business logic functions but won't fully test it given the time constraints. I'll just use pip, a venv, and requirements.txt as tooling since this is a small exercise.

## Retrospective Observations

I was able to merge the create raster and create distance raster steps to simplify the implementation. It is worth exploring other ways we can merge steps.

None of these operations take a long time to run with this dataset at the default resolution. I didn't have to reassess my plan based on perf concerns. Future tests might involve edge cases with high resolutions or large datasets.

The plotting logic is over 50% AI generated and isn't very clean so I moved it into its own package. Its current state is primarily due to my lack of experience with creating pyplot maps and given more time it would be a target for cleaning up.

Given more time I would test more edge cases where datasets are empty or specified bedrock types cannot be found.