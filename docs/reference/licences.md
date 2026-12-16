# Data and licences

## The software

| Part | Licence |
|---|---|
| Protocol, SDK (Python and C++), bridges, examples | Apache License 2.0 — [the repository](https://github.com/rotonyx/rotonyx-world-sdk) |
| World server and viewer | Free to use; [terms of use](terms.md) (`LICENSE.txt` of the release). Source not public |
| Works of others inside the programs | `THIRD-PARTY.txt` and `licenses/` of the release |

"Rotonyx" is a trademark; the Apache licence does not grant rights to it.

## The world's data

Rotonyx World draws the planet from data other people measured and mapped. The viewer shows these credits on the
screen (the line at the bottom; a click opens the full list) and a server sends them to every participant in
`welcome.session.credits`. **If you publish pictures or video of the world, keep the credit line in the frame or
repeat it next to the picture.**

### Low and mid view (the whole planet)

| Layer | Source | Licence |
|---|---|---|
| Heights | NOAA National Centers for Environmental Information, ETOPO 2022 Global Relief Model | public domain |
| Land cover | © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium | CC BY 4.0 |
| Coasts, lakes, rivers, borders, names | Natural Earth | public domain |
| Climate zones | Beck et al. 2023, Köppen-Geiger maps, *Scientific Data* 10, 724 | CC BY 4.0 |
| Rock types | Hartmann & Moosdorf 2012, Global Lithological Map (GLiM) | CC BY 3.0 |

### High view (downloaded territories)

| Layer | Source | Licence |
|---|---|---|
| Heights | Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved | Copernicus DEM licence |
| Land cover | ESA WorldCover 2021, as above | CC BY 4.0 |
| Roads, railways, water, buildings, land use, power lines, landmarks | © OpenStreetMap contributors | ODbL 1.0 |
| Building outlines where the map has none | Microsoft Global ML Building Footprints | ODbL 1.0 |

### The map layers are a derived database

The map layer files of a downloaded territory are derived from the OpenStreetMap database and are made available
under the same [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/): you may copy, share and
adapt them, provided you credit OpenStreetMap contributors and offer what you derive from them under the same
licence. The pictures the programs draw from the data are not a database; they need the credit and nothing more.

## Other projects

PX4, ArduPilot, JSBSim, MAVLink and OpenStreetMap are names of their own projects. Rotonyx World supports
integration with them and is not affiliated with or endorsed by them.
