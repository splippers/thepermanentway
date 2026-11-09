# Region packs for the VR world (Maldon West, the link, Maldon East)

Scripts that turn the traced data into 256 m "region packs" (terrain, ground texture, meshes, `infra.json`) in the layout agreed with the Second Life / OpenSim session (`PACK_FORMAT.md` in that project). Outputs go to `/mnt/SANDIEGO/Projects/maldon-reborn/opensim/` and are NOT in this repo.

| Script | What it does |
|---|---|
| `pack_region.py E N SIZE OUT` | EA 1 m LIDAR (WCS, with retries) plus the 1890s OS 25-inch map warped to the BNG grid, for one square |
| `mw_scene.py PACK` | Maldon West: dug-out cutting, tunnel trench, structures, track, yard, peak-condition dressing (`MW_ERA=1957` for the 1957 state) |
| `make_link.py` | The walk Maldon West to Maldon East: bypass removed, flat formation, bridges, track, signal box, `MANIFEST.json` |
| `route_profile.py` | One smooth rail-level profile for the line (`data/alignments/mw_me_profile.json`) |
| `detail.py` | Procedural textures, facades, track meshes, ground textures |
| `render_shots.py` / `shots_preview.html` | Eye-level previews of a pack in headless Chrome |
| `yard_lines.py` | Pulls linework out of the map for the yard |

Every structure is labelled in `infra.json` with a confidence note. Anything marked `hypothesis` or `DRESSING` is a guess.

**Licence.** The map texture comes from the National Library of Scotland's OS 25-inch tiles and the packs are private-use only while the project is private; permission is needed before any sale or public release. No tiles are stored in this repo. LIDAR: Contains Environment Agency information, OGL v3.0. Footprints and structure positions are traced by The Permanent Way; OSM data is (c) OpenStreetMap contributors, ODbL.
