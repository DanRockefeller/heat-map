# heat-map

    # This isn't a traditional heatmap using point density. Instead it's like a temperature
    # map where we calculate the gradient based on proximity to stations and measurements at each station.

    # We're probably going to want to create a gradient based on distance for each type of bedrock.
    # We will assign anything within the borders of a geometry a value of x, then gradually
    # fall off to 0 at the maximum distance from the geometry (where x is the maximum distance).

    # At this point we will have two rasters, one for each bedrock type.
    # The documentation for this task doesn't specify a specific equation to determine the chance of finding cobalt.
    # An easy way to do this is to just multiply the two rasters together, so if any pixel on the raster is more than
    # 10km from a bedrock type, it's score of zero will result in a zero score on the output raster.
    # On the same note, an overlapping pixel will multiply two high scores together resulting in a hot spot.