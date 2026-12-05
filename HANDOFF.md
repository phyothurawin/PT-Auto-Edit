# PT Auto Edit handoff

## Install the update on Windows

This is one cumulative update for the combined PT-Auto-Edit repository. You can apply it directly to the original combined installation or over any earlier Creation and Clipping update. Only this ZIP is required.

1. Close both PT tools and their server windows.
2. Save **PT-Auto-Edit-Creation-SFX.zip** in **Downloads**. Right-click it, choose **Extract All** and accept **Downloads\PT-Auto-Edit-Creation-SFX** as the destination. Open that extracted folder to find this handoff, the Git bundle and **Update-files**.
3. Open your existing **PT-Auto-Edit** folder, the one containing **Edit Tool.bat**, **Livestream Clip Tool.bat**, **edit-tool** and **clip-tool**. If you cloned this folder from GitHub, open PowerShell here and run:

```powershell
git fetch "$env:USERPROFILE\Downloads\PT-Auto-Edit-Creation-SFX\PT-Auto-Edit-Motions.bundle" feat/transcript-motions
git merge --no-edit FETCH_HEAD
```

If you extracted somewhere else, use the full path to your extracted bundle in the first command. Run the merge after the fetch succeeds. Git installs the update in your current branch. Keep using the launchers in your existing folder. If Git reports a conflict with local edits, give local Codex this handoff and the Git message so it can merge both sets of changes. The cumulative bundle includes the previous motion integration, word controls, template replacement and the Creation and Clip Tool updates below.

**If your existing installation came from an extracted ZIP and has no Git history**, copy the two folders **inside Update-files** (`clip-tool` and `edit-tool`) into your existing **PT-Auto-Edit** folder. In Windows Explorer, choose **Replace the files in the destination** for those program files. Copy this **HANDOFF.md** alongside the two launchers if you want local Codex to find it there. The update covers only changed program and test files. Your template JSON, media, projects and fonts are outside the update. If you have edited the program files locally, let local Codex compare your copy to **Update-files** before replacing those files.

## Use the update

### Add and mix sound effects in Creation

1. Open **Creation → SFX → Choose folder**. The path appears above the sounds. The list includes supported audio files in subfolders. Click **Refresh** after adding files on disk.
2. Click a filename to audition it. Click again to stop, or click a different filename to switch sounds. Auditioning leaves the canvas and playhead untouched. Click **Add** beside the sound you want to place it at the playhead.
3. Drag the waveform body to move it. Drag either edge to trim or restore audio. A four-second recording supplies four seconds of waveform. An effect at the end of the 60-second canvas uses the time available. Select its waveform to adjust **Volume**, **Fade in** and **Fade out**. Volume starts at 100% and both fades start at zero seconds. The fades use a smooth curve. If a trim leaves too little room for both fades, they shorten proportionally.
4. Click **Save to My Templates**, or **Save Changes** when editing an existing template. In the Editor, add it from **My Templates**. In the Clip Tool, choose it under **Text animations**. Text and graphics stay linked to their sound offsets and source trims. A template with SFX uses its authored duration on insertion and stops at the end of the available footage. Explicitly resizing a Clip Tool placement retimes its visual cues. Sound starts follow those cues and play at the original pitch, within the trimmed audio range.
5. Added sounds live in `edit-tool/template-library/sfx/`. Move the whole `template-library` folder when transferring templates to another computer. Auditioning a sound uses the editor preview cache. You can move the original SFX folder after saving a template.

### My Templates and folder cleanup

**Creation → My Templates** and **Editor → My Templates** read the same saved creations and categories. In Creation, click a card to add its pieces at the playhead, or click its edit icon to open the saved template. In the Editor, clicking a card inserts one compound layer. The Clip Tool picker lists saved creations containing visual elements. Built-in animation definitions remain available to render previously placed templates.

Click **Delete folder** beside a named category to permanently delete it and its templates. **Creation → Library** also offers **Delete Stacks folder** and **Delete My saved folder** for older collections that contain entries. Each action shows the folder and count for confirmation. Deleting a saved template used by a Clip Tool placement removes the definition that placement needs. Deleting legacy styles can also affect templates that refer to those style IDs. Folder deletion leaves the original sound files on disk.

### Put a picture or video inside an animated shape

1. In **Edit Tool → Creation**, add a shape. Move the playhead to where the image or video should begin. Click **Add image / video** and choose a local file. PNG, JPEG and still WebP are supported for pictures. MP4, MOV, M4V, MKV, AVI and WebM are supported for videos.
2. Select the media layer. In **Stick to**, choose the shape. The media now follows its movement. Check **Mask with parent shape** to crop it to the shape’s animated outline. Click **Fit media to shape** to center it and cover the shape. Drag the picture or use **Place → Scale** to adjust the framing.
3. For a visible border, turn on **Transparent fill** on the shape, set its outline thickness and opacity, and put the shape one layer above the media. A transparent shape still provides the mask. A masked layer is visible only while the shape and media overlap in time.
4. Scrub to check the crop. Set **Video start (s)** to choose the first frame of the source video. Videos play silently and hold their last frame if extended. Save to **My Templates** to use the template in the Editor or Clip Tool. In the Clip Tool, video playback follows the duration of the bound phrase.

Creation stores reusable media files in `edit-tool/template-library/media/`. A saved template refers to its imported copy, so you can move the original. When transferring templates to another computer, copy the entire `template-library` folder, including `media`. A large video can take time to prepare on its first import.

### Text animations at the playhead

In **Clip Tool → Details → Text animations**, pause on a kept part of the narration and choose a template. The card shows its automatic word limit. A template with four text slots takes up to four spoken words, one per slot in reading order. For a single text layer with sample wording, the sample word count sets the limit. A plain preset without sample text or a graphic that needs a narration label defaults to four words. Pauses, sentence endings and cuts can shorten the selection.

Click **Preview** to audition, then **Add at playhead**. Click **Use selected words instead** to start from a transcript selection. The same word limit applies. Previously saved placements use their template’s limit when reopened.

Click a blue block or **Edit text & timing** to see its text fields. Type your wording and click **Save text**. Edits belong to that placement. Unedited fields follow transcript corrections. **Use transcript text** restores automatic wording. The separate SRT includes the full narration.

Drag the **middle** of the blue block to move it while keeping its duration. Automatic fields pick up speech at the new position when available. Custom text travels with the block. Drag the **left or right edge** to set its start or end without changing its wording. The layer can extend across a cut or into silence. Click a tiny block or **Zoom to layer** to make the handles easier to grab. Undo and Redo include text and timing changes.

### Clip Tool controls

- **Details** has Segments, Transcript and Appearance. Appearance groups Title, Frame and Look. Captions, Text animations, B-roll and Music open in the same pane. B-roll starts unchecked. A previously saved on/off choice still applies.
- **Transcript** holds Find and Fillers. **Settings** holds filler preferences, Learn from edits and keyboard shortcuts. **History → Review decisions** shows the previous Summary alongside export history.
- **Appearance → Frame** has the per-clip intro zoom toggle. By default, each Short and long clip eases from 110% to 100% over the first 0.8 seconds of its assembled timeline. The zoom stays centered on the finished frame. The title and icon, footage, captions, B-roll and text animations all move together in preview and export.
- **Music → Choose music folder** assigns a local track to each clip. The folder accepts MP3, WAV, M4A, AAC, FLAC, OGG and Opus files at its top level. Each clip keeps its assigned track between preview and export. Use **Change track**, the per-clip volume or the on/off switch. Use **Use folder for new projects** to automate future streams. The initial level is 16% of the voice-controlled backing track. The first preview prepares the backing audio from the kept segments. A missing source file can be replaced by choosing the folder again.

### Creation controls

Width, Height, Opacity and Outline each have a slider and a percentage field. Click the number to type it, or drag it to scrub. For word animations, Width and Height start at 100% of the authored text and change its horizontal or vertical size independently. The font size, line breaks and word styling stay saved. For shapes, Width, Height and Outline use percentages of the canvas width.

Shapes have separate **Fill opacity** and **Outline opacity**. Set the outline thickness first, then check **Transparent fill** for a hollow shape. Uncheck it to restore the saved fill color or gradient and its previous opacity. A shape keyframe’s opacity still fades the whole animated layer.

Select a motion graphic or word animation and open **Place → Scale**. Drag the percentage left or right, or click it and type a value between 5% and 500%. At 100% the layer uses its authored size. This scales the whole layer, including its outline and the relative styling of individual words. The Scale field applies throughout the layer. Keyframe scale still animates relative to it. Saved templates carry their scale into the Editor and Clip Tool.

Under **Creation → Text animation → Entrance**, select **Smooth**, **Elastic** or **Bounce** below the Animation dropdown. Drag or type **Entrance strength** from 0% (linear) to 100% (full curve). **Preset** restores the template’s authored easing. These controls affect the entrance. Keyframes and exits have their own controls. Save a template to carry its entrance into the Editor and Clip Tool.

Under **Layer order**, **↑** moves the selected piece one position toward the front and **↓** moves it one toward the back. **To front** and **To back** move directly to either end. The selected layer keeps its timing and parent link. Saved templates preserve the resulting order.

A template with multiple text slots distributes the bound words in the order the slots appear. A graphic with no text slot gets a narration layer. The exported MP4 uses the same layer positions and timing as the preview. The template's canvas background is for editing. Transparent areas show the Short underneath.

In **Edit Tool → Creation**, add a text animation or motion graphic. Position the playhead inside the layer, add a keyframe, move to another time and add another. Drag to set position or scale. For a morph, select the destination keyframe and change the shape, width, height or corners. Choose **Smooth**, **Bounce** or **Elastic** on that key and drag **Easing strength**. The transition runs from the previous key to the selected key.

**Fit width to words** sizes new animated text from the typed line and follows font and size changes. An explicit line break or stacked-words preset still lays out multiple lines. Turn fitting off for the manual **Max width** control. Existing templates keep their saved width settings. Drag the numeric fields or click to type. Drag the gradient direction dial to set its angle. **Add font** under the font selector accepts local TTF and OTF files. The renderer and preview use the Edit Tool's fonts directory.

**Word controls → All text** sets the font, X offset, Y offset or scale for every word in the selected animation or scene, including words added later. Choose a single word for an exception. Changing one property under **All text** also updates that property on words with individual settings. **Reset this word** restores the shared settings. **Reset all text** clears shared and individual word styling.

**Save Changes** updates the library template open for editing. On a new canvas it saves a local checkpoint. Under **Save to My Templates**, **Save** creates a separate entry. **Replace existing template** lets you choose by category and name, then **Replace template** saves the current canvas into that entry. It keeps the template ID, name and category so existing Short placements still find it. **Discard** returns to the last saved state.

### Place a creation as one Editor layer

Click any saved creation in **Editor → My Templates**. One template bar appears at the playhead. Its adjustment panel has **Text 1**, **Text 2** and one field for each additional text placement in Creation order. A text scene exposes its editable text slots. Graphics expose fill, gradient and outline colors when applicable. You can move, trim, duplicate, hide or delete the template as one item. Each placement stores its own copy of the design and its parent links. Editing its words changes only that placement. Previously saved library templates work on insertion. If you want a compound bar for a template already inserted by an older release, reinsert it from My Templates. Older separate layers remain editable.

### End selected layers at the playhead

Select one timeline layer, or Ctrl-click or Shift-click several. Move the playhead and click **End here** or press **X** in the Editor. A layer can shorten or extend. A selected layer starting at or after the playhead is skipped. Ctrl+Z undoes the entire action. Inside a text field X types a letter. The shortcut is configurable under **Keys**. Inside a template, earlier pieces keep their authored timing and pieces that last to the end follow the template's end.

### Attach one Creation layer to another

Select the child layer, for example a text label. In **Stick to**, choose the shape or other layer it should follow. The attachment uses the pose at the current playhead. Position, rotation, scale and the shape's changing width and height carry the child along. Linking at a zero-size entrance uses a visible reference pose when available. Select **None** to detach at the current pose. A parent can itself be attached to another layer. The picker excludes the selected layer and its descendants. Layer order and each child's visibility interval stay independent. Positions and dimensions follow the parent's bounding box. Existing keyframes on the child still play.

New text animations and motion graphics start at the Creation playhead. Paused playback stays paused.

## Code paths

- `edit-tool/creation_sound.py` resolves files within the selected SFX folder, imports reusable WAV assets, generates waveform peaks and builds the export filters for source trim, volume, easing and timeline delay.
- The same browser player in `edit-tool/vendor/motion-player.js` handles template audio in all three workspaces. The SFX list has a separate audition player. Saved sound layers use seconds for source trim, fade-in and fade-out. The Clip Tool excludes these layers from transcript text slots and visual frame rendering.

- `clip-tool/music.py` chooses a stable per-clip track and prepares the FFmpeg backing audio used for preview and export. `clip-tool/clip.py` applies the centered intro to the final composited video stream. `clip-tool/captions.py` splits on-screen caption groups at covered words.
- `edit-tool/vendor/motion-core.js` applies text entrance easing at tween creation in both the player and the PNG renderer. `edit-tool/editor.html` saves layer order in the piece array, where the last element is frontmost.

- `clip-tool/motions.py` maps source-word intervals to the assembled timeline, fills template slots and builds FFmpeg overlays. `clip-tool/server.py` validates selections, persists placements in the clip's decisions and includes them in Undo. `clip-tool/pt-motions.js` uses the Edit Tool's preview player.
- `edit-tool/clip_motion_bridge.py` runs in a separate Python process so each editor imports its own `clip.py`. Catalog queries read the Edit Tool's library. Export reuses its installed template definitions and `render_motion.js`. Each clipping export renders into its own temporary directory.
- `edit-tool/vendor/motion-core.js` handles shared text geometry, easing and shape interpolation. Shape keyframes add an optional `geom` record. Older transform-only keyframes are supported. The browser player and PNG renderer both call this code.
- Motion export requires the same Node.js, Puppeteer, Chrome and FFmpeg setup as the Edit Tool's existing motion export. Check `node -e "require('puppeteer')"` with the Node module path used by the app if rendering fails. User templates and fonts stay in their existing locations.

## Verify locally

1. Import a font, apply a gradient to a two-word animation, double its size, then scrub two position keyframes. Check that the words stay on one line.
2. Save a shape with two different geometries. Reopen the template, play each easing and export a short test. Check its first, middle and final frames.
3. Apply *Elegant Text* to three transcript words. Trim an earlier segment, correct a word and export. Check the overlay against the spoken phrase and confirm the original narration is audible before, during and after it.
4. Save a Creation with two text layers and a rectangle. Add it twice from My Templates. Check for two timeline bars, edit the words on one and reopen the project. Ctrl-click both bars, press **X**, then undo.
5. Set a text layer's **Stick to** field to its rectangle. Keyframe the rectangle's width, position and rotation. Scrub, export and compare the midpoint. Set **Stick to → None** to detach at that pose.
6. Import a video and mask it with a shape that morphs from a circle to a rectangle. Check the corners, scrub backward, and compare the exported frames in the Editor and Clip Tool.
7. Add a four-slot text animation over a longer sentence. Change one field, resize both edges and drag it across a cut. Reopen the project and check the exported wording. Turn on the intro with a visible title, caption and animation, then compare the opening frame with the preview.
8. Audition a sound and confirm the canvas stays unchanged. Add it, trim the left edge, set volume to 50%, and set a half-second fade in and a three-quarter-second fade out. Save it, move the original file, and test both exports. Check the sound across a retained cut and at the end of the clip.
9. Use a disposable category to check both Cancel and Delete. Verify its entries disappear only after confirmation and other categories still contain their templates.

The audio update was exercised with a four-second sound in desktop Chromium and with FFmpeg exports from both tools. The existing zoom-in and zoom-out reference-frame tests still differ from their saved images in this environment.
