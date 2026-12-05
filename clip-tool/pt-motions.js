let motionChoices = null, motionChoice = "", motionDraft = null, motionFetch = 0, motionFocus = "";
const motionNodes = new Map(), motionFonts = new Map();

async function browseMotions() {
  const request = ++motionFetch;
  const choices = await api("/api/motions");
  if (request !== motionFetch) return;
  motionChoices = choices;
  if (!choices.some(m => m.id === motionChoice)) motionChoice = choices[0]?.id || "";
  if (D && CUR && DTAB === "motions") drawFeature();
}
function motionCard() {
  const applied = D.motions?.[CUR] || [];
  const opts = (motionChoices || []).map(m => `<option value="${esc(m.id)}" ${m.id===motionChoice?"selected":""}>${esc(m.name)}</option>`).join("");
  const ready = motionChoice && D.words.length;
  return `<div class="pt-motions"><h4>Text animations at the playhead</h4><label>Template <select aria-label="Motion template" onchange="motionChoice=this.value;motionDraft=null;paintMotions()">${opts}</select></label>
    <div class="row"><button onclick="browseMotions()">Refresh library</button></div>
    <p class="mu">${D.words.length ? "Pause on the phrase you want. The template picks up the spoken words from there." : "Generate word timings in Transcript to place an animation."}</p>
    <div class="row"><button ${ready?"":"disabled"} onclick="useMotion(true)">Preview</button>
    <button class="go" ${ready?"":"disabled"} onclick="useMotion(false)">Add at playhead</button></div>
    ${SEL && ready ? '<button onclick="useMotion(false,true)">Use selected words instead</button>' : ""}
    ${applied.map((m,i) => `<div class="placement ${m.id===motionFocus?"chosen":""}"><b>${esc(m.name)}</b> · ${esc(m.error || (m.layers.length ? mt(m.ranges[0][0]) : "Outside current cut"))}<div class="mu">${esc(m.layers.flatMap(l=>l.words||[l.text]).filter(Boolean).join(" "))}</div><div class="row"><button onclick="moveMotion(${i})">Move to playhead</button><button onclick="removeMotion(${i})">Remove</button></div></div>`).join("")}</div>`;
}
function removeMotion(i) { motionDraft=null; return decide("motionremove", {id:D.motions[CUR][i].id}); }
function moveMotion(i, playhead=V().currentTime) {
  motionDraft=null;
  return decide("motionmove",{id:D.motions[CUR][i].id,playhead});
}
async function useMotion(preview, selected=false) {
  if (!motionChoice || (selected && !SEL)) return;
  const data=D, clip=CUR, template=motionChoice, request={clip,template};
  if (selected) Object.assign(request,{first:Math.min(SEL.a,SEL.b),last:Math.max(SEL.a,SEL.b)});
  else request.playhead=V().currentTime;
  if (!preview && !selected && Number.isFinite(PLAY?.returnAt) && motionDraft?.clip===clip) {
    request.playhead=PLAY.returnAt;
    V().pause(); PLAY=null; V().currentTime=request.playhead;
  }
  const serial=++motionFetch;
  motionDraft=null;
  if (!preview) return decide("motionadd",request);
  const result=await api("/api/motionpreview",request);
  if (serial!==motionFetch || D!==data || CUR!==clip || DTAB!=="motions" || motionChoice!==template) return;
  motionDraft={...result,clip};
  playRanges(result.item.ranges);
  PLAY.returnAt=request.playhead;
  paintMotions();
}
function drawMotionStrip(a,b) {
  const lane=$("#motionstrip"), items=D.motions?.[CUR]||[];
  lane.innerHTML=items.flatMap((m,i)=>m.layers.length ? m.ranges.filter(([s,e])=>s<b&&e>a).map(([s,e])=>{
    const left=(Math.max(a,s)-a)/(b-a)*100,width=(Math.min(b,e)-Math.max(a,s))/(b-a)*100;
    return `<button data-i="${i}" style="left:${left}%;width:${width}%" title="${esc(m.name)} · click to edit or drag to move">${esc(m.name)}</button>`;
  }):[]).join("");
  lane.hidden=lane.previousElementSibling.hidden=!lane.childElementCount;
  lane.onpointerdown=ev=>{
    const block=ev.target.closest("button"); if(!block) return;
    const r=lane.getBoundingClientRect(),x=ev.clientX,i=+block.dataset.i,m=items[i],c=CUR;
    const anchor=m.ranges[0][0];
    block.setPointerCapture(ev.pointerId);
    block.onpointermove=e=>block.style.transform=`translateX(${e.clientX-x}px)`;
    block.onpointercancel=()=>{block.style.transform="";block.onpointermove=null;};
    block.onpointerup=e=>{
      block.onpointercancel();
      if(c!==CUR) return;
      motionFocus=m.id; dTab("motions");
      if(Math.abs(e.clientX-x)<4) V().currentTime=anchor;
      else moveMotion(i,anchor+(e.clientX-x)/r.width*(b-a)).catch(()=>drawStrip());
    };
  };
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
  const draft = show && motionDraft?.clip === CUR && DTAB === "motions" ? motionDraft : null;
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
