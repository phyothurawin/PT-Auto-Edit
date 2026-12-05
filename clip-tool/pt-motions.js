let motionChoices = null, motionChoice = "", motionDraft = null, motionFetch = 0, motionFocus = "";
const clipSounds = new TemplateSoundPlayer();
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
  const capacity = motionChoices?.find(x=>x.id===motionChoice)?.wordLimit;
  return `<div class="pt-motions"><h4>Text animations at the playhead</h4><label>My Templates <select aria-label="Motion template" onchange="motionChoice=this.value;motionDraft=null;drawFeature();paintMotions()">${opts}</select></label>
    <div class="row"><button onclick="browseMotions()">Refresh My Templates</button></div>
    ${motionChoices && !motionChoices.length ? '<p class="mu">Save a text animation or motion graphic to My Templates in Creation.</p>' : ""}
    <p class="mu">${D.words.length ? `From the playhead, use up to ${capacity || 4} spoken word${capacity === 1 ? "" : "s"}.` : "Generate word timings in Transcript to place an animation."}</p>
    <div class="row"><button ${ready?"":"disabled"} onclick="useMotion(true)">Preview</button>
    <button class="go" ${ready?"":"disabled"} onclick="useMotion(false)">Add at playhead</button></div>
    ${SEL && ready ? '<button onclick="useMotion(false,true)">Use selected words instead</button>' : ""}
    ${applied.map(placementCard).join("")}</div>`;
}
function placementCard(m,i) {
  const selected = m.id === motionFocus;
  const fields = selected && m.fields.length ? `<form onsubmit="event.preventDefault();saveMotionText(${i},this)">
    ${m.fields.map((f,j)=>`<label>Text${m.fields.length>1 ? " "+(j+1) : ""}<textarea data-field="${esc(f.key)}" rows="2">${esc(f.text)}</textarea></label>`).join("")}
    <div class="row"><button type="submit">Save text</button><button type="button" onclick="resetMotionText(${i})" ${Object.keys(m.overrides || {}).length?"":"disabled"}>Use transcript text</button></div></form>` : "";
  const status = m.error || (m.span ? mt(m.ranges[0][0])+" · "+(m.span[1]-m.span[0]).toFixed(2)+" s" : "Outside current cut");
  return `<div class="placement ${selected?"chosen":""}"><b>${esc(m.name)}</b> · ${esc(status)}
    ${fields || `<div class="mu">${esc(m.fields.map(f=>f.text).filter(Boolean).join(" "))}</div>`}
    <div class="row">${m.span ? `<button onclick="focusMotion(${i},true)">${selected?"Zoom to layer":"Edit text &amp; timing"}</button>` : ""}
    <button onclick="moveMotion(${i})">Move to playhead</button><button onclick="removeMotion(${i})">Remove</button></div></div>`;
}
function focusMotion(i, zoom, source) {
  const m = D.motions[CUR][i];
  motionFocus = m.id;
  if (zoom && m.ranges.length) {
    const [a,b] = m.ranges.find(([s,e])=>s<=source && source<e) || m.ranges[0];
    const pad = Math.max(.5,(b-a)*.5);
    VIEW = [Math.max(0,a-pad),Math.min(D.p.duration,b+pad)];
  }
  dTab("motions"); drawStrip();
  if (m.ranges.length) V().currentTime = source ?? m.ranges[0][0];
}
function saveMotionText(i,form) {
  const m = D.motions[CUR][i], changes = {};
  for (const el of form.querySelectorAll("[data-field]")) {
    const f = m.fields.find(f=>f.key===el.dataset.field);
    if (el.value !== f.text) changes[f.key] = el.value;
  }
  if (Object.keys(changes).length) return decide("motiontext",{id:m.id,changes});
}
function resetMotionText(i) {
  const m = D.motions[CUR][i];
  return decide("motiontext",{id:m.id,changes:Object.fromEntries(Object.keys(m.overrides || {}).map(k=>[k,null]))});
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
  if (!preview) {
    const updated = await decide("motionadd",request);
    const added = updated.motions?.[clip]?.at(-1);
    if (CUR===clip && added) { motionFocus=added.id; drawFeature(); drawStrip(); }
    return;
  }
  const result=await api("/api/motionpreview",request);
  if (serial!==motionFetch || D!==data || CUR!==clip || DTAB!=="motions" || motionChoice!==template) return;
  motionDraft={...result,clip};
  playRanges(result.item.ranges);
  PLAY.returnAt=request.playhead;
  paintMotions();
}
function motionFragments(segments, start, end) {
  let offset = 0;
  const ranges = [];
  for (const seg of segments) {
    const past = offset+seg.e-seg.s, x=Math.max(start,offset), y=Math.min(end,past);
    if (y>x) ranges.push([seg.s+x-offset,seg.s+y-offset,x,y]);
    offset=past;
  }
  return ranges;
}
let motionDrag = null, savingMotionTiming = false;
function drawMotionStrip(a,b) {
  const lane=$("#motionstrip"), items=D.motions?.[CUR] || [], segments=flow(CUR);
  if (items.length) lane.hidden=false;
  lane.innerHTML=items.flatMap((m,i)=>{
    if (!m.layers.length || !m.span) return [];
    const dragging=motionDrag?.id===m.id, [start,end]=dragging ? motionDrag.span : m.span;
    const fragments = dragging ? motionFragments(segments,start,end) : m.blocks;
    return fragments.filter(([s,e])=>s<b && e>a).map(([s,e,t,past])=>{
      const left=(Math.max(a,s)-a)/(b-a)*100, width=(Math.min(b,e)-Math.max(a,s))/(b-a)*100;
      const narrow=width*lane.clientWidth/100<20, active=m.id===motionFocus;
      const grip=side=>`<u data-edge="${side}" title="Drag animation ${side}"></u>`;
      return `<button data-i="${i}" data-time="${t}" data-source="${s}" data-narrow="${narrow}" aria-label="${esc(m.name)}" style="left:${left}%;width:${width}%;z-index:${active?1:0}" title="${esc(m.name)} · ${narrow?"Click to zoom and trim":"Drag to move. Drag either edge to trim."}">${esc(m.name)}${!narrow && s>=a && Math.abs(t-start)<.001 ? grip("start") : ""}${!narrow && e<=b && Math.abs(past-end)<.001 ? grip("end") : ""}</button>`;
    });
  }).join("");
  lane.hidden=lane.previousElementSibling.hidden=!lane.childElementCount;
  lane.onpointerdown=beginMotionDrag;
  lane.onclick=ev=>{
    if (ev.detail!==0) return;
    const button=ev.target.closest("button"); if(button) focusMotion(+button.dataset.i,true);
  };
}
function beginMotionDrag(ev) {
  const lane=ev.currentTarget, bar=ev.target.closest("button[data-i]");
  if (!bar || ev.button!==0 || savingMotionTiming || motionDrag) return;
  ev.preventDefault(); ev.stopPropagation();
  const idx=+bar.dataset.i, m=D.motions[CUR][idx], c=CUR, segments=flow(c);
  const [a,b]=VIEW || [0,D.p.duration], box=lane.getBoundingClientRect(), near=+bar.dataset.time;
  const pos=e=>editedAt(segments,a+(e.clientX-box.left)*(b-a)/box.width,near,true);
  const initial=pos(ev), x=ev.clientX, [start,end]=m.span, len=end-start, min=Math.min(.1,len);
  const total=segments.reduce((s,v)=>s+v.e-v.s,0), edge=ev.target.dataset.edge || "move";
  const drag=motionDrag={id:m.id,span:[start,end]}, pid=ev.pointerId;
  let moved=false;
  lane.setPointerCapture(pid);
  lane.onpointermove=e=>{
    if(e.pointerId!==pid || (!moved && Math.abs(e.clientX-x)<3)) return;
    moved=true; const delta=pos(e)-initial;
    if(edge==="start") drag.span=[clamp(start+delta,0,end-min),end];
    else if(edge==="end") drag.span=[start,clamp(end+delta,start+min,total)];
    else {const t=clamp(start+delta,0,Math.max(0,total-len));drag.span=[t,t+len];}
    drawMotionStrip(a,b);
    lane.title=(drag.span[1]-drag.span[0]).toFixed(2)+" s";
  };
  const finish=async e=>{
    if(e.pointerId!==pid) return;
    lane.onpointerup=lane.onpointermove=lane.onpointercancel=lane.onlostpointercapture=null;
    if(lane.hasPointerCapture(pid)) lane.releasePointerCapture(pid);
    motionDrag=null; lane.title="";
    if(CUR!==c) return;
    drawMotionStrip(a,b);
    if(e.type!=="pointerup") return;
    if(!moved) return focusMotion(idx,bar.dataset.narrow==="true",+bar.dataset.source);
    motionFocus=m.id; savingMotionTiming=true;
    try { await decide("motiontiming",{clip:c,id:m.id,t:drag.span[0],dur:drag.span[1]-drag.span[0],edge}); }
    catch(err){say(err.message);}
    finally{savingMotionTiming=false;}
  };
  lane.onpointerup=lane.onpointercancel=lane.onlostpointercapture=finish;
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
  const video = V();
  clipSounds.sync(items.flatMap(item => item.layers), items.length ? brollPreviewTime(flow(CUR),video.currentTime) : -1,
    show && !HIST && !PLANV && !PANEL && !video.paused && !video.muted && !video.seeking, "t0", "t1", video.volume, video.playbackRate);
  if (items.length) {
    const v = V(), stage = overlay.parentElement;
    const scale = Math.min(stage.clientWidth/D.p.width, stage.clientHeight/D.p.height);
    const W = D.p.width*scale, H = D.p.height*scale;
    Object.assign(overlay.style,{width:W+"px",height:H+"px",left:(stage.clientWidth-W)/2+"px",top:(stage.clientHeight-H)/2+"px"});
    const t = brollPreviewTime(flow(CUR), v.currentTime);
    for (const item of items) for (const L of item.layers) {
      if (L.type === "sound" || t < L.t0 || t >= L.t1) continue;
      active.add(L);
      let e = motionNodes.get(L);
      if (!e) { e = document.createElement("div"); e.className = "pt-layer"; motionNodes.set(L,e); overlay.appendChild(e); }
      const definitions = item === draft?.item ? draft.defs : D.motion_defs;
      const def = definitions?.[L.anim];
      if (def?.sceneFonts && e._sceneFonts !== def.sceneFonts) { clipMotionFonts(def.sceneFonts); e._sceneFonts = def.sceneFonts; }
      drawTemplateMotion(L,e,t,H,{W,kt:t-L.t0,tot:L.t1-L.t0,sel:false,playing:!v.paused},def,clipMotionFonts,say);
      STICK.place(L,e,L.stickChain || [],t-L.t0,W,H,id=>definitions?.[id],clipMotionFonts);
      // DOM order must keep the template's stacking order even after scrubbing backwards.
      e.style.mixBlendMode = ({add:"plus-lighter",screen:"screen",lighten:"lighten",multiply:"multiply",darken:"darken"})[L.blend] || "normal";
      e.style.zIndex = String(items.indexOf(item)*100 + item.layers.indexOf(L));
    }
  }
  for (const [layer,e] of motionNodes) if (!active.has(layer)) {
    for (const key of ["_tl","_kf","_out"]) e[key]?.kill();
    e._motionBox?._asset?.pause?.(); e.remove(); motionNodes.delete(layer);
  }
}
