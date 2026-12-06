# Tamil Nadu district map data attribution

The simplified district boundary layer and derived reference points in this folder are based on:

- Source repository: https://github.com/datta07/INDIAN-SHAPEFILES
- Source file: `STATES/TAMIL NADU/TAMIL NADU_DISTRICTS.geojson`
- Source file reference: 38 district features, with boundary reference vintages recorded in the source properties (`year_stat`)
- Licence: MIT License
- Copyright notice from source licence: Copyright (c) 2022

The GeoJSON stored in this project is a simplified derivative of the source geometry for dashboard rendering. The companion `district_map_reference_points.csv` contains approximate polygon-centroid points derived from the same district features. Centroids are visual reference points, not district headquarters or recycler-facility locations.

The dashboard joins the geographic reference layer to the project's 38-district GDDP dataset and TNPCB recycler-directory counts by district name. The map therefore visualises directory-entry coverage and selected district indicators; it does not establish live recycler authorisation, operating status, capacity or e-waste generation.

## MIT License notice

MIT License

Copyright (c) 2022

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
