# Mapping likely overstory red pine

**Methods for Upper Peninsula landscapes, revised 30 November 2026**

This note describes a screening map of where overstory red pine (*Pinus resinosa*) is likely. Lidar structure, site, and a June green-up carry the map. Crowns are not hand-digitized. Where the point density supports it, emergent crowns are segmented from the lidar height model, and the rest of the canopy is scored on 10–15 m cells.

National species maps, including TreeMap, are a weak prior. They are often wrong for this problem: red pine mixed with white pine, hemlock, or jack pine, and rare shore trees copied from a plot measured somewhere else. Agreement between those maps is not treated as confirmation. Plot data, if they can be obtained, are what train the breaks and test the classes.

Sylvania Wilderness is one landscape in this method, not the only one. The same measurements run across the Upper Peninsula. The habitat rule and the class breaks change with the landscape, because red pine’s neighbors change.

---

## 1. What the map estimates

The mapped objects are of two kinds.

- **Emergent crowns**, segmented automatically from the canopy height model where a tree stands above the surrounding canopy.
- **Cells of 10–15 m** for everything else: even-aged groves, closed hemlock, hardwoods, and wetlands. Grove interiors are in this second set on purpose. In a uniform pine stand only the edge looks emergent.

Each object receives one class:

| Class | Meaning |
|---|---|
| Candidate red pine | Pine-like crown or grove, on habitat that fits the landscape group, with a weak June green-up. On outwash this class includes planted stands. The map does not claim natural origin. |
| White-pine lean | The same pine-like structure with a strong June green-up. |
| Other pine | Short, open evergreen canopy on dry sand. In the plains this is the jack pine pattern. |
| Hemlock, cedar, or bog conifer | Closed, rough, or wet evergreen canopy. |
| Uncertain | Pine-like structure on habitat that conflicts with the landscape rule, or a June green-up that falls in the middle. |
| Not a pine stand | Deciduous canopy, or evergreen canopy with no pine-like structure. |

A red pine under a taller canopy does not appear. A single red pine sharing a crown clump with white pine often lands in **Uncertain** or **White-pine lean**. Bark and branch form can separate those trees later. That review is outside this method.

Imputed basal area from TreeMap and from the Individual Tree Species Parameter maps is stored on each object as an attribute, together with a disagreement flag. It does not cast a vote that can create or remove a candidate.

## 2. Why the weights sit where they do

**The national species layers are the weak evidence.** TreeMap assigns each 30 m cell the FIA plot that looked most similar in cover, height, vegetation type, climate, and disturbance (Zimmer et al. 2026). The Individual Tree Species Parameter maps predict basal area from Landsat, climate, terrain, soils, and FIA, for conditions circa 2002. The Forest Atlas species grids are the same idea at 250 m (Wilson et al. 2012, 2013). All three were built to summarize landscapes and regions. For a mixed shore, a hemlock patch, or a pine island in a peatland, the cell often inherits the wrong plot. TreeMap is also blocky: neighboring cells share one plot, and that plot may have been measured elsewhere in the imputation zone. ITSP is two decades older than the lidar and misses harvest, planting, and fire since 2002. Two of these products agreeing means they share FIA and a similar environmental model. It does not mean the stand was seen.

**Lidar and site are the observations.** Height, openness, emergence, crown shape, depth-to-water, and wetness are measured on the tract. They still confuse red pine with white pine, because those two share dry and shore sites and both can emerge over hemlock. They do separate that pair, as a group, from closed hemlock, cedar swamp, and hardwoods.

**June green-up is the optical split between the two pines.** White pine’s candle flush is a short, bright pulse. Red pine flushes less brightly. Hemlock and cedar barely change. The signal is real where one pine dominates the pixel, and it is weak in a mixture.

**Plots are the local standard.** A modest set of plots with true coordinates and species tallies can move the class breaks onto this landscape and can show whether the June split is actually separating red pine from white pine here. They are more valuable than another national layer.

**Overall accuracy is the wrong score.** In hemlock country, calling most dark conifer “hemlock” looks accurate and still misses the red pine. Report red pine against white pine and against hemlock. In jack pine plains, red pine is common and that warning flips: a large candidate class can be the right answer.

## 3. Landscapes

Stratify with Albert’s regional landscape ecosystems (Albert 1995). Compute every tercile, quartile, and green-up break inside a landscape group, not once for the Upper Peninsula. Pooled breaks are dominated by plantations and jack pine plains, and hemlock country is then scored on the wrong scale.

Work in NAD83(2011) / UTM zone 16N for most of the peninsula, and zone 17N east of 84°W.

| Group | Where | Red pine’s neighbors | Habitat rule | A large candidate class |
|---|---|---|---|---|
| Hemlock–hardwood and bedrock | Sylvania and the western moraines; Huron Mountains; Keweenaw | White pine, hemlock, cedar. Red pine is uncommon, on shores, ridges, and thin or sandy ground. | Shore distance near the big lakes. On bedrock, depth-to-water and topographic position. Sand fraction means less where the soil is a thin mantle over rock. | A warning. The candidate set should stay small and sit on shores, ridges, and sandy inclusions. |
| Sandy outwash and plains | Kingston, Raco, Yellow Dog, Gwinn outwash, Menominee pine country | Jack pine and white pine. Hemlock on wetland edges and kettle holes. Much of this ground was planted to red pine or jack pine after the logging-era fires. | No shore requirement. Sand and depth-to-water. | Expected. Even-aged blocks are stands, often planted. The map labels them candidate red pine or other pine. It does not label them natural. |
| Peatland lake plains | Seney, east toward Tahquamenon | Pines on sandy islands and beach ridges in cedar, spruce, and tamarack. | The wetland mask and depth-to-water. | Should sit on the islands and ridges. Candidates spread across the peat mean the wetland flag failed. |
| Limestone east | Garden Peninsula, Stonington, toward the Straits | Cedar glades and hardwoods on the rock. Red pine mainly as a scatter in jack pine on outwash, as near Rapid River. | Pine ground uses the plains rule. The rest uses the cedar and wetland rules. | Only on the outwash. |

Shore distance enters the habitat score only in the hemlock–hardwood group, and only near the big lakes. It raises both red pine and white pine. It is there to down-weight the hemlock matrix, not to separate the two pines. Record the choice in the run log.

June comes later on the Lake Superior shore than inland or along Lake Michigan. Because breaks are computed inside the group, a late flush is judged against its neighbors. A single June date for the whole peninsula will make lake-cooled white pine look like red pine.

## 4. Data

| Dataset | Grain | Role |
|---|---|---|
| USGS 3DEP lidar point cloud and bare-earth DEM | project-dependent; about 5 points m⁻² in the 2019 Gogebic collect; statewide Quality Level 2 as the floor | Canopy height model, crown segmentation, cover, emergence, roughness. Depth-to-water, wetness, and radiation from the bare earth. |
| NAIP, leaf-off year if one is archived | about 0.6 m | Preferred evergreen mask. |
| Sentinel-2 or Harmonized Landsat and Sentinel-2 | 10–30 m | Evergreen amplitude if leaf-off aerial imagery is missing. June-minus-August green-up. |
| gNATSGO or POLARIS sand fraction (Chaney et al. 2016); SSURGO if needed | 30 m, or polygons | Sand and drainage. Continuous fraction is preferred. |
| National Hydrography Dataset | vector | Channels for depth-to-water, shore distance, open water. |
| National Wetlands Inventory | vector | Bog and swamp mask. |
| Albert regional landscape ecosystems (Albert 1995) | subsections | Groups for breaks and habitat rules. |
| Plot data, if obtained | plot | Training and assessment. See section 10. |
| State or national-forest stand exams, where they exist | stand | Optional local type. Stronger than TreeMap, still checked against the lidar. |
| TreeMap, preferably 2023 (Zimmer et al. 2026) | 30 m | Weak prior. Attribute only. |
| Individual Tree Species Parameter basal area | 30 m, circa 2002 | Weak prior. Attribute only. Dropped where disturbance is recorded after 2002. |
| Forest Atlas species basal area (Wilson et al. 2013) | 250 m | Regional context, read at native resolution. |
| LANDFIRE existing vegetation | 30 m | Forest mask and disturbance flag. |
| National Forest Type (Ruefenacht et al. 2008) | 250 m | Regional context, read at native resolution. |

PRISM and Daymet are already inside the imputed maps. They are not added again.

Confirm lidar density and flight dates for each 3DEP project. Area-based metrics need on the order of 2 points m⁻². Crown segmentation of emergent trees is worth doing near 5 points m⁻² and becomes a coarse guide at the Quality Level 2 floor. A late-May flight in the Upper Peninsula is often before full hardwood leaf-out, which makes conifer crowns easier to separate. A midsummer flight fills in sugar maple and basswood; segment it more cautiously, or mask it with the leaf-off evergreen layer.

Leave TreeMap, ITSP, Forest Atlas, and National Forest Type at their native grain. Do not resample them onto the crown layer or onto a 1 m grid. A 30 m imputation painted at 1 m is the same guess in smaller squares.

## 5. Resolution

**Habitat surfaces are computed at 1 m** from the lidar bare-earth DEM. Depth-to-water, wetness, and radiation vary over a few meters on a shore or a pine island. A 30 m cell blends a dry ridge with the cedar at its foot. Sample the 1 m surfaces at the crown peak, or take the mean inside a 10–15 m cell.

**Emergent crowns are objects.** Build a 1 m pit-free canopy height model (Khosravipour et al. 2014). Find local peaks that stand above a smoothed canopy, and segment a crown around each peak. No one draws these outlines. At about 5 points m⁻² a large emergent crown holds a few hundred returns. That is enough for height, crown area, and a simple flatness measure: the height range within the upper part of the crown. A broad, flatter top is the pine form. A narrow, conical top is the cedar and spruce form. It is not enough to tell red pine bark from white pine bark, or to trace branches. Closed hemlock fuses into blobs. Leave it as a canopy surface on the 10–15 m grid.

On steep ground in the Keweenaw and the Huron Mountains, segment from height above the bare earth, and drop objects that follow the slope instead of a crown peak.

**Grove and matrix cells stay at 10–15 m.** Default is 15 m. Metrics are the 95th percentile of height, the fraction of first returns above 2 m, emergence (cell height minus the mean height in a 1 ha neighborhood), and the standard deviation of return heights above 2 m.

**June green-up stays at 10 m,** the Sentinel-2 grain. A crown wears the green-up of the pixel it falls in. It does not receive a 1 m phenology.

The optional 30 m summary counts emergent crowns and averages cell classes, for comparison with stand maps. It is a roll-up, not the working grain.

## 6. Habitat

Standardize each variable inside the landscape group (subtract the mean, divide by the standard deviation), with the sign set so pine ground is positive: drier, sandier, more illuminated.

**Depth-to-water.** Cartographic depth-to-water from the lidar DEM, following White et al. (2012), with channels and waterbodies from the National Hydrography Dataset. Larger depth-to-water scores positive.

**Wetness.** Topographic wetness index from the same DEM. Use the inverse, so wet ground scores negative.

**Sand.** Percent sand from gNATSGO or POLARIS. On the moraines, map units are often complexes, and fragipan soils support both hemlock and hardwoods (Pastor and Broschart 1990; Bockheim and Jordan 2004), so a single series name will not draw the pine map. On bedrock groups, down-weight sand and keep depth-to-water and topographic position.

**Radiation.** Clear-sky growing-season radiation from the lidar DEM.

**Shore distance.** Inverse distance to NHD shoreline, and only in the hemlock–hardwood group near the big lakes.

Split the group into thirds of the mean standardized score: upper third pine habitat, middle third intermediate, lower third poor. The thirds are a starting point. Plots move them (section 10).

**Wetland conifer flag.** A cell or crown in a National Wetlands Inventory palustrine wetland whose 95th-percentile height is in the lower quartile of forested objects in the group. These are spruce, tamarack, and cedar swamps. They are classed **Hemlock, cedar, or bog conifer** before any pine rule.

## 7. Canopy

**Evergreen mask.** Prefer leaf-off NAIP. Deciduous crowns are bare; evergreen crowns stay green. Set the greenness break at the valley between those two peaks in the histogram. An object is evergreen when at least half its area is above the break.

If no leaf-off year is archived, use the summer-to-winter NDVI drop from Sentinel-2 or Harmonized Landsat and Sentinel-2. Evergreen canopy has a small drop. Set the break from hardwood stands in the same landscape group.

**Pine-like structure, two paths.** Emergence finds old pines standing out of hemlock or hardwoods. It misses the interior of an even-aged grove, where only the edge emerges. Both paths count.

Among evergreen objects in the group:

- **Emergent path.** A segmented crown whose peak stands in the upper third of emergence, or a 15 m cell in that same upper third.
- **Grove path.** Evergreen, height at or above the median of forested objects, cover below the evergreen median, roughness below the evergreen median.

**Closed conifer.** Evergreen, low emergence, high cover, high roughness. This is the hemlock form, and wet versions of it are cedar.

**Short open evergreen.** Height in the lower half of evergreen objects and cover below the evergreen median, on pine habitat in the plains or limestone groups. This is the structural pattern for jack pine. Imputed jack pine basal area is recorded on the object. It is not required for the class, because that layer is one of the inaccurate ones. Plots are what confirm the species.

## 8. June green-up

Inside evergreen objects, for at least two years, subtract mean August greenness from mean June greenness (EVI, or NDVI if EVI is missing) using cloud-free Sentinel-2 or Harmonized Landsat and Sentinel-2. Use the median across years. Apply it only where structure is already pine-like.

Within the landscape group, the upper third of this difference is a strong flush and the lower half is a weak flush. The middle is **Uncertain** rather than forced into a pine species. Superior-shore groups keep their own thirds.

## 9. Assignment

The first match wins. Keep habitat score, structure path, June anomaly, wetland flag, and the imputed basal-area attributes so a result can be audited.

1. **Hemlock, cedar, or bog conifer** — the wetland-conifer flag is set.
2. **Not a pine stand** — evergreen fraction below one half and emergence in the lower half.
3. **Other pine** — short open evergreen on pine habitat, in the plains or limestone groups.
4. **White-pine lean** — emergent path or grove path, and a strong June flush.
5. **Candidate red pine** — emergent path or grove path, pine habitat for that landscape group, and a weak June flush.
6. **Hemlock, cedar, or bog conifer** — closed conifer.
7. **Uncertain** — pine-like structure with intermediate June flush, or pine-like structure on poor habitat.
8. **Not a pine stand** — what remains.

In the plains group, contiguous grove-path objects are marked as even-aged blocks in the attributes. The class is still candidate red pine, white-pine lean, or other pine. Origin, planted or natural, comes from a stand exam or from plots, not from the height model.

**Disagreement flag.** Set it when the class is candidate red pine and both TreeMap and ITSP, at their native cells, show little or no red pine. Set it also when the class is hemlock, cedar, or bog conifer and both imputations put red pine among the leading species. The flag marks places to look. It does not flip the class. Where LANDFIRE records disturbance after 2002, ignore ITSP and compute the flag from TreeMap alone.

A stand exam from Michigan DNR or from the Ottawa or Hiawatha National Forests, where one exists, is attached the same way: as a local type, stronger than TreeMap, still not a reason to overwrite a lidar hemlock or wetland call. Wilderness and much private land have no exam. Lidar is the map there.

## 10. Plots

Use plots if coordinates and live basal area by species can be obtained. Useful sources are research plots, a local cruise, state or Forest Service exams with tree tallies, and FIA plots under a data agreement. Public FIA coordinates are fuzzed and cannot be used. A plot misplaced by more than about 15 m will be matched to the wrong crowns.

At each plot, clip the lidar to the plot footprint and extract the same measures the map uses: evergreen fraction, height, cover, emergence, roughness, any segmented crowns that intersect the plot, depth-to-water, wetness, sand, radiation, shore distance, and the June anomaly. The response is the red pine share of live overstory basal area, plus the leading species among red pine, white pine, hemlock, cedar, and jack pine.

**FIA plots are a poor test of TreeMap.** TreeMap and ITSP were fit with FIA. Agreement at an FIA plot is partly by construction and says little about the cells between plots, which is where those maps fail for mixed pine. Use FIA to relate lidar and site to species. Do not treat a match to TreeMap at the plot as evidence that TreeMap is right nearby. Prefer plots that were not inputs to those products when the goal is to test them.

**When there are few plots.** Dozens of plots can calibrate. They should not train a large model. Compare the lidar, habitat, and June distributions for plots dominated by red pine, white pine, hemlock or cedar, and jack pine. Move the group breaks toward the separations those plots show. Record every shift in the run log. Say the map was calibrated with these plots. Do not also report accuracy from them.

**When there are enough plots to hold some out.** Fit a small model of red pine basal-area fraction from the lidar, habitat, and June measures. Fit it again with TreeMap and ITSP proportions added. Keep the imputed layers only if held-out error improves. Otherwise publish the model without them. Score held-out plots on red pine presence and on confusion with white pine and hemlock. If plots are spread across groups, hold out by group rather than by a random split, so a plains plantation does not stand in for a Sylvania shore.

Either way, write the plot source, the coordinate accuracy, the count by landscape group, and whether those plots were among the FIA plots used to build TreeMap.

## 11. How to read the result

Judge each landscape group on its own.

In hemlock–hardwood and bedrock groups, candidate crowns should be uncommon and should sit on shores, ridges, and dry inclusions. A candidate class spread across closed hemlock means the emergence or habitat break is too loose. Tighten it, record the new value, and rerun. In the plains, a large even-aged candidate class is a plausible map of red pine stands, planted and natural together. On the peatland lake plains, candidates off the sandy islands mean the wetland flag is leaking.

Hemlock, cedar, and bog classes should sit at lower depth-to-water than candidate objects. If those distributions fully overlap, the habitat layers are not adding information and should be inspected before the map is used.

Read the disagreement flag as a review list, not as a quality score. Many true shore pines will be flagged because the imputation missed them. Many flagged hemlock cells will be places where the imputation invented red pine.

## 12. Limitations

**Overstory only.** Suppressed red pine is absent from the height model and from the optical pixels.

**Red pine and white pine still share a shape and a site.** Crown flatness and emergence put them in one structural group. The June flush is the split, and it fails when the 10 m pixel is mixed. Those objects stay **Uncertain**.

**Lidar density.** Quality Level 2 supports the 10–15 m metrics. Crown outlines at that density are a guide to emergent trees, not a stem map. Single-wavelength intensity from 3DEP varies with scan angle and flight line and is not used as a species cue.

**Imputation.** TreeMap, ITSP, Forest Atlas, and National Forest Type remain in the stack only as attributes and as regional context. They will be wrong often for this species in mixed stands. The method is built so that wrongness does not become the class.

**Time.** Lidar, Sentinel-2, and ITSP are different years. The disturbance rule covers harvest and fire that LANDFIRE recorded. Loss of individual old pines may not be recorded.

**Leaf-off imagery.** A seasonal-amplitude mask is softer than a leaf-off photograph. Record which mask was used.

**Plots.** A small calibration set can tune breaks and still leave the map unvalidated. Accuracy comes only from plots that were held out, and only for the groups those plots represent.

## 13. Outside this method

If a candidate or uncertain crown needs a species call tighter than this map, the next evidence is on that short list: an oblique or leaf-off view in which red pine bark (reddish-orange plates), white pine bark (gray), and hemlock bark (dark) can be told apart. That is a review of objects the lidar already found. It is not a new wall-to-wall classification.

---

## References

Albert, D. A. 1995. Regional landscape ecosystems of Michigan, Minnesota, and Wisconsin: a working map and classification. General Technical Report NC-178. St. Paul, MN: U.S. Department of Agriculture, Forest Service, North Central Forest Experiment Station.

Bockheim, J. G., and J. K. Jordan. 2004. Soils of the Sylvania Wilderness-Recreation Area, western Upper Peninsula, Michigan. General Technical Report NC-237. St. Paul, MN: U.S. Department of Agriculture, Forest Service, North Central Research Station.

Chaney, N. W., E. F. Wood, A. B. McBratney, J. W. Hempel, T. W. Nauman, C. W. Brungard, and N. P. Odgers. 2016. POLARIS: A 30-meter probabilistic soil series map of the contiguous United States. Geoderma 274:54–67.

Davis, M. B., R. R. Calcote, S. Sugita, and H. Takahara. 1998. Patchy invasion and the origin of a hemlock-hardwoods forest mosaic. Ecology 79:2641–2659.

Khosravipour, A., A. K. Skidmore, M. Isenburg, T. Wang, and Y. A. Hussin. 2014. Generating pit-free canopy height models from airborne lidar. Photogrammetric Engineering & Remote Sensing 80:863–872.

Pastor, J., and M. Broschart. 1990. The spatial pattern of a northern conifer-hardwood landscape. Landscape Ecology 4:55–68.

Ruefenacht, B., M. V. Finco, M. D. Nelson, R. Czaplewski, E. H. Helmer, J. A. Blackard, G. R. Holden, A. J. Lister, D. Salajanu, D. Weyermann, and K. Winterberger. 2008. Conterminous U.S. and Alaska forest type mapping using Forest Inventory and Analysis data. Photogrammetric Engineering & Remote Sensing 74:1379–1388.

U.S. Department of Agriculture, Forest Service, Forest Health Technology Enterprise Team. Individual Tree Species Parameter Maps, basal area. 30 m rasters developed for the National Insect and Disease Risk Map. Forest conditions circa 2002.

White, B., J. Ogilvie, D. M. H. Campbell, D. Hiltz, B. Gingras, and P. A. Arp. 2012. Using the cartographic depth-to-water index to locate small streams and associated wet areas across landscapes. Canadian Water Resources Journal 37:331–344.

Wilson, B. T., A. J. Lister, and R. I. Riemann. 2012. A nearest-neighbor imputation approach to mapping tree species over large areas using forest inventory plots and moderate resolution raster data. Forest Ecology and Management 271:182–198.

Wilson, B. T., A. J. Lister, R. I. Riemann, and D. M. Griffith. 2013. Live tree species basal area of the contiguous United States (2000–2009). Fort Collins, CO: Forest Service Research Data Archive. RDS-2013-0013.

Zimmer, S. N., R. M. Houtman, L. S. T. Leatherman, J. D. Shaw, I. W. Housman, A. Shrestha, M. O. Borja Arboleda, I. C. Grenfell, M. A. Finney, and K. L. Riley. 2026. TreeMap 2023 CONUS: A tree-level model of the forests of the conterminous United States circa 2023. Fort Collins, CO: Forest Service Research Data Archive. RDS-2026-0038.
