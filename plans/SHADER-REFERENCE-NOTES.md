# sW1TE shader reference extraction

Reviewed full-length contact sheets from the supplied videos and closer 4fps samples. The supplied file order differs from the brief's numbered effect order. The footage shows the source brand and establishes visual timing and composition. The original uniforms and shader source are unavailable in recordings.

| Footage | Observed mechanics | sW1TE implementation |
| --- | --- | --- |
| UI 3.mp4, 16.63s at 50fps | White mark on neutral vignette, repeating blank → sparse squares → denser block edges → solid. Warm fragments cluster around the changing cells. Several cycles span about six seconds each, including rests and fade-out. | A single 1.45s entry, discrete cell pitches from 22px to 2px, stable per-cell onset, copper confined to active contour cells, then a brief solid-white lock. |
| UI2.mp4, 13.64s at 25fps | Oblique dot rows stay registered to the mark while peach highlights travel across it. Bright dots grow and dark dots contract. The silhouette stays fixed. | Rotate the repeating circular screen by 45 degrees. Use a traveling sine field to vary radius and temperature inside the face, with a soft cursor influence. |
| UI1.mp4, 18.51s at 50fps | The outer highlight stays tightly attached to the mark. Blue-indigo regions and orange bloom drift behind a translucent interior with differing hues on either edge. | Rasterize the brand into a signed-distance texture. Use its gradient for bevel normals, depth offset, directional refraction of the same procedural background, mild RGB dispersion and grazing Fresnel light. |

The numerical shader values are chosen for the sW1TE rendition. Contact sheets are kept in .local/site-reference/shader-references. No source logo pixels are used by the site.

