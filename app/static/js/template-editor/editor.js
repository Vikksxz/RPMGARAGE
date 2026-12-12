const layout = window.__TPL_LAYOUT__;
const canvas = document.getElementById('tpl-canvas');
const guide = document.getElementById('tpl-guide');
const msg = document.getElementById('tpl-msg');
const err = document.getElementById('tpl-err');
const blockSelect = document.getElementById('prop-block');
const previewFrame = document.getElementById('preview-frame');
const previewKind = document.getElementById('preview-kind');
const mandatory = new Set(['issuer', 'doc_meta', 'client', 'lines', 'totals']);

const fields = {
  x: document.getElementById('prop-x'),
  y: document.getElementById('prop-y'),
  w: document.getElementById('prop-w'),
  h: document.getElementById('prop-h'),
  fs: document.getElementById('prop-fs'),
  align: document.getElementById('prop-align'),
  color: document.getElementById('prop-color'),
  bold: document.getElementById('prop-bold'),
  visible: document.getElementById('prop-visible'),
  note: document.getElementById('prop-note'),
  colQty: document.getElementById('prop-col-qty'),
  colPrice: document.getElementById('prop-col-price'),
  colTotal: document.getElementById('prop-col-total'),
  rowPad: document.getElementById('prop-row-pad'),
  linesProps: document.getElementById('lines-props'),
};

let selectedId = null;
let drag = null;

function showMsg(text) {
  msg.textContent = text; msg.style.display = text ? 'block' : 'none';
  err.style.display = 'none';
}
function showErr(text) {
  err.textContent = text; err.style.display = text ? 'block' : 'none';
  msg.style.display = 'none';
}

function mmToPx(mm) {
  const rect = canvas.getBoundingClientRect();
  // canvas is scaled by transform; use offsetWidth (unscaled layout width)
  return (mm / 210) * canvas.offsetWidth;
}
function pxToMm(px) {
  return (px / canvas.offsetWidth) * 210;
}

function getBlock(id) {
  return layout.blocks.find(b => b.id === id);
}

function ensureBlockDefaults(b) {
  if (b.visible === undefined) b.visible = true;
  if (!b.color) b.color = '#1a1d22';
  if (b.bold === undefined) b.bold = false;
  if (!b.align) b.align = 'left';
  if (!b.font_size) b.font_size = 11;
}

function blockLabel(b) {
  const names = {
    issuer: 'Emisor', doc_meta: 'Nº / fecha', client: 'Cliente', vehicle: 'Vehículo',
    lines: 'Líneas / conceptos', totals: 'Totales', notes: 'Notas', footer: 'Pie', logo: 'Logo',
  };
  return names[b.type] || b.type;
}

function renderSelect() {
  blockSelect.innerHTML = '';
  for (const b of layout.blocks) {
    ensureBlockDefaults(b);
    const opt = document.createElement('option');
    opt.value = b.id;
    opt.textContent = blockLabel(b) + (mandatory.has(b.type) ? ' (obligatorio)' : '');
    blockSelect.appendChild(opt);
  }
  if (selectedId) blockSelect.value = selectedId;
}

function renderCanvas() {
  canvas.querySelectorAll('.tpl-block,.tpl-guide-line').forEach(n => n.remove());
  if (document.getElementById('show-guides')?.checked) {
    const m = 10; // mm margin guide
    const lines = [
      {left:m+'mm', top:m+'mm', width:(210-m*2)+'mm', height:'0', borderTop:'1px dashed rgba(232,100,10,.35)'},
      {left:m+'mm', top:(297-m)+'mm', width:(210-m*2)+'mm', height:'0', borderTop:'1px dashed rgba(232,100,10,.35)'},
      {left:m+'mm', top:m+'mm', width:'0', height:(297-m*2)+'mm', borderLeft:'1px dashed rgba(232,100,10,.35)'},
      {left:(210-m)+'mm', top:m+'mm', width:'0', height:(297-m*2)+'mm', borderLeft:'1px dashed rgba(232,100,10,.35)'},
    ];
    for (const s of lines) {
      const el = document.createElement('div');
      el.className = 'tpl-guide-line';
      Object.assign(el.style, {position:'absolute', pointerEvents:'none', zIndex:2, ...s});
      canvas.appendChild(el);
    }
  }
  for (const b of layout.blocks) {
    ensureBlockDefaults(b);
    const el = document.createElement('div');
    el.className = 'tpl-block' + (b.id === selectedId ? ' selected' : '') + (mandatory.has(b.type) ? ' mandatory' : '');
    el.dataset.id = b.id;
    el.style.left = b.x + 'mm';
    el.style.top = b.y + 'mm';
    el.style.width = b.w + 'mm';
    el.style.height = b.h + 'mm';
    el.style.opacity = b.visible === false ? '0.35' : '1';
    el.innerHTML = `<div class="tpl-block-label">${blockLabel(b)}</div><div style="font-size:9px;color:#555;">${b.w}×${b.h} mm</div><div class="tpl-handle"></div>`;
    el.addEventListener('pointerdown', onPointerDown);
    canvas.appendChild(el);
  }
}

function syncProps() {
  const b = getBlock(selectedId);
  if (!b) return;
  ensureBlockDefaults(b);
  fields.x.value = b.x; fields.y.value = b.y; fields.w.value = b.w; fields.h.value = b.h;
  fields.fs.value = b.font_size; fields.align.value = b.align; fields.color.value = b.color || '#1a1d22';
  fields.bold.checked = !!b.bold; fields.visible.checked = b.visible !== false;
  const isMandatory = mandatory.has(b.type);
  fields.visible.disabled = isMandatory;
  fields.note.textContent = isMandatory ? 'Este bloque es obligatorio y no se puede ocultar.' : 'Puedes ocultar este bloque si no lo necesitas.';
  const isLines = b.type === 'lines';
  fields.linesProps.style.display = isLines ? 'block' : 'none';
  if (isLines) {
    fields.colQty.value = b.col_qty ?? 18;
    fields.colPrice.value = b.col_price ?? 28;
    fields.colTotal.value = b.col_total ?? 28;
    fields.rowPad.value = b.row_pad ?? 2;
  }
  blockSelect.value = b.id;
}

function selectBlock(id) {
  selectedId = id;
  renderCanvas();
  syncProps();
}

function applyProps() {
  const b = getBlock(selectedId);
  if (!b) return;
  b.x = parseFloat(fields.x.value || b.x);
  b.y = parseFloat(fields.y.value || b.y);
  b.w = Math.max(5, parseFloat(fields.w.value || b.w));
  b.h = Math.max(5, parseFloat(fields.h.value || b.h));
  b.font_size = Math.max(6, parseFloat(fields.fs.value || b.font_size));
  b.align = fields.align.value;
  b.color = fields.color.value;
  b.bold = fields.bold.checked;
  if (!mandatory.has(b.type)) b.visible = fields.visible.checked;
  if (b.type === 'lines') {
    b.col_qty = Math.max(8, parseFloat(fields.colQty.value || 18));
    b.col_price = Math.max(10, parseFloat(fields.colPrice.value || 28));
    b.col_total = Math.max(10, parseFloat(fields.colTotal.value || 28));
    b.row_pad = Math.max(1, parseFloat(fields.rowPad.value || 2));
  }
  renderCanvas();
  syncProps();
}

for (const el of [fields.x, fields.y, fields.w, fields.h, fields.fs, fields.align, fields.color, fields.bold, fields.visible, fields.colQty, fields.colPrice, fields.colTotal, fields.rowPad]) {
  el.addEventListener('change', () => { applyProps(); const warns = liveWarnings(); if (warns.length) showErr(warns[0]); else showMsg('Cambios sin guardar. Pulsa “Vista previa” o “Guardar plantilla”.'); });
}

blockSelect.addEventListener('change', () => selectBlock(blockSelect.value));

function onPointerDown(e) {
  const handle = e.target.closest('.tpl-handle');
  const box = e.target.closest('.tpl-block');
  if (!box) return;
  const b = getBlock(box.dataset.id);
  if (!b) return;
  selectBlock(b.id);
  const mode = handle ? 'resize' : 'move';
  drag = { mode, id: b.id, startX: e.clientX, startY: e.clientY, origX: b.x, origY: b.y, origW: b.w, origH: b.h };
  try { box.setPointerCapture(e.pointerId); } catch {}
  e.preventDefault();
}

function snap(v) {
  const on = document.getElementById('snap-grid')?.checked;
  return on ? Math.round(v / 5) * 5 : Math.round(v * 2) / 2;
}

function liveWarnings() {
  const warns = [];
  for (const b of layout.blocks) {
    if (b.visible === false) continue;
    if (b.x < 0 || b.y < 0 || b.x + b.w > 210.5 || b.y + b.h > 297.5) warns.push(`${blockLabel(b)} se sale de la hoja`);
  }
  const visible = layout.blocks.filter(b => b.visible !== false);
  for (let i=0;i<visible.length;i++) {
    for (let j=i+1;j<visible.length;j++) {
      const a=visible[i], c=visible[j];
      if (a.x < c.x + c.w && a.x + a.w > c.x && a.y < c.y + c.h && a.y + a.h > c.y) {
        warns.push(`Solapan ${blockLabel(a)} y ${blockLabel(c)}`);
      }
    }
  }
  return warns;
}

canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const b = getBlock(drag.id);
  if (!b) return;
  const dxMm = pxToMm(e.clientX - drag.startX);
  const dyMm = pxToMm(e.clientY - drag.startY);
  if (drag.mode === 'move') {
    b.x = snap(drag.origX + dxMm);
    b.y = snap(drag.origY + dyMm);
  } else {
    b.w = Math.max(5, snap(drag.origW + dxMm));
    b.h = Math.max(5, snap(drag.origH + dyMm));
  }
  renderCanvas();
  syncProps();
  const warns = liveWarnings();
  if (warns.length) showErr(warns[0]); else { err.style.display='none'; }
});

canvas.addEventListener('pointerup', () => { if (drag) { drag = null; showMsg('Cambios sin guardar. Pulsa “Vista previa” o “Guardar plantilla”.'); } });
canvas.addEventListener('pointercancel', () => { drag = null; });

// guide
function refreshGuide() {
  const bg = layout.background || {};
  if (bg.image) {
    guide.src = '/ajustes/plantilla/guia?ts=' + Date.now();
    guide.style.display = 'block';
    guide.style.opacity = String(bg.opacity ?? 0.35);
  } else {
    guide.style.display = 'none';
  }
  const op = Math.round((bg.opacity ?? 0.35) * 100);
  document.getElementById('guide-opacity').value = String(op);
  document.getElementById('guide-opacity-val').textContent = op + '%';
}

document.getElementById('guide-opacity').addEventListener('input', (e) => {
  const v = parseInt(e.target.value, 10) / 100;
  layout.background = layout.background || {};
  layout.background.opacity = v;
  guide.style.opacity = String(v);
  document.getElementById('guide-opacity-val').textContent = e.target.value + '%';
  showMsg('Cambios sin guardar. Pulsa “Vista previa” o “Guardar plantilla”.');
});

document.getElementById('btn-upload-guide').addEventListener('click', async () => {
  const input = document.getElementById('guide-file');
  if (!input.files || !input.files[0]) { showErr('Selecciona una imagen de guía.'); return; }
  const fd = new FormData();
  fd.append('file', input.files[0]);
  showMsg('Subiendo imagen...');
  const res = await fetch('/ajustes/plantilla/guia', { method: 'POST', body: fd });
  const data = await res.json();
  if (!res.ok || !data.ok) { showErr(data.error || 'No se pudo subir la imagen.'); return; }
  layout.background = layout.background || {};
  layout.background.image = data.image;
  refreshGuide();
  loadPreview();
  showMsg('Imagen de guía subida.');
});

document.getElementById('btn-upload-logo').addEventListener('click', async () => {
  const input = document.getElementById('logo-file');
  if (!input.files || !input.files[0]) { showErr('Selecciona un logo.'); return; }
  const fd = new FormData();
  fd.append('file', input.files[0]);
  showMsg('Subiendo logo...');
  const res = await fetch('/ajustes/plantilla/logo', { method: 'POST', body: fd });
  const data = await res.json();
  if (!res.ok || !data.ok) { showErr(data.error || 'No se pudo subir el logo.'); return; }
  // server may have added logo block; reload layout
  const lr = await fetch('/ajustes/plantilla/layout');
  const fresh = await lr.json();
  layout.blocks = fresh.blocks;
  layout.logo = fresh.logo;
  layout.background = fresh.background || layout.background;
  if (!selectedId || !getBlock(selectedId)) selectedId = (layout.blocks[0] || {}).id;
  renderSelect(); renderCanvas(); syncProps(); refreshGuide(); loadPreview();
  showMsg('Logo subido. Guarda la plantilla si ajustas su posición.');
});

document.getElementById('show-guides').addEventListener('change', () => renderCanvas());
document.getElementById('zoom').addEventListener('change', (e) => {
  canvas.style.transform = `scale(${e.target.value})`;
  canvas.style.marginBottom = ((parseFloat(e.target.value) - 1) * 297) + 'mm';
});

// keyboard nudge
document.addEventListener('keydown', (e) => {
  if (!selectedId) return;
  const tag = (document.activeElement?.tagName || '').toLowerCase();
  if (['input', 'select', 'textarea'].includes(tag)) return;
  const step = e.shiftKey ? 1 : 0.5;
  let dx = 0, dy = 0;
  if (e.key === 'ArrowLeft') dx = -step;
  else if (e.key === 'ArrowRight') dx = step;
  else if (e.key === 'ArrowUp') dy = -step;
  else if (e.key === 'ArrowDown') dy = step;
  else return;
  e.preventDefault();
  const b = getBlock(selectedId);
  if (!b) return;
  b.x = Math.round((b.x + dx) * 2) / 2;
  b.y = Math.round((b.y + dy) * 2) / 2;
  renderCanvas(); syncProps();
  const warns = liveWarnings();
  if (warns.length) showErr(warns[0]); else showMsg('Cambios sin guardar. Pulsa “Vista previa” o “Guardar plantilla”.');
});

// save / preview
async function saveLayout() {
  err.style.display = 'none';
  const res = await fetch('/ajustes/plantilla/layout', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(layout),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) { showErr(data.error || 'No se pudo guardar la plantilla.'); return false; }
  showMsg('Plantilla guardada.');
  return true;
}

document.getElementById('btn-save').addEventListener('click', saveLayout);

let previewTimer = null;
function schedulePreview() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(loadPreview, 350);
}

function loadPreview() {
  // Preview uses saved layout file; for live-ish preview we save-then-preview on explicit action.
  // For convenience, render by posting temp layout to preview endpoint via srcdoc fetch.
  const kind = previewKind.value;
  previewFrame.src = '/ajustes/plantilla/preview?kind=' + encodeURIComponent(kind) + '&ts=' + Date.now();
}

document.getElementById('btn-preview').addEventListener('click', async () => {
  // save first so preview reflects current layout
  const ok = await saveLayout();
  if (ok) loadPreview();
});
previewKind.addEventListener('change', loadPreview);

// init
if (!layout.background) layout.background = { image: null, opacity: 0.35 };
for (const b of layout.blocks) ensureBlockDefaults(b);
selectedId = (layout.blocks[0] || {}).id || null;
renderSelect();
renderCanvas();
syncProps();
refreshGuide();
// apply initial zoom
canvas.style.transform = 'scale(0.9)';
canvas.style.marginBottom = ((0.9 - 1) * 297) + 'mm';
loadPreview();
