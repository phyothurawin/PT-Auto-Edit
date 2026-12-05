// Shared preview player, driven by the assembled timeline and the original word timestamps.
let motionChoices = null, motionChoice = "", motionOpen = false, motionDraft = null, motionFetch = 0;
const motionNodes = new Map(), motionFonts = new Map();

async function browseMotions() {
  const request = ++motionFetch;
  const choices = await api("/api/motions");
  if (request !== motionFetch) return;
  motionChoices = choices;
  if (!choices.some(item => item.id === motionChoice)) motionChoice = choices[0]?.id || "";
  if (CUR && D) drawR();
}
function motionCard() {
  if (!CUR || D.p.mode !== "vertical") return "";
  const applied = D.motions?.[CUR] || [];
  const opts = (motionChoices || []).map(m => `<option value="${esc(m.id)}" ${m.id === motionChoice ? "selected" : ""}>${esc(m.name)}</option>`).join("");
  const ready = SEL && motionChoice && D.words.length;
  return `<details class="pt-motions" ${motionOpen ? "open" : ""} ontoggle="motionOpen=this.open;if(this.open && motionChoices===null)browseMotions()"><summary>Motion graphics${applied.length ? " ("+applied.length+")" : ""}</summary>
    <label>Template <select aria-label="Motion template" onchange="motionChoice=this.value;motionDraft=null;paintMotions()">${opts}</select></label>
    <button onclick="browseMotions()">Refresh library</button>
    <div class="mu">${D.words.length ? "Select transcript words to place the motion." : "Prepare word timings to place a motion."}</div>
    <div class="row"><button ${ready ? "" : "disabled"} onclick="useMotion(true)">Preview</button>
    <button class="go" ${ready ? "" : "disabled"} onclick="useMotion(false)">Add Motion</button></div>
    ${applied.map((m,i) => `<div class="row"><span>${esc(m.name)} · ${esc(m.error || (m.layers.length ? mt(m.source[0]) : "Outside current cut"))}</span>
    <button onclick="removeMotion(${i})">Remove</button></div>`).join("")}</details>`;
}
function removeMotion(i) { return decide("motionremove", {id: D.motions[CUR][i].id}); }
async function useMotion(preview) {
  if (!SEL || !motionChoice) return;
  const data = D, clip = CUR, template = motionChoice;
  const request = {clip, template, first: Math.min(SEL.a, SEL.b), last: Math.max(SEL.a, SEL.b)};
  if (!preview) return decide("motionadd", request);
  const result = await api("/api/motionpreview", request);
  if (D !== data || CUR !== clip || motionChoice !== template || !SEL ||
      request.first !== Math.min(SEL.a,SEL.b) || request.last !== Math.max(SEL.a,SEL.b)) return;
  motionDraft = {...result, clip, first:request.first, last:request.last};
  playRanges(result.item.ranges);
  paintMotions();
}
function clipMotionFonts(files) {
  for (const name of files.filter(Boolean)) {
    if (motionFonts.has(name)) continue;
    const url = 'url("/api/motionfont?font=' + encodeURIComponent(name) + '")';
    motionFonts.set(name, Promise.all(["f:" + name, name.replace(/\.\w+$/, "")].map(async family => {
      const face = await new FontFace(family,url).load();
      document.fonts.add(face);
    })).then(paintMotions).catch(() => {}));
  }
}
function paintMotions() {
  const overlay = document.getElementById("motion-overlay");
  if (!overlay) return;
  const show = D && CUR && D.p.mode === "vertical" && !$("#C").classList.contains("setup");
  const draft = show && motionDraft?.clip === CUR && SEL && motionDraft.first === Math.min(SEL.a,SEL.b) &&
    motionDraft.last === Math.max(SEL.a,SEL.b) ? motionDraft : null;
  const items = show ? [...(D.motions?.[CUR] || []), ...(draft ? [draft.item] : [])] : [];
  const active = new Set();
  if (items.length) {
    const v = V(), stage = overlay.parentElement;
    const scale = Math.min(stage.clientWidth/D.p.width, stage.clientHeight/D.p.height);
    const W = D.p.width*scale, H = D.p.height*scale;
    Object.assign(overlay.style,{width:W+"px",height:H+"px",left:(stage.clientWidth-W)/2+"px",top:(stage.clientHeight-H)/2+"px"});
    const t = brollPreviewTime(flow(CUR), v.currentTime);
    for (const item of items) for (const L of item.layers) {
      if (t < L.t0 || t >= L.t1) continue;
      active.add(L);
      let e = motionNodes.get(L);
      if (!e) { e = document.createElement("div"); e.className = "pt-layer"; motionNodes.set(L,e); overlay.appendChild(e); }
      const definitions = item === draft?.item ? draft.defs : D.motion_defs;
      const def = definitions?.[L.anim];
      if (def?.sceneFonts && e._sceneFonts !== def.sceneFonts) { clipMotionFonts(def.sceneFonts); e._sceneFonts = def.sceneFonts; }
      drawTemplateMotion(L,e,t,H,{W,kt:t-L.t0,tot:L.t1-L.t0,sel:false},def,clipMotionFonts,say);
      if (L.stickChain?.length || L.stickBase) {
        const matrix = STICK.incoming(L,L.stickChain || [],t-L.t0,W,H,id=>definitions?.[id],clipMotionFonts);
        STICK.apply(L,e,matrix,W,H,def?.kind==="scene");
      }
      // DOM order must keep the template's stacking order even after scrubbing backwards.
      e.style.mixBlendMode = ({add:"plus-lighter",screen:"screen",lighten:"lighten",multiply:"multiply",darken:"darken"})[L.blend] || "normal";
      e.style.zIndex = String(items.indexOf(item)*100 + item.layers.indexOf(L));
    }
  }
  for (const [layer,e] of motionNodes) if (!active.has(layer)) {
    for (const key of ["_tl","_kf","_out"]) e[key]?.kill();
    e.remove(); motionNodes.delete(layer);
  }
}
