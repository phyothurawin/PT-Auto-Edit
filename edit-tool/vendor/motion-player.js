const MOERR = {};
function runMotion(code, tl, T) { new Function("gsap", "tl", "T", code)(gsap, tl, T); }
function drawScene(L, e, t, H, m, cx, loadMotionFonts, toast) {
  const W = cx.W, key = JSON.stringify([m.id, L.words, L.allWordStyle, L.wordStyles, L.colors, L.sc, W, H]);
  if (e._k != key || e._sceneCode !== m.code) { e._k = key; e._sceneCode = m.code; if (e._tl) e._tl.kill(); e._tl = null; delete MOERR[L.anim]; loadMotionFonts(MOCORE.fonts(L)); try { e._tl = SCENE_CORE.build(m.code, L.words || [], e, W, H, MOCORE.sceneWordStyles(L), {colors: L.colors, scale: L.sc, allWordStyle: L.allWordStyle}); } catch (err) { MOERR[L.anim] = err.message; toast("Scene '" + m.name + "' has a mistake: " + err.message); } }
  // a scene is drawn full frame; its x / y (0.5 = where it was designed) slide the whole thing, the export does the same. Only the selected scene takes the mouse, so it never blocks the layers under it.
  Object.assign(e.style, {left: "0", top: "0", width: W + "px", height: H + "px", transform: `translate(${((L.x ?? .5) - .5) * W}px,${((L.y ?? .5) - .5) * H}px) rotate(${L.rot || 0}deg)`, pointerEvents: cx.sel ? "auto" : "none", cursor: cx.sel ? "move" : "default"});
  if (e._tl) e._tl.time(Math.min(e._tl.duration(), cx.kt * (L.templateRate || 1)));
}
// cx: {W, kt: seconds since the layer started, tot: its whole length, sel}. Left out on the main screen, where time skips the cut parts.
function drawTemplateMotion(L, e, t, H, cx, m, loadMotionFonts, toast) {
  e.style.filter = MOCORE.shadow(L, H);
  if (m && m.kind == "scene") return drawScene(L, e, t, H, m, cx, loadMotionFonts, toast);
  const code = m ? m.code : "", fixed = !!(m && m.fixed), d = fixed ? 1 : L.d || 1, W = cx.W;
  const look = MOCORE.appearance(L, m?.stackPreset);
  const key = JSON.stringify([L.wght, L.grad, L.color2, L.gang, L.gpos, L.text, L.upper, L.font, L.size, L.color, L.stroke, L.scolor, look.shadow, L.bg, L.pad, L.maxw, L.autoWidth, L.align, L.lh, L.accent, look.stack, L.allWordStyle, L.wordStyles, L.shape, L.sw, L.sh, L.fill, L.bd, L.bdc, L.rad, L.op, L.eo, L.ea, L.out, L.od, L.kf, L.kax, L.kay, code, fixed, d, H, W]);
  if (e._k != key) {
    e._k = key; e.innerHTML = ""; loadMotionFonts(MOCORE.fonts(L)); const {box, chars, words} = MOCORE.build(look, W, H, fixed), wr = MOCORE.wraps(box, L);
    e.appendChild(wr.top); e._motionBox = box; e._keyframeBox = wr.kf; e._motionDuration = d;
    for (const k of ["_tl", "_out", "_kf"]) { if (e[k]) e[k].kill(); e[k] = null; } delete MOERR[L.anim];
    const out = gsap.timeline({paused: true}); if (MOCORE.outro(out, wr.out, L)) e._out = out;  // the exit and the keyframes move wrappers, never the pieces the entrance moves
    const kf = gsap.timeline({paused: true}); if (MOCORE.keyframes(kf, wr.kf, L, W, H, box)) e._kf = kf;
    try { const tl = gsap.timeline({paused: true}); runMotion(code, tl, {el: box, chars, words, d, ease: MOCORE.easeFor(L)}); e._tl = tl; e._fixed = fixed; } catch (err) { MOERR[L.anim] = err.message; toast("Animation '" + (m ? m.name : L.anim) + "' has a mistake: " + err.message); }
  }
  e.style.left = L.x * 100 + "%"; e.style.top = L.y * 100 + "%";
  e._motionBox.style.rotate = L.rot ? L.rot + "deg" : "";
  seekMotion(e, L, cx.kt, cx.tot);
}
function seekMotion(e, L, time, total) {
  if (e._tl) { const du = e._tl.duration(); e._tl.time(du ? Math.min(du, e._fixed ? time * (L.templateRate || 1) : time * du / e._motionDuration) : 0); }
  if (e._out) e._out.time(Math.max(0, time - (total - MOCORE.outLen(L))));
  if (e._kf) e._kf.time(time);
}
