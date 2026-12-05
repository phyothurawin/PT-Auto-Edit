# PT Auto Edit motion handoff

## Install the update on Windows

1. Close both PT tools and their server windows.
2. Save **PT-Auto-Edit-Editor-Update.zip** in **Downloads**. Right-click it, choose **Extract All** and accept **Downloads\PT-Auto-Edit-Editor-Update** as the destination. Open that extracted folder to find this handoff, the Git bundle and **Update-files**.
3. Open your existing **PT-Auto-Edit** folder, the one containing **Edit Tool.bat**, **Livestream Clip Tool.bat**, **edit-tool** and **clip-tool**. If you cloned this folder from GitHub, open PowerShell here and run:

```powershell
git fetch "$env:USERPROFILE\Downloads\PT-Auto-Edit-Editor-Update\PT-Auto-Edit-Motions.bundle" feat/transcript-motions
git merge --no-edit FETCH_HEAD
```

If you extracted somewhere else, use the full path to your extracted bundle in the first command. Run the merge after the fetch succeeds. Git installs the update in your current branch. Keep using the launchers in your existing folder. If Git reports a conflict with local edits, give local Codex this handoff and the Git message so it can merge both sets of changes. The cumulative bundle includes the previous motion integration, word controls, template replacement and this Editor update.

**If your existing installation came from an extracted ZIP and has no Git history**, copy the two folders **inside Update-files** (`clip-tool` and `edit-tool`) into your existing **PT-Auto-Edit** folder. In Windows Explorer, choose **Replace the files in the destination** for those program files. Copy this **HANDOFF.md** alongside the two launchers if you want local Codex to find it there. The update covers only changed program and test files. Your template JSON, media, projects and fonts are outside the update. If you have edited the program files locally, let local Codex compare your copy to **Update-files** before replacing those files.

## Use the update

Open **Livestream Clip Tool.bat**. In a Short, open **Transcript → Motion graphics**, drag across the spoken words, choose a template and click **Preview** or **Add Motion**. Saved creations such as *Elegant Text*, text stacks and individual presets appear in the menu. **Refresh library** picks up templates saved in the Edit Tool. A placement follows the source words through clip edits. Editing the transcript updates the graphic text. Removed words disappear from the motion. Use **Remove** or Undo to take an applied motion off the clip.

A template with multiple text slots distributes the selected words in the order the slots appear. A graphic with no text slot gets a narration layer. The exported MP4 uses the same layer positions and timing as the preview. The template's canvas background is for editing. Transparent areas show the Short underneath.

In **Edit Tool → Creation**, add a text animation or motion graphic. Position the playhead inside the layer, add a keyframe, move to another time and add another. Drag to set position or scale. For a morph, select the destination keyframe and change the shape, width, height or corners. Choose **Smooth**, **Bounce** or **Elastic** on that key and drag **Easing strength**. The transition runs from the previous key to the selected key.

**Fit width to words** sizes new animated text from the typed line and follows font and size changes. An explicit line break or stacked-words preset still lays out multiple lines. Turn fitting off for the manual **Max width** control. Existing templates keep their saved width settings. Drag the numeric fields or click to type. Drag the gradient direction dial to set its angle. **Add font** under the font selector accepts local TTF and OTF files. The renderer and preview use the Edit Tool's fonts directory.

**Word controls → All text** sets the font, X offset, Y offset or scale for every word in the selected animation or scene, including words added later. Choose a single word for an exception. Changing one property under **All text** also updates that property on words with individual settings. **Reset this word** restores the shared settings. **Reset all text** clears shared and individual word styling.

**Save Changes** updates the library template open for editing. On a new canvas it saves a local checkpoint. Under **Save to My library**, **Save** creates a separate entry. **Replace existing template** lets you choose by category and name, then **Replace template** saves the current canvas into that entry. It keeps the template ID, name and category so existing Short placements still find it. **Discard** returns to the last saved state.

### Place a creation as one Editor layer

Click any saved creation in **Editor → My library**. One template bar appears at the playhead. Its adjustment panel has **Text 1**, **Text 2** and one field for each additional text placement in Creation order. A text scene exposes its editable text slots. Graphics expose fill, gradient and outline colors when applicable. You can move, trim, duplicate, hide or delete the template as one item. Each placement stores its own copy of the design and its parent links. Editing its words changes only that placement. Previously saved library templates work on insertion. If you want a compound bar for a template already inserted by an older release, reinsert it from My library. Older separate layers remain editable.

### End selected layers at the playhead

Select one timeline layer, or Ctrl-click or Shift-click several. Move the playhead and click **End here** or press **X** in the Editor. A layer can shorten or extend. A selected layer starting at or after the playhead is skipped. Ctrl+Z undoes the entire action. Inside a text field X types a letter. The shortcut is configurable under **Keys**. Inside a template, earlier pieces keep their authored timing and pieces that last to the end follow the template's end.

### Attach one Creation layer to another

Select the child layer, for example a text label. In **Stick to**, choose the shape or other layer it should follow. The attachment uses the pose at the current playhead. Position, rotation, scale and the shape's changing width and height carry the child along. Linking at a zero-size entrance uses a visible reference pose when available. Select **None** to detach at the current pose. A parent can itself be attached to another layer. The picker excludes the selected layer and its descendants. Layer order and each child's visibility interval stay independent. Positions and dimensions follow the parent's bounding box. Existing keyframes on the child still play.

New text animations and motion graphics start at the Creation playhead. Paused playback stays paused.

## Code paths

- `clip-tool/motions.py` maps source-word intervals to the assembled timeline, fills template slots and builds FFmpeg overlays. `clip-tool/server.py` validates selections, persists placements in the clip's decisions and includes them in Undo. `clip-tool/pt-motions.js` uses the Edit Tool's preview player.
- `edit-tool/clip_motion_bridge.py` runs in a separate Python process so each editor imports its own `clip.py`. Catalog queries read the Edit Tool's library. Export reuses its installed template definitions and `render_motion.js`. Each clipping export renders into its own temporary directory.
- `edit-tool/vendor/motion-core.js` handles shared text geometry, easing and shape interpolation. Shape keyframes add an optional `geom` record. Older transform-only keyframes are supported. The browser player and PNG renderer both call this code.
- Motion export requires the same Node.js, Puppeteer, Chrome and FFmpeg setup as the Edit Tool's existing motion export. Check `node -e "require('puppeteer')"` with the Node module path used by the app if rendering fails. User templates and fonts stay in their existing locations.

## Verify locally

1. Import a font, apply a gradient to a two-word animation, double its size, then scrub two position keyframes. Check that the words stay on one line.
2. Save a shape with two different geometries. Reopen the template, play each easing and export a short test. Check its first, middle and final frames.
3. Apply *Elegant Text* to three transcript words. Trim an earlier segment, correct a word and export. Check the overlay against the spoken phrase and confirm the original narration is audible before, during and after it.
4. Save a Creation with two text layers and a rectangle. Add it twice from My library. Check for two timeline bars, edit the words on one and reopen the project. Ctrl-click both bars, press **X**, then undo.
5. Set a text layer's **Stick to** field to its rectangle. Keyframe the rectangle's width, position and rotation. Scrub, export and compare the midpoint. Set **Stick to → None** to detach at that pose.
