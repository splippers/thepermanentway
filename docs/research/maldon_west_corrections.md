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

## 2026-12-18 Spital Road re-aligned to the 1890s map
- The road centreline (SPITAL_CTRL in mw_scene.py) ran along the east edge of the road band, up to ~9 m out near the tunnel and bowing away from the map's straight crossing. Re-read from gridded crops of the warped 25-inch map as the middle of the band between its outer boundary lines (21 points), checked by overlaying the painted road on the map.
- West Station Yard access road start moved to leave the new road (it started ~6 m east of it).
- Invented cottages (101-107) and the forecourt are placed relative to the road, so they moved with it; not re-checked against any evidence.
- Viewer: covered-walkway spawn moved inside the gangway (floor 33.26 m; z 37 would have landed on its roof); Spital Road spawn moved onto the new centreline. Added a Then/Now slider (1889 <-> today's LIDAR surface, tools/alignment/mw_modern.py).

## 2026-12-18 re-reading of the post-WW2 north-portal photograph (corrects the entry above)
- The gabled block at upper right IS the tower (gable width about 2.7 m, same as the model); its apex is about 0.6 m lower than modelled: tower eaves now LEDGE + 5.3 (was 5.9). The stripped state shows the stairs as bare timber frames (not gone) with glazing and roofs removed.
- Office stack: slimmer (0.6 m along the ridge) and flush on the east gable, as the photograph shows (thin and tall at the gable corner).
- Seen but not applied (era differences, not 1889): gangway front is boarded below a continuous window band; its stair ends are boarded sloping casings; platform buildings are brick shells.
- Doubtful: the model's red brick piers either side of the arch are not distinguishable in the black-and-white photograph (the arch wall reads uniformly dark with a lighter ring). Left as they are until the better scan.

## 2026-12-18 roofs and glass (Jon asked whether the gangway really had a glass roof)
- Evidence: the pre-1939 photograph (maldon-west-25_o) shows the STAIR roofs glazed with glazing bars; no photograph shows the gangway roof from above. The glass gangway roof was an inference from the stairs.
- Changed: gangway roof is now solid low-pitch slate (inferred); glazing bars on it removed. Stair roofs stay glazed.
- Tower eaves lowered again to LEDGE + 4.6 (post-WW2 photograph: apex 2.4 m above the gangway top); arch ring of pale voussoirs (0.55 m, stone assumed) added to the north portal.

## 2026-12-18 Spital Road re-check, yard access road (WSY), front wall
- Re-overlaid the whole Spital Road spline on the warped 1890s 25-inch map (high zoom, 10 m grid). Route sits inside the mapped road band along its length; three control points nudged ~2 m east where it hugged the west edge near the tunnel (300 m, 347 m, 385 m).
- West Station Yard (WSY) access road re-traced: it now starts on Spital Road with a flared mouth (~13 m wide, narrowing to ~4 m over 22 m, per the map), centre-line re-read from the map and smoothed. Previously it began 3-4 m short of the road. The map also shows a hairpin spur from this road up to the W.M yard (east side); NOT modelled yet.
- Station Master's house front wall and its piers: now blue engineering brick, like the wall that runs down to the yard entrance (Jon).

## 2026-12-18 (later) stairs, doorways, booking-office road front
- Stairs: each stair runs straight out from the north face; its head meets the set-back brick wall at w = -1.5 (u -10.84..-7.17 east, 6.29..8.95 west). A doorway is now cut in that wall facing each stair head (1.2 m wide, 1.85 m high, stone jambs and lintel, plank door set back; closed on the road side). Position and door detail INFERRED from Jon's description; no photograph shows them.
- Stair side windows and the gangway windows now use dark glass (new 'dglass' material): the interior reads black in the 1920s photograph; the baked pale glazing bars on the old glass gave a wireframe look. Roof glazing stays pale.
- Booking-office road front after ES-5649 (1906/1910): four notice boards (between door and bay, either side of the bay window, a two-panel board at the east end); bracket lanterns at the west corner and right of the bay; bay window has dark glass, a transom and sash bars; the west gable is boarded (lighter than the brick) with a tall narrow window under the ridge; a tall narrow window in the west end wall. Posters' text and the lantern design are not legible in the photograph.
- Hairpin spur added: leaves the yard lane at about (231,143), loops round the east side of the embankment to the W.M yard (about (249,180)); 2.8 m earth track, centre-line read from the 25-inch map; surface and width INFERRED.

## 2026-12-18 (night) booking office as a T, gangway roof, stairs abut
- Booking office footprint was 10.7 m deep; the 25-inch hatch below the gangway band is about 6.8 m (Jon: "way too deep"; "forming a T"). Office is now 9.2 m wide x 6.8 m deep and abuts the gangway's rear wall directly, no connecting section (Jon). Gangway = crossbar, office = stem.
- Gangway roof now runs the whole length of the brick wall, from the tower to the far end of the far stair (Jon). Slate courses on shallow roofs now follow the eaves (UV rule widened from |nz|<.97 to <.9995) so tiles no longer run across the slope.
- Both stairs are slid out (+2.8 m along the face normal) so each head meets the front edge of the roof and nothing overlaps; a timber landing with two posts fills the space under the roof in front of each stair-head doorway (Jon: "the stairs must abut the gangway").
- Side door of the booking office is skipped where the ground falls away: its steps had grown into a 15 m wedge down to the track (Jon: "weird wedge on the track").
- New era builds (not yet in the viewer): MW_ERA=1953 (decayed: west building roofless, east roof patchy, stair glazing gone, corridor panes broken; INFERRED from Muse's brief on MW-H09), MW_ERA=1973 (rails lifted, 1957 reductions, grille across the north arch from MW1973.jpg; scrub to be added in the viewer), MW_ERA=1957 with MW_STEAM_SPECIAL=1 (J67 68628, coach, crowd).

## 2026-12-19 (Jon): the two stairwells were identical mirror images
The traced footprints differed (west 2.66 x 11.88 m, east 3.68 x 12.81 m). mw_scene.py `SQ` now gives both the mean width and length (3.17 x 12.35 m) and the west stair's head position on the portal face; the east stair is the west one reflected about the line midway between them (the open inner wall of the top flight already faces the walkway on each).

## 2026-12-19 (Jon): stair steps run perfectly to the gangway, no trip hazards
Audit (MW_STAIRDBG prints it): 12 equal 0.1761 m risers in each of the three flights, landings flush with the last tread, top tread = gangway floor (LEDGE+0.06). Removed the 5 mm cream nosing that stood proud of every tread. With the mirrored stairs both heads now stop exactly at the gangway landing edge (the east head used to stop 0.4 m off).

## 2026-12-19: nothing unsupported (stair roofs, gangway ends, booking-office gables)
Jon: stair roofs floated, gangway ends open to the weather, booking-office gable-end roof unsupported; "use the photos to line things up".
- Stair roofs: roof underside now rests on the wall head rail on every flight (ROOF = WTOP + .06; walls and roof step up .12 m together at each landing). The old design left the roof 0.1 to 0.6 m above the walls. A deep timber header on two posts carries the roof edge over the open inner wall of the top flight, and a header closes the foot of each stair. Checked against maldon-west-25_o.jpg: roof steps up at landings, glazed over boarding.
- Gangway: both outer ends closed (boarding, glazing, frieze up to the roof, edge posts).
- Booking office (revised after Jon: 'ridiculous'): compared with ES-5649 and the pre-1938 platform photograph using the Studio photo overlay. Roof pitch is now steep in every era (.92 of the half-span, capped 4.4 m; the old .52 default was far too flat). Gable ends sit on the wall plane with the roof overhanging them (they were plates floating at the roof edge), tile-hung dark instead of cream, with a bargeboard along each rake. The bressummer and brackets I first added were removed.
- Still to line up with photos: 1938/1957 era variants of the gangway end and the tower; the dark arcade under the road-side eaves in ES-5649.

## 2026-12-19: booking office fitted to the photographs (landmark solve)
- Method: solved the ES-5649 camera by least squares from six landmarks (bay apex and eaves, chimney top, west ridge end, west corner), saved as the photo's camera in photos.json. Residual ~15 px, so what is left is real geometry error, not camera error.
- Findings and fixes: road-side gable bay was ~13% too wide (half-width 3.2/2.6 now 2.8 in every era) and its apex ~0.5 m too low (apex 2.2 m above main eaves; was 1.8/2.4); 1910 hip shortened (30% of half-span, max 1.5 m) and the stack stands on the hip, 1.7 m further east than before, base carried down into the roof so it cannot float.
- Overlay check: ES-5649 (1910 era) matches on roof, bay, chimney, west doorway; maldon-west-25_o.jpg (default era) matches on ridge height, stack, gable against the tower, tower edge.
- Studio gotcha: era builds need the era in the URL query (POST /api/job?era=1910), not the JSON body; without it the 1910 pack silently stays stale.

## 2026-12-19: forecourt, eras in Studio
- Forecourt: the gravel apron flared 6 m each side towards Spital Road; now a modest 2 m flare (ES-5649 shows open ground running straight out to the road; the 1890s map shows only fences either side, no surfacing).
- "Arcade under the eaves" in ES-5649: on closer reading this is the road-front wall in deep shadow with posters pinned to it, not a recess. Posters are already modelled; shadow is lighting, so no geometry change.
- Studio now has eras 1953, 1957 and 1973 as well as 1889 and 1910 (built with POST /api/job?era=NNNN; a new era also needs pack/eraNNNN/MANIFEST.json copied from era1910 and baked/eraNNNN seeded, or the bake step fails). MW1957 and MW1973 photos tagged with their era so Studio switches to them.
- 1957 photo camera refitted by eye (arch scale); not yet landmark-solved because the crowd hides the platform edge.

### 1910 chimney re-fit (2026-12-19)
After the era-1910 rebuild the stack sat about 1 m east of ES-5649's. `_off` for the hipped (1910) roof changed from +.15 to -.85 in `rich_office` so it lands on the photographed stack. Default era unchanged. Studio rebuild needs the `X-Studio: 1` header on POST /api/job.

### 1957 and 1973 cameras; 1973 north portal (2026-12-19)
- MW1957: refitted by overlay to cam (262.5, 380.5, 28.6) -> (249.4, 365.4, 30.6), fov 40. Arch crown, string course and left jamb agree.
- MW1973: shows bare masonry about 1.5 m over the arch crown, no building. The 1973 build now drops the booking office, tower, corridor and stairs, caps the portal wall at ROAD-.5 and omits the window openings. Camera by overlay: cam (262, 445, 30) -> (258, 365, 25.9), fov 20.
- Possible issue still open: the 'House north-west of the yard' sits to the right of the arch in the 1973 overlay, while the photo shows a white gable house further right and higher.

### 1953 view (MW1953.png, Transport Library watermark; 2026-12-19)
Source: tpw/refmaterial/Maldon/maldon-west-north-portal-post-ww2_eani.png (copied into the Studio pack as MW1953.png). Shows both platform buildings demolished to low broken walls, no canopies, stair frames bare, glazed corridor still on the ledge, office roof and chimney behind. Era-1953 build now cuts the platform buildings to rubble walls (west 2.0 m, east 1.6 m, annex 1.4 m) and removes the canopies. Camera by overlay: cam (262, 430, 27.7) -> (253.9, 368.5, 32.0), fov 28.1. Open: the model's east building sits nearer the camera than the ruin in the photo (footprint or camera distance).

#### 1953 re-fit, later on 2026-12-19
- Camera now at track level: (244, 430, 27.0) looking at (251.8, 363.5, 32.0), fov 27.3. Studio had been clamping photo cameras that look upwards (fixed in tools/studio/web/js/60-annotate.js); the 1957 camera was fitted under that clamp and needs re-checking.
- Ledge (companionway floor) lowered 7.2 -> 6.6 m above rail level for every era (MW_LEDGE_UP); other eras need a recheck.
- 1953 only: platform lamps removed; ruin walls 2.6 / 2.4 / 1.6 m; tower tucked in 2.4 m and lowered (TE = LEDGE + 3.3).
- Office: Jon ruled (2026-12-19) it is the SAME roof in every era, seen from a low angle, so the 1953-only office changes were reverted. With the shared office the 1953 overlay is off: ridge ~18 px (0.9 m) high, eave ~13 px low, roof ~55 px (about 3 m) too wide, chimney top 22 px high. Open: either the 1953 camera distance/height, or the shared footprint (9.2 m from the 25-inch map) is a little wide; needs a ground-level photo to settle.
- Decision (Jon, 2026-12-19): keep the shared office in every era. The 1953 photo's roof reads about 30% smaller than the model's against the arch scale (width and rise); left as a known residual, not a per-era tweak.
- Track is straight (Jon, 2026-12-19, from the 1953 photo): confirmed. The model axis is one straight line (dx/dy = -0.246) for 150+ m south of the tunnel, and the rails in MW1953.png vanish at a bearing within 0.2 degrees of it. The earlier "the line curves" notes were wrong.
- Both platforms butt against the tunnel portal face (Jon, 2026-12-19, from the 1953 photo). The traced west platform stopped at y 372, about 10 m short; butt_platforms_to_portal() in mw_scene.py now carries it on along its own face line to the portal face with a square end. East platform already met the face. All eras.

## 1953 gold-standard fit, 2026-12-19 (late)
Jon: MW1953.png is the gold standard for the tower, booking-office roof and stairways. The earlier camera was wrong (arch crown 13 px out, stairs and office not registering), so the camera was re-solved from the arch (crown 31.0 m, springs 27.9 m) and the four rails: camera (244.4, 431.0, 27.0) looking at (251.4, 365.1, 31.84), fov 27.3.
Read through that camera onto the portal-face plane (u along the face, east +, 0 at the arch centre):
- Stair centres about 5.5 m east and 6.2 m west of the arch centre (the model had them 8.8 and 7.9: stairs were about 5 m too far apart).
- Booking office eave ends u = -3.7 .. +2.9 (about 6.6 m, the model had about 13 m); eave about 2.7 m above the ledge, ridge about 5.2 m above it; footprint depth 5.2 m, so the roof pitch reads true. Shared by every era except 1910 (ES-5649 still to be re-checked).
- Brick tower centred at u about -9.1, apex about 37.8 m.
Code: `MW_OFFICE_U`, `MW_STAIR_UC` defaults in `mw_scene.py` (signs: the builder's own u runs west-positive; the env values are east-positive); `TOWER_IN` 1.1 for non-1910 eras.
Also: platforms centred on the straight bore axis (about 0.8 m east shift) so the track has no kink.

## 2026-12-20 gangway overhang cut to 0.5 m (Jon asked whether it overhung the track at all)
- MW1953 is almost square-on (camera about 2 m off the arch axis), so a 1.1 m lip moves only about 2 px: it cannot settle the overhang.
- 1890s 25-inch footprints, measured from the arch face (s=0, positive toward the platforms): the hatched bridge-deck block's front edge is +0.9 to -2.6 m (about +0.2 to -1.2 m between the stairs), and both stair heads sit at -0.1 to -0.5 m. So the map puts the gangway front roughly on the face line. Map accuracy 1-2 m: "small", not a figure.
- Oblique photos (maldon-west-25_o, MW1957) show a thin fascia with small brackets and a modest ledge: consistent with a small overhang.
- Changed: MW_OVER default 1.5 -> 0.5 m (gangway 2.0 m deep). Stairs follow (they are slid to meet the roof edge), about 1.0 m back toward the face. Checked against MW1953 in Studio: stairs, tower gap and glazed band still fit. All five eras rebuilt locally; viewer data in ~/maldon-west-3d not re-copied, nothing pushed.

## 2026-12-20 gangway as a sealed brick unit (Jon's reading, NOT measured; switch back with MW_GANGWAY_OLD=1)
Jon: treat the overhang as only what the tiny iron brackets can carry (kept at 0.5 m); the gangway is an open-faced brick cuboid with square brick ends, sitting mostly on the tunnel roof; the glazed face is sealed; stairs abut with no roof overlap and no open panels; every door reaches the ground. Rear wall: three doors and two windows (larger central door, a window either side, and one door at each end facing a stairway). End walls: west door into the tower, east door towards Spital Road ("lighting and access", Jon's reason).
- Evidence status: only the tower joining the west end is visible in the photographs. The door and window count and the east end door are Jon's inference; no photograph shows the rear wall or the east end.
- Built (1889/1953 and later eras; 1910 keeps its old layout): inner partitions removed so the stair landings are part of one unit; rear wall rebuilt with two windows (u +-2.4) and the central door; frames on the two end doors; east end brick wall with a door, a landing and 15 stone steps down to the ground (ground there is 29.5 m against a floor of 32.6 m); west end is the tower's own wall, its door moved to mid-depth of the walkway; hopper vents removed from the gangway and the stairs.
- Conflict to know about: maldon-west-25_o shows the stair hoppers hanging OPEN. "No open panels" was taken to mean closed; the photograph says otherwise for the stairs.
- The two end doors in the rear wall are the existing plank-door recesses in the upper wall (tunnel code). Their road-side closing brick is removed and stone steps now lead from each sill down to the ground behind the wall (ground there is 30.7-32.2 m against a floor of 32.6 m, so it falls away; it is not higher than the floor as first assumed). Built, but not yet looked at from behind in the Studio.

## 2026-12-20 ground raised under the booking office and gangway; 1910 sealed layout tried and reverted
- Jon: "bring the ground up to fully support the booking office and gangway - looking north there's too much of a drop to the left". Cause: the yard-formation cut (a V trench around the rails) ran under and beside the office. Sampled before the fix, the ground was 25.8-26.0 m under the office and in a pit 12-15 m west of the arch centre, against a road/office level of 33.8 m. Now: ground behind the set-back wall is raised to road level, and the strip beside the gangway and tower to the ledge level, 16 m each way along the face, with a 1 in 1.6 bank falling away; ground is only raised, never cut (MW_NO_PAD=1 turns it off). All eras. Two small dips of up to 0.9 m remain at 12-15 m west, next to the wall.
- 1910: Jon asked for the sealed layout there too. Tried; reverted, because the 1910 gangway ends sit between the stairs and the end-door steps ran into them. 1910 keeps the old layout with only the smaller overhang.
- Spital Road: one continuous spline (SPITAL_CTRL), so tile seams cannot mismatch by construction; checked sw/nw and nw/ne seams: road heights agree (54.81 and 54.83) and the pieces overlap. Only the 70 m stretch over the tunnel (x 247-290, y 296-366) is traced from the 25-inch map; there the spline runs 3-7 m inside the traced road edges. The rest is the LIDAR ridge and an inferred straight line. NOT checked: the road against the later map editions or the section in front of the station master's house that the roundabout removed.

## 2026-12-20 booking-office forecourt matches Spital Road
Jon: the forecourt/apron should be the same colour as the road, to look smoother. The apron mesh now uses the road material (was gravel) and its painted ground colour is the road's (150,138,116) instead of tan (186,170,136); it also runs to within 2.4 m of the road centreline (was 3.4 m, which left a strip). MW_FORECOURT_GRAVEL=1 and MW_APRON_CLEAR restore the old look. A darker green wedge remains between the apron and the road in 1910: that is the house-plot paint, untouched.

## 2026-12-20 Spital Road checked against the maps (no change made)
Overlaid the model centreline on the NLS OS 25-inch (1892-1914) in Chrome: it sits within about 1-2 m of the middle of the drawn road band from the south approach to the NE end of the view (south part a touch west of centre). Today's OSM Spital Road is a median 2.3 m (y 205-343) and 3.4 m (NE) from the model line, up to 8-10 m only at the roundabout, where the road was rebuilt and the stretch in front of the Station Master's house removed. Earlier "3-7 m inside the traced edges" was misleading: the traced polygon includes the forecourt. Later map editions (1:2500/1:1250 1940s-70s) NOT yet compared.

## 2026-12-20 Spital Road: centreline fixed, width varies by era (Jon's rule)
Compared with the NLS 1:1,250 A ed. (1944-75): the model line sits about 3-5 m west of that sheet's road middle (on the 25-inch it is within 1-2 m). 1:2,500 B ed. has no coverage here. Jon: keep the centreline largely consistent across maps and let the WIDTH change over time. Not yet implemented: the road is a constant 5.6 m (lay_road half 2.8) in every era, and the road paint is 5.6 m too. Needs a per-era width taken from each map's road corridor.

Implemented the same day (judgement, not measured): ROAD_HALF by era, half-width in metres: 1889/1910 2.4 (4.8 m wide), 1953 2.9, 1957 3.0, 1973 3.4 (6.8 m). Used for the road mesh and the painted road. Centreline unchanged. Terrain carve width not changed. Replace with measured values if wanted.

## 2026-12-20 forecourt, road and tunnel deck one surface (second pass)
The dark-green wedge between the booking office and Spital Road was the tunnel's turf skin (13 m wide along the bore) lying across the road and forecourt. Cells of that skin inside the traced road polygon, the apron or within road half-width + 1 m are now road material at deck level (ROAD - .05); the rest stays turf. The painted ground uses road grey (66,68,72) for the whole traced polygon plus the apron, every piece (the old code kept only the largest). The earlier tan "road" paint was never the grey the mesh shows. MW_WEDGE_GARDEN=1 restores the old strip.

## Match every photo (2026-12-20, local)
- Hopper vents: maldon-west-25_o (pre-1938) shows them hanging open on the stair landings and on the walkway band. Restored for 1889 and 1910 (were 1910 only); 1953 and later stay sealed (post-1938 photos show glazing broken, not vents open). Jon asked "match the photos. Every one", which overrides the earlier "no open panels" reading for the pre-1938 eras.
- Booking-office road front (ES-5649): gable infill plaster, studs/bargeboards dark, posters white paper in dark frames, two posts carry the gable.
- South-portal garden hedge/flower blocks removed (in no photograph).
- Tower foot (maldon-west-25_o): a round-headed doorway with a stone ring at the foot of the platform face; the earth bank beside the gangway and tower is steeper (1 in 0.7, MW_PAD_SLOPE2) so the tower's brick stands clear of it instead of being buried.
- Gangway end-door steps: thin treads on two cheek walls (were a solid block down to the ground); rear end doors the same.
- Not changed, on purpose: blue engineering-brick portal faces (Muse's source pack and Jon's 2026-12-18 direction; the black-and-white photos cannot show colour) and the 1973 houses (map footprints; the photo shows a sliver through trees).

## New 1953 photo MW-H10 (Transport Treasury, 2026-12-21, local)
- Photo from Andrew Royle via the Muse chat; copied to `studio/pack/photos/` with a first camera fit (not final) and registered in `photos.json`. Private study only.
- Shows: covered-stair glazing gone (bare tread skeleton), corridor boarded with a broken glazed band, tower with paired broken windows, east platform building as roofless walls with arched windows and two tall chimney stacks, west building broken down with a stack, a single standing figure in the arch for scale.
- Changed in 1953: east building is now an even 3.2 m wall with window bays on the track side and two 7.6 m stacks; west building gets one stack. Stack positions are read by eye.
- Not changed: corridor cladding colour (photo is grey weatherboard), stair tread spacing, battered retaining wall behind the east building.
- (2026-12-21, Jon: the 1953 photos show the underlying original structures.) Carried into 1889 and 1910: east platform building gets the tall arched window bays on the track side, two brick stacks (positions by eye) and the dark retaining wall behind; west building gets one stack. The plain rectangular facade windows are replaced for those two buildings. All five eras rebuilt (jobs 157-161).

## New 1953 photos MW-H11 and MW-H12 (Andrew Royle, Transport Treasury, 2026-12-21, local, private study only)
- H12 (wide, unwatermarked, looking south) is fitted in the Studio at 7.3 px rms: camera [247.18, 424.39, 28.59] (east platform edge, 3.7 m east of the tunnel axis), target [254.47, 324.81, 34.19], fov 31.5. Landmarks used: arch crown, both arch feet, tower ridge.
- Real north portal position: tunnel axis at northing 365 is x = 258.2 (not 251), running 14 degrees west of north. The tower (x 247-252) is at the west end of the corridor, as before.
- Compass: looking south, EAST is on the LEFT. So H12's right-hand building (two stacks, long low wall) is the WEST building. Muse's note calls the roofless building "east"; the model's coordinates say west. Check with Jon before anything is sent back.
- West building 1953: low bayed front wall, two stacks behind the portal end (tops about level with the corridor floor). Built.
- East building 1953: the far (north) half still has a low slate roof sloping to the track-side wall, a brick gable wall at the portal end of that part, and a tall stack. The earlier "tall retaining wall" read from H10 was this roofed part seen against the bank: removed. Built.
- 1889 and 1910: both buildings now carry two stacks each (Jon's reading, matches H12); the retaining wall is gone there too.
- Not yet checked: Jon's points that the corridor base sits on the portal face, the stairs have a shallower pitch, and the platform ends ramp down to the portal. In H12 the corridor does sit on a thin cornice on the face; the stair slope in the overlay is close. H11 (looking north, both tracks curving right, bare platforms) is registered but not fitted.
- (2026-12-21, Jon: by 1953 the route between Maldon West and Maldon East was single track.) 1953, 1957 and 1973 now merge the two station roads into one line with points just north of the platform ends (the builder's NORTH_MERGE switch was only on for a non-existent era, so every era had two roads running north). 1889 and 1910 keep the double line. The station itself keeps its two roads in 1953 (MW-H11 and MW-H12 show both).
- (2026-12-21) 1953 stairs: the roof's glazing bars and fascia boards were still being built after the glazing was removed, and ran on into the corridor end; they are now skipped for the 1953 skeleton stairs.
