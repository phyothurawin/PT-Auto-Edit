const MOERR = {};
function runMotion(code, tl, T) { return MOCORE.entrance(code, tl, T); }
function drawScene(L, e, t, H, m, cx, loadMotionFonts, toast) {
  const W = cx.W, key = JSON.stringify([m.id, L.words, L.allWordStyle, L.wordStyles, L.colors, L.sc, L.op, L.stretchX, L.stretchY, L.sceneOutline, L.scolor, W, H]);
  if (e._k != key || e._sceneCode !== m.code) { e._k = key; e._sceneCode = m.code; if (e._tl) e._tl.kill(); e._tl = null; delete MOERR[L.anim]; loadMotionFonts(MOCORE.fonts(L)); try { e._tl = SCENE_CORE.build(m.code, L.words || [], e, W, H, MOCORE.sceneWordStyles(L), {colors: L.colors, scale: L.sc, allWordStyle: L.allWordStyle, layer: L}); } catch (err) { MOERR[L.anim] = err.message; toast("Scene '" + m.name + "' has a mistake: " + err.message); } }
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
  const key = JSON.stringify([L.wght, L.grad, L.color2, L.gang, L.gpos, L.text, L.upper, L.font, L.size, L.color, L.stroke, L.scolor, look.shadow, L.bg, L.pad, L.maxw, L.autoWidth, L.align, L.lh, L.accent, look.stack, L.allWordStyle, L.wordStyles, L.shape, L.sw, L.sh, L.fill, L.bd, L.bdc, L.rad, L.op, L.fillTransparent, L.fillOpacity, L.outlineOpacity, L.stretchX, L.stretchY, L.eo, L.ea, L.placeScale, L.textEase, L.textEaseStrength, L.out, L.od, L.kf, L.kax, L.kay, code, fixed, d, H, W]);
  if (e._k != key) {
    e._k = key; e.innerHTML = ""; loadMotionFonts(MOCORE.fonts(L)); const {box, chars, words} = MOCORE.build(look, W, H, fixed), wr = MOCORE.wraps(box, L);
    e.appendChild(wr.top); e._motionBox = box; e._keyframeBox = wr.kf; e._motionDuration = d;
    for (const k of ["_tl", "_out", "_kf"]) { if (e[k]) e[k].kill(); e[k] = null; } delete MOERR[L.anim];
    const out = gsap.timeline({paused: true}); if (MOCORE.outro(out, wr.out, L)) e._out = out;  // the exit and the keyframes move wrappers, never the pieces the entrance moves
    const kf = gsap.timeline({paused: true}); if (MOCORE.keyframes(kf, wr.kf, L, W, H, box)) e._kf = kf;
    try { const tl = gsap.timeline({paused: true}); MOCORE.entrance(code, tl, {el: box, chars, words, d, ease: MOCORE.easeFor(L)}, L); e._tl = tl; e._fixed = fixed; } catch (err) { MOERR[L.anim] = err.message; toast("Animation '" + (m ? m.name : L.anim) + "' has a mistake: " + err.message); }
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

// Measure a parent's animated local axes in normalized canvas coordinates. Using the rendered
// box captures authored presets, pivot/keyframe transforms and changing shape dimensions.
const STICK = {
  probes: new WeakMap(),
  chain(child, pieces, endFor = p => p.rt1) {
    if (!child.stickTo) return [];
    const byId = new Map(pieces.filter(p => p.pieceId).map(p => [p.pieceId,p]));
    const seen = new Set([child]), chain = [];
    let node = child;
    while (node.stickTo) {
      const parent = byId.get(node.stickTo);
      if (!parent || seen.has(parent)) break;
      chain.push({parent, offset: child.rt0 - parent.rt0, duration: Math.max(0,endFor(parent)-parent.rt0), bind: node.stickBind});
      seen.add(parent); node = parent;
    }
    return chain;
  },
  array(m) { return [m.a,m.b,m.c,m.d,m.e,m.f]; },
  frame(parent, t, duration, W, H, definition, fonts) {
    let probe = this.probes.get(parent);
    if (!probe) {
      probe = document.createElement("div");
      Object.assign(probe.style,{position:"absolute",transform:"translate(-50%,-50%)"});
      this.probes.set(parent,probe);
    }
    if (!this.stage) {
      this.stage = document.createElement("div");
      this.stage.style.cssText = "position:fixed;left:-10000px;top:0;visibility:hidden;pointer-events:none;overflow:hidden";
      document.body.appendChild(this.stage);
    }
    Object.assign(this.stage.style,{width:W+"px",height:H+"px"});
    this.stage.appendChild(probe);
    try {
      const kt = Math.max(0,Math.min(duration,t));
      drawTemplateMotion(parent,probe,kt,H,{W,kt,tot:duration,sel:false},definition,fonts,() => {});
      const box = definition?.kind === "scene" ? probe : probe._motionBox;
      if (!box._stickAxes) {
        if (getComputedStyle(box).position === "static") box.style.position = "relative";
        box._stickAxes = [[0,0],[100,0],[0,100]].map(([x,y]) => {
          const point = document.createElement("i");
          point.style.cssText = `position:absolute;left:${x}%;top:${y}%;width:0;height:0;pointer-events:none`;
          box.appendChild(point); return point;
        });
      }
      // Scene redraws can replace the SVG and its siblings.
      for (const point of box._stickAxes) if (point.parentNode !== box) box.appendChild(point);
      const [o,x,y] = box._stickAxes.map(el => el.getBoundingClientRect()), stage = this.stage.getBoundingClientRect();
      return new DOMMatrix([(x.left-o.left)/W,(x.top-o.top)/H,(y.left-o.left)/W,(y.top-o.top)/H,
        (o.left-stage.left)/W,(o.top-stage.top)/H]);
    } finally { probe.remove(); }
  },
  incoming(child, chain, t, W, H, definition, fonts) {
    const root = chain.length ? chain[chain.length-1].parent : child;
    let m = new DOMMatrix(root.stickBase);
    for (let i=chain.length-1;i>=0;i--) {
      const {parent,offset,duration,bind} = chain[i];
      m = m.multiply(this.frame(parent,t+offset,duration,W,H,definition(parent.anim),fonts)).multiply(new DOMMatrix(bind));
    }
    return m;
  },
  apply(child, el, m, W, H, isScene) {
    const dx=child.stickShift?.[0] || 0, dy=child.stickShift?.[1] || 0;
    const center = m.transformPoint({x:(child.x ?? .5)-dx,y:(child.y ?? .5)-dy});
    Object.assign(el.style,{left:(center.x+dx)*W+"px",top:(center.y+dy)*H+"px",transformOrigin:"50% 50%",
      transform:`translate(-50%,-50%) matrix(${m.a},${m.b*H/W},${m.c*W/H},${m.d},0,0)` + (isScene ? ` rotate(${child.rot || 0}deg)` : "")});
    el._stuck = true;
  }
};
