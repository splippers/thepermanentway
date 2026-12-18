# Maldon West: corrections

Status: **accepted and applied** (office Claude, commit d214947), after
review against `weststationgoodsshed1.jpg` and the reasoning in
`docs/notes/NOTE_FOR_OFFICE_CLAUDE.md`. Items 1-4 below (shed position,
shed size, tunnel length, platform length) are reflected in
`game/mission-wsw.js` and `data/alignments/wsw_structures.csv`.
`tools/alignment/mw_goods_yard_control.py` is flagged superseded rather
than rewritten - it should eventually read positions from
`data/alignments/mw_1890s_footprints.geojson` directly instead of its
own uncalibrated plan-pixel registration, but that rewrite hasn't
happened yet. Item 5 (west platform possibly traced too thin) and the
licence question are open and belong to this file's own trace, not to
anything office Claude touched.

Each item below still says what the evidence was and what changed -
kept as the record, not rewritten into past tense throughout.

## Evidence base

- **Map trace (new).** Footprints traced by eye from the Ordnance Survey
  25-inch map of Essex (1890s; sheet edition unconfirmed), georeferenced web
  tiles at about 0.37 m per pixel, courtesy of the National Library of
  Scotland (https://maps.nls.uk). Accuracy about 1-2 m. Output:
  `data/alignments/mw_1890s_footprints.geojson`; scripts in
  `tools/alignment/mw_trace/`. The NLS licence for this layer is not
  confirmed (see "Licence" below).
- **OpenStreetMap buildings** (ODbL) in West Station Yard, fetched via Overpass.
- **ECC field survey** (Kemble and Garwood, 2011): the goods shed entry
  (TL842061) and the tunnel entry.
- **Photographs** in `refmaterial/Maldon/` (MWPlat.jpg, MW1973.jpg,
  MW1957.jpg, maldon-west-25_o.jpg, weststationgoodsshed1.jpg).
- **Dimensioned sketch** `refmaterial/Maldon/MWSketch.jpg` (not to scale).

## 1. Goods shed position: about 170 m too far north

`mw_goods_yard_control.py` places the shed centroid at E 584213.8, N 206282.
That comes from reading the 1897 plan overlay (`maldon3d/map_w.jpg`) through
the viewer's registration (E = 583925 + 0.53u, N = 206590 - 0.53v).

Three independent sources agree on a position near **E 584200, N 206110**:

| Source | Position | Size |
|---|---|---|
| Map trace (1890s footprint) | 584193, 206116 | 46 x 14 m |
| OSM "Maldon Metals", West Station Yard | 584200, 206111 | 16 x 47 m bbox |
| ECC survey grid reference TL842061 | 584200, 206100 (to 100 m) | n/a |

`weststationgoodsshed1.jpg` shows a long red-brick building with a round
window in the gable and an arcaded long side, signed "Maldon Metals Ltd".
That is the survey's description of the surviving shed. Position 584214,
206282 sits among the modern units of West Station Yard (Pizza Supreme and
neighbours), not at the shed.

The plan overlay registration is therefore not within the stated +/-25 m at
the yard end: the same registration puts the south tunnel portal about 85 m
and the shed about 170 m from the map-based positions. It may still be fine
near the road. Suggested change: rerun `mw_goods_yard_control.py` with
positions taken from the GeoJSON, and drop the +/-25 m claim for the yard.

## 2. Goods shed size: sketch figure is not the building's size

`MWSketch.jpg` gives the shed as 21 ft by 34 ft (6.4 x 10.4 m). The sketch
is plainly not to scale (the 34 ft dimension is drawn longer than 324 ft of
platform would allow at the same scale). The map footprint and the OSM
building both say about 46 x 14 m. Suggested change: use 46 x 14 m for the
building; keep the sketch's figures only as the sketch's own labels (they may
describe the shed's original bay or the loading area).

## 3. Tunnel length: 66 yards is supported; 21 m is the road width

The recent change reads 66 yards as a probable units error for 66 feet
(21 m), on the grounds that the track-hatching gap at the Spital Road
crossing is about 21 m on the plan.

On the 25-inch map the tunnel is drawn with long dashed hidden lines between
two hatched strips, not just under the road:

- south portal strip: N 206326 to 206336 (about 10 m deep);
- north strip, under the booking office and bridge deck: N 206383 to 206389;
- between the strips: about 47-49 m of dashed tunnel outline;
- outer edge to outer edge: about 62 m, against the survey's 66 yards (60.4 m).

The crossing of Spital Road (a diagonal on the map) accounts for only about
21 m of that. Suggested change: restore "66 yards (about 60 m, including the
portal structures)" in `wsw_structures.csv` and `mission-wsw.js`, and remove
the "probably a units error" wording. The survey's 21 m, if it truly appears
in the survey, could be the width of the road above.

The south portal position is also anchored by Jon's coordinates for
"1 W Station Yard" (51.725403, 0.665799), which convert to N 206328, the
south strip.

## 4. Platform length: sketch 324 ft (99 m) against map 119-125 m

The sketch labels each platform 324 ft (99 m). The earlier guess of "424 ft"
is withdrawn: it was a misreading. The traced platforms are 119 m (west) and
125 m (east) overall, with long tapered ends; the full-width part of the
east platform is about 114 m. Not resolved: either the sketch is approximate,
or 324 ft is the straight, full-height part. Suggested change: say "about
100-125 m" in text until a better source turns up.

## 5. West platform is narrow on the map, and my first statistic misled

Rechecked against the raw map at 4x. The polygon follows the drawn outline
everywhere: the left outline and the inner line next to the track bundle.
The earlier "2-3 m wide for 85 m" figure came from slicing a polygon with a
step in it; the real picture is:

- west platform: 7-9.5 m wide over the first 30 m from the road end (where
  the canopy and building sit), then a tapering strip of about 2 m for the
  remaining 75-85 m; mean width 3.7 m over 119 m;
- east platform: 9 m at the road end, then 4-5 m for the rest; mean 6.4 m
  over 125 m.

So the west platform really is drawn thin and the east one about twice as
wide. A 2 m platform is implausibly narrow, so the inner line may be the
coping line with the platform surface partly hidden among the track bundle
lines; I cannot settle that from the map. Use the traced outlines as "what
the map draws", and take 3-4.5 m as the working width for the thin sections
until a photograph or plan says otherwise. `MWPlat.jpg` shows the platform
edge but cannot give a width.

**The 1957 group photo (`MW1957.jpg`).** About 30 people stand in three or
four ranks across the platform in front of a coach, with the tunnel arch
behind them, so the view is within roughly 30-40 m of the road end. The
front rank is about 4.5-5 m wide, which puts the photographer about 5 m
away; adding the ranks (about 2 m) and the gap to the edge, the platform is
at least 7.5-8 m deep there. That is a rough estimate with no known scale in
the frame (a metre or two either way), but it fits the map's 9 m at the road
end for the east platform. It says nothing about the thin outer stretch.

Above the arch the photo also shows two upper windows (one round-headed)
and brick buttresses, with what looks like a bricked-up door between the
windows (Jon's reading). Jon's account is that these opened onto the
enclosed corridor joining the two diagonal staircases, which was long gone
by 1957. This is useful detail for modelling the booking-office block and
the stairs, and it is from Jon's reading of the photo, not from a
documentary source.

## 6. Things the new work adds that the repo did not have

- Georeferenced footprints for both platforms, canopies, station buildings,
  booking office, goods shed, signal box, dock, houses and the cutting top
  edges.
- The station is wholly in a cutting, with the platforms north of the
  tunnel (under today's bypass, just north of the roundabout) and the yard
  south of it.
- A rebuilt cutting in `maldon3d/index.html`, because the LIDAR lost it
  under the bypass.

## Licence

The footprints derive from an NLS-hosted OS 25-inch map. The NLS page lists
its own layers as CC BY 3.0, but the Essex 25-inch layer is not listed, and
the underlying OS data may carry its own terms. Map tiles are not in this
repo. The GeoJSON is original tracing by eye and carries an attribution to
the OS and NLS. Before any wider release, ask maps@nls.uk.

## Open questions

See `docs/notes/NOTE_FOR_OFFICE_CLAUDE.md`.


## Open question: a way through the tunnel (added 2026-11-08)

The 3D-world work asked whether there was a passage linking the goods yard to the platforms. The only physical link in the data is the tunnel. Jon's reading is that some thoroughfare must have existed, but there is no source for a pedestrian path inside it, so the 'footway' in the VR packs is a labelled hypothesis (status `hypothesis`), not a finding. Evidence that would settle it: a photograph or plan showing a path, handrail, or lamp niches in the tunnel, or a note in the GER Society or Nick Catford material about how the yard and platform staff and passengers crossed.

## New evidence on the tunnel length: daylight through the arch in the 1957 photo (added 2026-11-08)

Jon points out that `MW1957.jpg` shows the shortness of the tunnel. On a close look: beside the front coach, inside the arch, there is bright sky and a hillside, i.e. you can see out of the far portal from the platform. The coach is seen at a clearly oblique angle (its windows foreshorten towards the arch). The sliver of daylight is roughly a fifth of the opening width. For a straight passage of length L seen at an angle t to its axis, the visible fraction of the far opening is about 1 - L tan(t) / width. With a 5.5 m opening and a fifth visible, L is about 4.4 / tan(t): about 9 m at 25 degrees, 16 m at 15 degrees, 25 m at 10 degrees, and a 60 m tunnel would need the camera within about 4 degrees of the axis, which the oblique view does not suggest. So the photo favours a short passage (roughly 5 to 25 m, close to the survey's 21 m) over 66 yards. Caveats: the arch might be skewed (the road crossed the line obliquely, which lengthens the along-track distance without changing the road width), the opening width is assumed, and the camera angle is an estimate. The hatched strips on the 25-inch map (62 m outer to outer) still point the other way. Status: unresolved, with this photograph now the strongest single piece of evidence for a short tunnel. The VR packs currently use the longer reading (about 63 m outer to outer); a shorter variant is easy to produce.

## Road level over the tunnel: about rail + 8 m, from the 1957 photograph (added 2026-11-09)

Measured against the coach in `MW1957.jpg` (a compartment coach is about 3.8 m above the rails): the arch crown is about 4.5 m above the rails, and the sills of the upper windows in the wall above it are about 4 m higher, i.e. roughly 8 m above the rails. The 3D packs used rail + 6.2 m (32.2 m OD) until now; they now use rail + 7.8 m (33.8 m OD). Today's LIDAR ground over the tunnel is 34.5 to 36 m OD, which includes the 1990 bypass works, so the two figures are consistent with a road level a little lower than today's. The estimate has a perspective error of perhaps +-15%.

## Spital Road crosses the line at a shallow angle (added 2026-11-09)

Tracing the road's line from the 25-inch map (the label SPITAL runs along it; centreline points at about E 583,979 N 206,336 / E 584,206 N 206,394 / E 584,267 N 206,424 in the pack coordinates), the road crosses the railway at roughly 25 degrees, not square. A road about 21 m wide crossing at 25 degrees needs a covered length of 21 / sin(25) = about 50 m along the track, which matches the hatched strips on the map (47 to 49 m between them, 62 m outer to outer) and the survey's 66 yards. So the survey's "21 m" is most plausibly the road width, and the length along the track is 50 to 60 m. The 1957 photograph's daylight through the arch is then an oblique glimpse through a skewed passage; this weakens the "short tunnel" reading recorded above. Status: the longer reading is now better supported than it was; still unresolved without a plan or section. The road over the tunnel is painted on the ground texture of the VR packs from this trace (about +-5 m).

## Single or double track at Maldon West (rewritten 2026-11-09)

I first drew the line single through the tunnel and yard, then said the 1960s photograph (`6251725966_a64ed3e516_z.jpg`) might show a third track. Both were wrong, and Jon corrected the reading: in that photograph the gap between the two sets of rails is the six-foot way between two tracks, not a track. At the tunnel mouth the 25-inch map likewise draws two sets of rails about 3.3 m apart. So the tunnel carries two tracks. South of the mouth one set curves away as the main line towards Woodham Ferrers and the other runs on straight as the yard siding. The county survey's "became double north of this point" is therefore about where the double-track main line meets the branch (the yard throat), not about the tunnel. At the peak the line was double from the tunnel north to Maldon East (stated by the survey); the LNER singled it after 1923. Consequences already applied to the VR packs: two tracks through the tunnel (arch span 6.2 m instead of 5.5 m) and the platforms, no footway (there is no room beside two tracks), yard main line and siding both drawn from the map. Still inferred: exact rail positions in the yard (read by eye from a cluttered map), the points, and what the 'footway' idea was meant to explain (the passage between yard and platforms is the track itself).

## The companionway sat on a ledge over the north arch (Jon's theory, added 2026-11-29)

Jon, after close study of the north side: the companionway between the two diagonal stairways was cut back into the structure above the tunnel, forming a **ledge** (Jon's word), with no timber supports. It was a fairly narrow walkway resting on top of the arch, and an overhang gave passengers a little more room. This replaces the two earlier model versions (a gallery hung on iron brackets in the VR packs, and a solid brick block on the road deck in the browser viewer). It also refines the "enclosed corridor over the bridge deck" reading above.

What the photographs show (my reading, from `refmaterial/Maldon/`):

- `maldon-west-25_o.jpg` (GER Society dates it to the 1920s; credit RRBI / Graham Austin collection): no post or strut runs from the corridor down over the arch. The thin pole left of the arch stops short of the corridor and may be a pipe. Under the corridor floor is a boarded or banded edge, then what may be a row of small brackets (small and dark, so **not certain**), then brick courses above the arch. The corridor face is a continuous glazed band with top-hung lights. Its shallow roof tucks under the booking office eaves, which suits a narrow lean-to walkway.
- `MW1957.jpg`: with the corridor gone, a projecting ledge remains above the arch. The wall with two upper windows stands behind it and so appears to be the corridor's inner wall. A faint arched outline between the windows fits Jon's bricked-up door.

The views support the theory but do not prove how deep the cut was. A photograph from the side, or a plan or section of Bridge 849, would settle it.

| Model value | Figure | Basis |
|---|---|---|
| Ledge floor | rail + 6.5 m | read from the 1957 photograph, about ±0.5 m |
| Upper wall set back from the portal face | 1.6 m | inferred |
| Overhang beyond the face | 0.4 m | inferred (the overhang is Jon's; the figure is mine) |
| Walkway width in total | 2.0 m | inferred, going by the stair roofs |
| Run | stair to stair | 1890s map footprints |
| Small brackets under the lip | about every 2.4 m | uncertain |

Changed to match: `tools/alignment/mw_scene.py` (walkway, ledge, set-back wall, a notch in the terrain so the road deck does not bury the ledge; the 1957 build keeps the lip, wall, windows and blocked door) and `maldon3d/index.html` (same shape; its Maldon West road level is now rail + 7.8 m like the VR packs, and its north face has moved 3 m north to the footprint's outer line, N 206389). Checked by headless renders; the VR build also ran on a scratch copy of the real LIDAR pack (as-built and 1957). The live VR tiles have not been rebuilt.

### Further photographs found (2026-11-29, links only; nothing downloaded)

| Source | What it is | Terms |
|---|---|---|
| [RailScot 37723](https://railscot.co.uk/img/37/723) | 15 July 1978, Mark Dufton: bricked-up north portal and one platform; not previously noted in this repo | no licence stated; ask the RailScot editor before reuse |
| [itsaboutmaldon railway page](https://www.itsaboutmaldon.co.uk/railway/) | two undated, uncredited photographs captioned as the Maldon West tunnel and platforms; not yet viewed, so they may duplicate ones we hold | © itsaboutmaldon.co.uk |
| [Flickr 3851333309](https://www.flickr.com/photos/stuart166axe/3851333309/) | April 1957 steam special; photograph by Herbert Springett, uploaded by Stuart Axe | all rights reserved |

Not readable: the Essex lost-railways survey PDF at esah1852.org.uk (over the fetch tool's 10 MB limit), a Historic England photo record (403) and an RCTS archive page (503).

### Open: the house in the 1973 view

Jon: the distant chimney in `MW1973.jpg` belongs to a house that still stands, with distinctive chimney and roof angles, and best seen in the oldest Street View imagery. **Not yet done**: it needs the house's location. With that, and the chimney matched to its pixel position, we get a sight line to test the portal position. One landmark alone will not fix both the camera and the arch, so a second fixed point in the same photograph, or a known camera spot, is also needed.

## Planning and construction records for the A414 bypass (searched 2026-11-29)

No drawing of the works at Spital Road or the tunnel was found online. Leads:

| Record | What it gives | Access |
|---|---|---|
| Essex Record Office [VA 3/1/2/1](https://www.essexarchivesonline.co.uk/Result_Details.aspx?DocID=561922), "A414 Maldon Bypass" | county highways video, site record May 1989 to October 1990 with before-and-after views; 18 min edit, 104 min unedited. A copy of C/DH 4/26 part 2; C/DH 4/26 part 1 includes production notes and script. © Essex County Council 1991 | no online copy or ordering detail on the record. The record does not mention the station or tunnel |
| [SI 1987/945](https://www.legislation.gov.uk/uksi/1987/945/made), [946](https://www.legislation.gov.uk/uksi/1987/946/made), [947](https://www.legislation.gov.uk/uksi/1987/947/made) (made 6 May 1987; schemes sealed 30 January 1986) | road along the disused track from Old Maldon West station at Spital Road to Fullbridge. Bridge drawings B939/S11-12, B941/SI1-2, B943/S11-12 (viaduct and two canal bridges, not the tunnel) | scheme and plans deposited in 1987 with the Department of Transport and Essex County Council, County Hall |
| [Essex Highways records](https://www.essexhighways.org/roads-and-pavements/highway-records), highwayrecords@essexhighways.org | side roads orders, compulsory purchase orders, stopping-up orders; the page does not say old scheme drawings can be requested | enquiry by email |

Not searched or not readable: the National Archives catalogue (403), the Essex Archives and London Gazette search forms.

## Model changes, 12–13 December 2026 (peak era, 1889–1939)

Fitted against the 1939 platform-side photograph (GERS, Graham Austin collection, private study) and the 1910 booking-office photograph, with the 1890s OS 25-inch map taking precedence over the BR-era sketch.

1. **Layout is map-true.** The stair footprints and the booking-office forecourt follow the 25-inch map. An earlier 4.6 m shift made to chase one photograph was reverted.
2. **Booking office.** Roof now spans the walkway and ends at the tower; chimney moved toward the hipped (east) end; the half-timbered gabled bay on the road side is restored after the 1910 photograph.
3. **Tower.** About 3.8 m square, gabled on both outer faces, arched paired windows, stone string courses, sited at the head of the west stair. Its base is carried down to the lowest ground around it.
4. **Covered stairs and corridor.** Rebuilt with boarded sides, glazed upper panels and a slate roof; canopies on the platforms are inferred, not photographed (the 1939 view shows only a glazed lean-to on a platform building).
5. **Nothing floats.** Every footprint building has a foundation skirt at least 3 m deep; `MW_AUDIT=1` prints cells where geometry hangs above the carved ground.
6. **No trains or crowd** on the line unless `MW_STEAM_SPECIAL=1` is set.

Found in Muse's source pack (13 Dec 2026), not yet applied: the tunnel is 66 yards (about 60 m; the survey's "21 m" is a conversion slip), the south portal is blue engineering brick with stone coping, the Station Master's house (Nos 103/101 Spital Road) has two gables and a central chimney, and the railway cottages (Nos 107/105) have rendered upper storeys and three gables. Maldon Archive photographs MA-081, MA-092 and MA-124 are to be used as views to match; they are watermarked study copies and are not in this repository.

## 2026-12-13 — fitting to the 1910 photograph (ES-5649) and related changes
- Tower: the 1910 photograph shows no tower beside the booking office. New `MW_ERA=1910` variant omits it (output pack `spec_1910`); date the tower was added is unknown. Whether it held a lift is unknown (no source).
- Booking office, 1910 variant: length 13.2 m, extended to the west (free gable end with window and a small doorway at the west end of the road front); default era length 11 m. Eaves raised to 2.9 m above the forecourt (road level), ridge about 7 m, steeper pitch (rise up to 4.4 m). Gabled road-side bay sits at the east end, bay roof now joined to the main roof with valleys. Camera fitted by eye: (253, 331, 36.0) looking at (262, 358, 35.8), fov 44.
- Walkway: solid brick rear added (1910 photograph).
- Still wrong against the photo: the covered east stair shows over the office where the photograph shows open sky; forecourt apron and the low brick road wall not matched; south portal bank is a heightmap wedge across the arch.
- Maldon West: a touch editor was added for hand edits and photo matching (private, local only).

### 2026-12-13 (later): 1910 bay and east stair
- 1910 era only: the gabled bay was ~1.6 m too far east and too narrow against ES-5649. Now 6.4 m wide (half-width 3.2), centred 5.4 m west of the east end, apex 1.8 m above the main eaves (was 2.4). Overlay at camera (253,331,36.0)->(262,358,35.8), fov 44 now coincides with the photo's bay.
- 1910 era: the covered east stair is left out (photo shows open sky where it would be). Its true 1910 position is still unknown.
- Forecourt ground flattened to road level in front of the office. Chimney cap sits on the stack.

### 2026-12-13 (evening): booking office width (non-1910 eras)
- MW1957.jpg: the office is only about as wide as the tunnel opening (6.2 m span), centred on it. Now 8.0 m along the face, centred on the tunnel axis (was 13.5, then briefly 19). Jon's call, with the pre-1938 photo's long roof-to-tower reading set aside. Tower stands beside it, linked by the corridor.
- Roof tiles now map along each roof face (courses parallel to the eaves).
- Correction to the above: the traced 25-inch footprint of the booking office (tools/alignment/mw_trace/mwfeat.py) measures 9.2 m across the portal face (u -5.7 to +3.5, west +) by 10.7 m deep (behind the face), centre ~1 m east of the tunnel axis. Non-1910 eras now use exactly that (was an 8 x 9 m guess). 1910 variant unchanged.
- Tunnel: the bore is now carved through the heightmap end to end and the earth wedge across the south arch is gone; the vault lining is double-sided (seen from inside); a grass skin at original ground level covers the bore from the air; objects (garden walls, fences) are placed on the original ground so nothing stands inside the tunnel. A fly-through frame check shows track, vault and daylight at the far end.
- Booking office layout (Jon's reading, 2026-12-13): office sits between the two diagonal stairs; the stair tops face a brick wall that runs either side of it. The set-back wall at the north face now has thickness, a plinth and a stone coping either side of the office (non-1910 eras). Not yet checked against a photo or plan.
- Booking office centred on the tunnel axis (u -4.6 to +4.6) at Jon's instruction; the traced map footprint sat ~1 m east of centre.
- Ground over the tunnel smoothed (gaussian blend within 20 m of the tunnel), portal banks eased (0.75 slope), cover skin widened to ±6.6 m and run end to end with a darker 'turf' texture so no gaps show. Bore still holds only rails.

## 2026-12-14 (Jon): portal, stairs, office, road, signs

- North portal: cutting floor widened (flat to |u| 8.6 then 0.9 slope) so the face meets level ground; no triangular wedges beside the arch.
- South portal: yard tracks now built over all four tiles, so the rails run out of the southern mouth and link up.
- Platform nameboards: border inset and text fitted (no cropping).
- Signal box: footing, boarded gables, glazing on both ends, flush nameboard.
- Covered stairs: real steps (risers and treads) on every flight; the walkway roof, glazing and rear wall now run only between the two stairs, so each stair's roof rises through to the walkway floor instead of being buried under it.
- Booking office: wall base dropped to the arch crown level; brick skirts follow the real ground down on the road-side and flank edges; solid brick base under the road-side bay.
- Spital Road: pavements removed (no kerbs, no pavement strips); painted road width cut to the carriageway (5.6 m); forecourt paint keeps 1.2 m clear of the office footprint so it no longer clips the corner.
- Platform benches: each is now placed only where its whole footprint is on the platform (nothing overhangs the edge); a bench with no room is dropped.
- Track: the sideways shift that fitted the rails between the platforms north of the portal now eases in over 45 m instead of 8 m (it read as a bend at the northern mouth; no evidence of one). Sleepers are now solid timber blocks every 0.7 m, standing proud of a raised ballast shoulder with sloping edges.
- West Station Yard access road: re-read from the warped 1890s 25-inch map. It leaves Spital Road at the junction (y~186), keeps outside the embankment loop, rounds its foot and runs straight down the west side of the goods shed to its door. The road was previously laid twice (z-fighting) with stray retaining-wall bits; now laid once, open earth road, 3.6 m wide.
- Track vs platforms: the rail centre now eases over from 40 m inside the tunnel and is clamped so the sleeper ends keep 0.3 m clear of both platform faces (no platform overlies a sleeper); smoothed so the rails run straight, no jog at the northern mouth.
- Walkway and stairs: the horizontal walkway now runs only between the two stairs and joins them (no stair roof through it, no stairwell obstructing it); the inner wall of each stair's top flight is open for its last 2.6 m where the walkway joins; the top tread is flush with the walkway floor. Every flight has the same number of equal risers and treads (no trip hazards).
- Walkway depth 2.2 m, half of it (1.1 m) overhanging the tunnel mouth on curved iron brackets (Jon); the ledge behind is 1.1 m instead of 1.6 m, so the booking office moves 0.5 m north.
- Booking office chimney: moved hard over to the east (looking north, right-hand) end of the ridge, 0.55 m in (was 3.3 m in), per Jon and the pre-1938 platform photograph.
- Walkway roof is now glazed with white glazing bars (Jon's recollection; the photograph shows glazed stair roofs and side glazing, the walkway's own roof is not clearly visible).
- Walls (Jon: consistent brickwork): the Spital Road parapets are now unbroken runs (short gaps closed, stubs dropped) in one blue engineering brick, and the platform back walls use the same brick. The wall round the house plot is the same red brick as the house, with matching piers, and its carriage gate is now a pair of black iron gates between the two southern piers. Gate position, gate design and the wall brick are all inferred.
- North portal, after a post-closure photograph (watermarked, source and date unknown; shows the closed-down station): the walkway back wall now has one round-headed window left of centre (looking south) and a small square window to its right, and no doorway; stone quoin strips run up each end of the portal wall. The photograph also shows a diamond-lattice grille and boarded doors at the far end of the tunnel: not modelled (may be post-closure). Window sizes and positions read from the photograph (about 38 px per metre at the arch).
- Tunnel track: the sleepers and ballast of the east road reached 3.13 m from the axis and the ballast shoulders 4.3 m, past the bore walls (3.1 m). Inside the tunnel nothing of the track bed now extends beyond 2.95 m, and the track shift towards the platforms only starts once the track is out of the north mouth. 1910 era removed from the public viewer.
- Stairs and walkway: the two covered stairs were about 6 degrees off square to the portal face, so their inner sides met the walkway ends with gaps of up to 0.65 m. Each stair is now squared to the face (top end kept in place, foot moves up to 1.3 m sideways), so its inner side lies exactly in the plane the walkway ends on. Iron brackets are no longer fitted over the arch opening and its ring (they hung in front of the crown).
- Track: all sleepers are now one length (2.2 m) and one spacing (0.8 m), placed on a continuous line along each track so the spacing no longer restarts at tile seams. The two yard tracks leaving the south portal now start exactly where the tunnel tracks end, on the same line and heading (the west one had a 0.5 m step and a 10 degree kink), easing into the map line over 45 m. The tunnel-wall pull-in now touches far fewer vertices.
- Booking office: a gravel forecourt now runs the full width of the office front out towards Spital Road (draped gravel mesh, pale buff stones, cut back 3.4 m from the road centreline so the road stays clear; same colour painted into the ground texture beneath).
- Platforms and track: the tracks were straight, so both platform faces now follow one straight line fitted through the middle of the traced platforms (straighten_platforms in mw_scene.py; MW_WOBBLY_PLATFORMS=1 restores the traced wobble). Faces sit at equal clearance either side, back edges keep their traced width, the wide section by the stairs moves with its face. The track runs on the same straight line and eases back onto the map axis over 45 m beyond the platform ends (was 8 m).
- Sleepers and rails: the ground in the cutting was cut exactly to rail level and poked through the sleepers, so the bed under the tracks (within 8 m of the axis) is now dropped 0.30 m. Sleepers are 0.15 m thick, tops 0.10 m above rail datum, bottoms 2 cm into the ballast; rails sit on the sleeper tops (head 0.26 m). The ragged sleeper edges in the tunnel were the ballast bed and sleeper undersides sharing a surface; embedding fixed it.

## 2026-12-15 lamps, name boards, walkway depth, walk-through office (Jon)
- Platform lamps and "Maldon West" boards are now placed from each platform's own cross-section (back edge), so none stands in the track or buried; boards face the track on two white posts, painted back.
- Name-board texture: thicker inset border, lettering smaller so it never touches the border.
- Covered walkway deepened (BACK/OVER 1.1 -> 1.5 m); brick rear wall kept, with a doorway into the booking office.
- Booking office is now a hollow shell: 0.35 m walls, timber floor at road level, doorway from the walkway (six steps up inside) and an open doorway to the forecourt at the west end of the road front.
- Viewer: horizontal wall collision (knee and chest rays), double-sided solids.
- Corridor ends: square brick wall at each end with an open doorway opposite the head of each stairway (Jon, 2026-12-18).
- Door added in the tower's walkway-facing wall at walkway floor level (Jon, 2026-12-18).
- Tower moved 1.3 m so it butts against the east stairway (TOWER_IN 0), giving the connecting door (Jon, 2026-12-18).
- North portal: blue-brick face continued down into the ground, side returns along the cutting, spandrel to the ledge; walkway iron brackets shortened (hang 0.5 m, was 0.98 m) (Jon, 2026-12-18).
- Naming (Jon, 2026-12-18): the horizontal walkway is the GANGWAY: a square brick-ended cuboid with a mostly flat glazed roof (now 0.2 m fall, was 0.7 m); the diagonal stairways connect to its ends and do not break through the roof; open doorway in each end wall opposite the stair head.
- RULE (Jon, 2026-12-18): every doorway reaches the ground. Booking office road-front doorway: plinth now stops at the opening, stone threshold step runs from the ground to the sill.
- Booking office: no window may overlap the road-front doorway; the side door now has a stone landing and steps down to the real ground. Gangway roof glazing bars now follow the roof glass slope exactly (rule: glass panels run parallel with all window struts) (Jon, 2026-12-18).

## 2026-12-18 fit to the pre-1939 photograph (maldon-west-25_o.jpg)
- Camera refitted to the tower corners and the arch crown (tools/alignment/fit_photo_25o.py): camera (219.2, 398.1, 43.9) looking at (247.8, 371.7, 35.0), fov 27.7, rms 11 px. Overlay on the photo now coincides for tower, office roof, chimney and stair lines.
- Office roof: the pre-1938 photo shows a moderate pitch, rise about 2.9 m (was 4.4 m, which stays for the 1910 variant); stack shortened to match.
- Gangway/ledge: against the tower and the arch, the photo has the gangway about 1.8 m higher than modelled and about 1.4 m of brick between the arch crown and the gangway underside. Jon chose to raise the ledge: LEDGE = D0 + 7.5 (was 6.5; MW_LEDGE_UP). Tower eaves and office eaves kept at their old absolute heights. Residual: gangway still about 0.5 m low in the overlay; not raised further because the ledge would then reach road level.
- Not yet matched to the photo: tower windows (photo: rectangular, six-pane sashes; model: round-headed), tower base arches, stair glazing detail.

## 2026-12-18 post-WW2 photograph of the north portal (from EANI email, "Maldon West - Post WW2"; Transport Library watermark, local reference only, not for the public repo)
- Shows: stairs and platform buildings demolished (a stair frame and rubble remain), the gangway still standing as a pale clad box with a window band, the tower no longer there, office roof with the stack at the east end, plain arch ring.
- Camera fitted by tools/alignment/fit_photo_post_ww2.py (poorly conditioned: all landmarks lie in one plane; the arch and gangway ends agree, roof height does not).
- Arch ring, span and gangway length agree with the model. The gangway was about 1 m too deep: lip lowered to 0.5 m under the floor (was 1.1) and ledge set at D0 + 7.2 (was 7.5 on 2026-12-18 earlier, 6.5 originally). Office and tower keep their old absolute heights.
- Office roof (Jon: reshape): plain gable at both ends for the default era (the 1910 variant keeps the hip), stack on the east gable. Open question: in the 1920s photograph the roof's east end looks about 2 m shorter than the map footprint allows.
