# PT Auto Edit motion handoff

## Apply the download to an existing checkout

Extract the ZIP into a separate folder. In a terminal opened in your existing PT-Auto-Edit checkout, use the path to the extracted Git bundle:

```sh
git fetch "/path/to/PT-Auto-Edit-Motions.bundle" feat/transcript-motions
git merge FETCH_HEAD
```

This merges the feature commit with your local history. Keep your existing template library, fonts and projects in place. You can also launch the tools from the extracted folder to try them before merging.

## Use the update

Open **Livestream Clip Tool.bat**. In a Short, open **Transcript → Motion graphics**, drag across the spoken words, choose a template and click **Preview** or **Add Motion**. Saved creations such as *Elegant Text*, text stacks and individual presets appear in the menu. **Refresh library** picks up templates saved in the Edit Tool. A placement follows the source words through clip edits. Editing the transcript updates the graphic text. Removed words disappear from the motion. Use **Remove** or Undo to take an applied motion off the clip.

A template with multiple text slots distributes the selected words in the order the slots appear. A graphic with no text slot gets a narration layer. The exported MP4 uses the same layer positions and timing as the preview. The template's canvas background is for editing. Transparent areas show the Short underneath.

In **Edit Tool → Creation**, add a text animation or motion graphic. Position the playhead inside the layer, add a keyframe, move to another time and add another. Drag to set position or scale. For a morph, select the destination keyframe and change the shape, width, height or corners. Choose **Smooth**, **Bounce** or **Elastic** on that key and drag **Easing strength**. The transition runs from the previous key to the selected key.

**Fit width to words** sizes new animated text from the typed line and follows font and size changes. An explicit line break or stacked-words preset still lays out multiple lines. Turn fitting off for the manual **Max width** control. Existing templates keep their saved width settings. Drag the numeric fields or click to type. Drag the gradient direction dial to set its angle. **Add font** under the font selector accepts local TTF and OTF files. The renderer and preview use the Edit Tool's fonts directory.

**Save Changes** updates the library template open for editing. On a new canvas it saves a local checkpoint. **Save to My library** creates a separate named entry. **Discard** returns to the last saved state.

## Code paths

- `clip-tool/motions.py` maps source-word intervals to the assembled timeline, fills template slots and builds FFmpeg overlays. `clip-tool/server.py` validates selections, persists placements in the clip's decisions and includes them in Undo. `clip-tool/pt-motions.js` uses the Edit Tool's preview player.
- `edit-tool/clip_motion_bridge.py` runs in a separate Python process so each editor imports its own `clip.py`. Catalog queries read the Edit Tool's library. Export reuses its installed template definitions and `render_motion.js`. Each clipping export renders into its own temporary directory.
- `edit-tool/vendor/motion-core.js` handles shared text geometry, easing and shape interpolation. Shape keyframes add an optional `geom` record. Older transform-only keyframes are supported. The browser player and PNG renderer both call this code.
- Motion export requires the same Node.js, Puppeteer, Chrome and FFmpeg setup as the Edit Tool's existing motion export. Check `node -e "require('puppeteer')"` with the Node module path used by the app if rendering fails. User templates and fonts stay in their existing locations.

## Verify locally

1. Import a font, apply a gradient to a two-word animation, double its size, then scrub two position keyframes. Check that the words stay on one line.
2. Save a shape with two different geometries. Reopen the template, play each easing and export a short test. Check its first, middle and final frames.
3. Apply *Elegant Text* to three transcript words. Trim an earlier segment, correct a word and export. Check the overlay against the spoken phrase and confirm the original narration is audible before, during and after it.
