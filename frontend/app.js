"use strict";

/* =====================================================
   认证（token / 当前用户 / 带鉴权的 fetch）
===================================================== */
let token = localStorage.getItem("ai_retouch_token") || "";
let currentUser = null;

function authFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (token) headers["Authorization"] = "Bearer " + token;
  return fetch(url, { ...options, headers });
}

function setAuth(tk, user) {
  token = tk;
  currentUser = user;
  localStorage.setItem("ai_retouch_token", tk);
}
function clearAuth() {
  token = "";
  currentUser = null;
  localStorage.removeItem("ai_retouch_token");
}

/* =====================================================
   状态
===================================================== */
const state = {
  image: null,           // 原图 Image 对象
  imageBlob: null,       // 原始文件
  imageUrl: null,        // 原图 blob url
  originalImageData: null, // 原图像素缓存（本地滤镜用）
  currentAction: null,   // { type, id }
  rect: null,            // 矩形选区 {x,y,w,h}
  maskBlob: null,        // 涂抹蒙版 blob
  mode: "none",          // "rect" | "mask" | "none"
  inpaintMode: "mask",   // 擦除方式："rect"(框选重绘) | "mask"(涂抹)
  resultUrl: null,
  resultBlob: null,      // 当前结果的 blob（用于「应用为当前图」）
  resultLabel: "",       // 当前结果的标签
  history: [],           // 历史记录 [{id,url,blob,label}]
  drawing: false,
  dragStart: null,
  movingRect: false,     // 是否正在拖动已选定的框
  rectStart: null,       // 拖动框时的起始位置
  // 视图（缩放/平移）
  zoom: 1,
  panX: 0,
  panY: 0,
  panning: false,
  panStart: null,
  spacePressed: false,
  panMode: false,        // 「移动」模式：左键拖拽即平移图片
  filterStrength: 1.0,   // 滤镜/场景强度（0-1）
  selectedModelId: null, // 当前选择的 API 模型（普通用户可选，用于文生图等）
};

/* =====================================================
   DOM
===================================================== */
const $ = (s) => document.querySelector(s);
const imageCanvas = $("#imageCanvas");
const ctx = imageCanvas.getContext("2d");
const imageStage = $("#imageStage");
const dropzone = $("#dropzone");
const fileInput = $("#fileInput");
const stageTip = $("#stageTip");
const toolbarHint = $("#toolbarHint");
const btnClearRect = $("#btnClearRect");
const btnClearMask = $("#btnClearMask");
const btnReplace = $("#btnReplace");
const btnRectRedraw = $("#btnRectRedraw");
const btnPanMode = $("#btnPanMode");
const btnZoomIn = $("#btnZoomIn");
const btnZoomOut = $("#btnZoomOut");
const btnZoomReset = $("#btnZoomReset");
const zoomVal = $("#zoomVal");
const filterStrength = $("#filterStrength");
const sceneStrength = $("#sceneStrength");
const filterStrengthVal = $("#filterStrengthVal");
const sceneStrengthVal = $("#sceneStrengthVal");
const btnRun = $("#btnRun");
const btnApply = $("#btnApply");
const btnDownload = $("#btnDownload");
const statusEl = $("#status");
const previewEmpty = $("#previewEmpty");
const compareOriginal = $("#compareOriginal");
const compareOutput = $("#compareOutput");
const statusDot = $("#statusDot");
const statusText = $("#statusText");
const historySection = $("#historySection");
const historyList = $("#historyList");
const btnClearHistory = $("#btnClearHistory");

const maskCanvas = document.createElement("canvas");
const maskCtx = maskCanvas.getContext("2d");

/* =====================================================
   常量：本地滤镜/场景（纯前端，无 AI）
===================================================== */
const LOCAL_FILTERS = {
  original: { name: "原图" },
  japan_fresh: { name: "日系清新", brightness: 1.08, contrast: 0.96, saturation: 1.05, temperature: -0.04 },
  film: { name: "胶片", saturation: 0.82, contrast: 1.06, temperature: 0.05 },
  bw: { name: "黑白", saturation: 0, contrast: 1.08 },
  warm: { name: "暖阳", temperature: 0.12, brightness: 1.03 },
  cool: { name: "冷调", temperature: -0.12, brightness: 1.02 },
  vintage: { name: "复古", temperature: 0.08, saturation: 0.78, contrast: 0.92 },
  vivid: { name: "鲜明", saturation: 1.22, contrast: 1.1 },
  soft_light: { name: "柔光", brightness: 1.05, contrast: 0.9, saturation: 1.03 },
};
const LOCAL_SCENES = {
  auto: { name: "智能", brightness: 1.05, contrast: 1.06, saturation: 1.08 },
  food: { name: "美食", saturation: 1.22, temperature: 0.08, contrast: 1.06 },
  night: { name: "夜景", brightness: 1.15, contrast: 1.05 },
  portrait: { name: "人像", brightness: 1.05, saturation: 1.04, contrast: 0.95 },
  landscape: { name: "风景", saturation: 1.18, contrast: 1.12 },
  backlit: { name: "逆光", brightness: 1.12, contrast: 1.02 },
};
const FILTER_COLORS = {
  original: "linear-gradient(135deg,#c9c2b8,#e8e4dc)",
  japan_fresh: "linear-gradient(135deg,#cfe8e6,#f4f1e8)",
  film: "linear-gradient(135deg,#d9c9a3,#8f8068)",
  bw: "linear-gradient(135deg,#3a3a3a,#9a9a9a)",
  warm: "linear-gradient(135deg,#f5d3a0,#e08a4a)",
  cool: "linear-gradient(135deg,#a8c8e8,#5a7ea8)",
  vintage: "linear-gradient(135deg,#c9a07a,#7a5c3a)",
  vivid: "linear-gradient(135deg,#e8545a,#4a90e2,#52c46a)",
  soft_light: "linear-gradient(135deg,#f2dcd4,#e8e0f0)",
};
const SCENE_EMOJI = { auto: "✨", food: "🍜", night: "🌙", portrait: "👤", landscape: "🏔", backlit: "☀️" };
const TOOLS = [
  { id: "enhance", name: "画质增强", emoji: "✨" },
  { id: "remove_bg", name: "一键抠图", emoji: "🫥" },
  { id: "upscale", name: "超分放大", emoji: "🔍" },
  { id: "inpaint", name: "智能擦除", emoji: "🧽" },
  { id: "text2img", name: "文生图", emoji: "🎨" },
  { id: "instruct_edit", name: "指令编辑", emoji: "💬" },
];

/* =====================================================
   工具函数
===================================================== */
function setStatus(msg, type) {
  statusEl.textContent = msg || "";
  statusEl.className = "status" + (type ? " " + type : "");
}
function fmt(v) { const n = parseFloat(v); return (n >= 0 ? "+" : "") + n.toFixed(2); }

/* =====================================================
   本地滤镜引擎（纯前端 Canvas，无 AI）
===================================================== */
function applyLocalPreset(imageData, params) {
  const src = imageData.data;
  const data = new Uint8ClampedArray(src);
  for (let i = 0; i < data.length; i += 4) {
    let r = data[i], g = data[i + 1], b = data[i + 2];
    if (params.brightness) { r *= params.brightness; g *= params.brightness; b *= params.brightness; }
    if (params.contrast) {
      r = (r - 128) * params.contrast + 128;
      g = (g - 128) * params.contrast + 128;
      b = (b - 128) * params.contrast + 128;
    }
    if (params.saturation !== undefined) {
      const gray = 0.299 * r + 0.587 * g + 0.114 * b;
      r = gray + (r - gray) * params.saturation;
      g = gray + (g - gray) * params.saturation;
      b = gray + (b - gray) * params.saturation;
    }
    if (params.temperature) {
      r *= 1 + params.temperature * 0.25;
      b *= 1 - params.temperature * 0.25;
    }
    data[i] = r; data[i + 1] = g; data[i + 2] = b;
  }
  return new ImageData(data, imageData.width, imageData.height);
}

function currentPresetParams() {
  const a = state.currentAction;
  if (!a) return null;
  if (a.type === "filter") return LOCAL_FILTERS[a.id];
  if (a.type === "scene") return LOCAL_SCENES[a.id];
  return null;
}

function isLocalAction() {
  const a = state.currentAction;
  return a && (a.type === "filter" || a.type === "scene");
}

/* 按强度插值滤镜参数：strength=0 为原图，1 为完整效果 */
const PARAM_DEFAULTS = { brightness: 1, contrast: 1, saturation: 1, temperature: 0 };
function strengthParams(params, strength) {
  const out = {};
  for (const [k, v] of Object.entries(params)) {
    if (k === "name") { out[k] = v; continue; }
    const d = PARAM_DEFAULTS[k] ?? 1;
    out[k] = d + (v - d) * strength;
  }
  return out;
}

/* 设置滤镜强度（滤镜/场景两个滑杆同步） */
function setFilterStrength(val) {
  state.filterStrength = val / 100;
  filterStrength.value = val;
  sceneStrength.value = val;
  filterStrengthVal.textContent = val + "%";
  sceneStrengthVal.textContent = val + "%";
  if (isLocalAction() && state.image) {
    redraw();
    updateLocalPreview();
  }
}

/* =====================================================
   后端连接
===================================================== */
async function checkBackend() {
  try {
    const r = await authFetch("/api/health");
    if (r.ok) { statusDot.classList.add("on"); statusText.textContent = "后端已连接"; }
    else { statusText.textContent = "后端异常"; }
  } catch (e) { statusDot.classList.remove("on"); statusText.textContent = "后端未连接"; }
}

/* =====================================================
   分组折叠
===================================================== */
document.querySelectorAll(".group-title").forEach((btn) => {
  btn.addEventListener("click", () => {
    const body = document.getElementById("group-" + btn.dataset.group);
    const isOpen = !body.classList.contains("closed");
    body.classList.toggle("closed", isOpen);
    btn.classList.toggle("collapsed", isOpen);
  });
});

/* =====================================================
   渲染：滤镜/场景（本地）/人像（后端）/工具
===================================================== */
function renderFilters() {
  const grid = $("#filterGrid");
  grid.innerHTML = "";
  Object.entries(LOCAL_FILTERS).forEach(([id, f]) => {
    const div = document.createElement("div");
    div.className = "filter-item" + (id === "japan_fresh" ? " active" : "");
    div.dataset.id = id;
    div.innerHTML = `<div class="filter-thumb" style="background:${FILTER_COLORS[id] || "#ccc"}"></div>
                     <span class="filter-name">${f.name}</span>`;
    div.addEventListener("click", () => selectAction("filter", id, div));
    grid.appendChild(div);
  });
  state.currentAction = { type: "filter", id: "japan_fresh" };
}

function renderScenes() {
  const grid = $("#sceneGrid");
  grid.innerHTML = "";
  Object.entries(LOCAL_SCENES).forEach(([id, s]) => {
    const div = document.createElement("div");
    div.className = "scene-item";
    div.dataset.id = id;
    div.innerHTML = `<span class="scene-emoji">${SCENE_EMOJI[id] || "🎨"}</span>${s.name}`;
    div.addEventListener("click", () => selectAction("scene", id, div));
    grid.appendChild(div);
  });
}

async function loadPortrait() {
  try {
    const r = await authFetch("/api/portrait/actions");
    const d = await r.json();
    const list = $("#portraitList");
    list.innerHTML = "";
    d.actions.forEach((a) => {
      const div = document.createElement("div");
      div.className = "portrait-item" + (a.available ? "" : " disabled");
      div.dataset.id = a.id;
      div.innerHTML = `<span>${a.name}</span>${a.available ? "" : '<span class="badge soon">待接入</span>'}`;
      div.addEventListener("click", () => {
        if (!a.available) { setStatus(`「${a.name}」${a.note || "暂未接入"}`, "error"); return; }
        selectAction("portrait", a.id, div);
      });
      list.appendChild(div);
    });
  } catch (e) { $("#portraitList").innerHTML = '<span class="model-empty">加载失败</span>'; }
}

function renderTools() {
  const grid = $("#toolGrid");
  grid.innerHTML = "";
  TOOLS.forEach((t) => {
    const btn = document.createElement("button");
    btn.className = "tool";
    btn.dataset.id = t.id;
    btn.innerHTML = `<span class="tool-emoji">${t.emoji}</span><span>${t.name}</span>`;
    btn.addEventListener("click", () => selectAction("tool", t.id, btn));
    grid.appendChild(btn);
  });
}

/* =====================================================
   功能选择
===================================================== */
function selectAction(type, id, el) {
  const scope = el.closest(".group-body");
  scope.querySelectorAll(".active").forEach((n) => n.classList.remove("active"));
  el.classList.add("active");
  state.currentAction = { type, id };
  state.rect = null;
  // 选择功能时退出移动模式
  state.panMode = false;
  btnPanMode.classList.remove("active");
  updateCursor();
  // 侧栏「擦除」工具默认涂抹；「框选重绘」按钮单独设为框选
  if (type === "tool" && id === "inpaint") state.inpaintMode = "mask";

  if (type === "filter" || type === "scene") {
    $("#params").innerHTML = "";
    btnRun.style.display = "none";   // 本地即时预览，无需后端
    $("#strengthRow").style.display = "none";
    const isOriginal = type === "filter" && id === "original";
    updateMode();
    updateLocalPreview();            // 即时应用（内部 setResult 会显示应用按钮）
    // 原图滤镜 / 无图时隐藏「应用」按钮（应用原图无意义）
    btnApply.style.display = (isOriginal || !state.image) ? "none" : "";
  } else {
    btnRun.style.display = "";
    btnApply.style.display = "none";
    if (type === "portrait") {
      $("#params").innerHTML = "";
      $("#strengthRow").style.display = "flex";
      bindRange("strength", "strengthVal", (v) => parseFloat(v).toFixed(1));
    } else if (type === "tool") {
      $("#strengthRow").style.display = "none";
      renderToolParams(id);
    }
    updateMode();
    if (state.image) redraw();
    updateRunState();
  }
}

function updateMode() {
  const a = state.currentAction;
  if (!a) return;
  let mode = "none", tip = "";
  if (a.type === "portrait") { mode = "rect"; tip = "框选要美化的区域（可选）"; }
  else if (a.type === "tool" && a.id === "instruct_edit") { mode = "rect"; tip = "框选要调整的区域 + 输入指令"; }
  else if (a.type === "tool" && a.id === "inpaint") {
    mode = state.inpaintMode;
    tip = mode === "rect" ? "拖拽框选要重绘的区域" : "涂抹要擦除的区域";
  }

  state.mode = mode;
  stageTip.textContent = tip;
  stageTip.style.display = tip ? "block" : "none";
  btnClearRect.style.display = mode === "rect" ? "" : "none";
  btnClearMask.style.display = mode === "mask" ? "" : "none";
  btnRectRedraw.classList.toggle("active", a.type === "tool" && a.id === "inpaint" && mode === "rect");
}

/* =====================================================
   工具参数表单
===================================================== */
function renderToolParams(toolId) {
  const box = $("#params");
  if (toolId === "enhance") {
    box.innerHTML = `
      <div class="param-row"><label>自动增强 <input type="checkbox" id="p_auto" checked></label></div>
      <div class="param-row"><label>亮度 <span class="range-val" id="p_b_v">+0.06</span></label><input type="range" id="p_b" min="-0.5" max="0.5" step="0.02" value="0.06"></div>
      <div class="param-row"><label>对比度 <span class="range-val" id="p_c_v">+0.12</span></label><input type="range" id="p_c" min="-0.5" max="0.5" step="0.02" value="0.12"></div>
      <div class="param-row"><label>饱和度 <span class="range-val" id="p_s_v">+0.15</span></label><input type="range" id="p_s" min="-0.5" max="0.5" step="0.02" value="0.15"></div>`;
    bindRange("p_b", "p_b_v", fmt); bindRange("p_c", "p_c_v", fmt); bindRange("p_s", "p_s_v", fmt);
  } else if (toolId === "remove_bg") {
    box.innerHTML = `<div class="param-row"><label>替换背景色（可选）</label><input type="color" id="p_bg" value="#ffffff"><span id="p_bg_l" style="font-size:11px;color:var(--muted);margin-left:6px">#ffffff</span></div>`;
    $("#p_bg").addEventListener("input", () => $("#p_bg_l").textContent = $("#p_bg").value);
  } else if (toolId === "upscale") {
    box.innerHTML = `<div class="param-row"><label>放大倍数</label><select id="p_scale"><option value="2">2x</option><option value="4">4x</option></select></div>`;
  } else if (toolId === "inpaint") {
    box.innerHTML = `<div class="param-row"><label>补充提示词（可选）</label><input type="text" id="p_prompt" placeholder="如：clean background"></div>`;
  } else if (toolId === "text2img") {
    box.innerHTML = `
      <div class="param-row"><label>描述 prompt</label><textarea id="p_prompt" placeholder="如：a cozy japanese cafe, warm light"></textarea></div>
      <div class="param-row"><label>负面（可选）</label><input type="text" id="p_negative"></div>
      <div class="param-row"><label>尺寸</label><select id="p_size"><option value="512">512×512</option><option value="768">768×768</option></select></div>`;
  } else if (toolId === "instruct_edit") {
    box.innerHTML = `
      <div class="param-row"><label>编辑指令</label><textarea id="p_prompt" placeholder="如：把天空换成星空 / 去掉右边路人"></textarea></div>
      <div class="param-row"><label>图像保留度 <span class="range-val" id="p_ig_v">1.5</span></label><input type="range" id="p_ig" min="1" max="2.5" step="0.1" value="1.5"></div>`;
    bindRange("p_ig", "p_ig_v", (v) => parseFloat(v).toFixed(1));
  }
}
function bindRange(inputId, valId, fmtFn) {
  const el = $("#" + inputId), v = $("#" + valId);
  if (el) el.addEventListener("input", () => v.textContent = fmtFn(el.value));
}

/* =====================================================
   模型管理
===================================================== */
async function loadCustomModels() {
  try {
    const r = await authFetch("/api/custom-models");
    const d = await r.json();
    const list = $("#modelList");
    const isAdmin = currentUser && currentUser.role === "admin";
    // 管理员显示添加表单，普通用户仅可查看/选择
    $("#modelForm").style.display = isAdmin ? "" : "none";
    if (!d.models.length) {
      list.innerHTML = `<div class="model-empty">${isAdmin ? "尚未添加模型（管理员可添加）" : "暂无可用模型，请联系管理员添加"}</div>`;
      return;
    }
    list.innerHTML = "";
    d.models.forEach((m) => {
      const div = document.createElement("div");
      div.className = "model-item" + (state.selectedModelId === m.id ? " selected" : "");
      div.innerHTML = `<span class="model-item-main">
        <span class="model-item-name">${m.name}</span>
        <span class="model-item-type">${m.model_name}</span>
      </span>`;
      const ops = document.createElement("span");
      ops.className = "model-item-ops";
      const selBtn = document.createElement("button");
      selBtn.className = "model-item-select";
      selBtn.textContent = state.selectedModelId === m.id ? "✓ 使用中" : "选择";
      selBtn.addEventListener("click", () => {
        state.selectedModelId = m.id;
        setStatus(`已选择模型：${m.name}（${m.model_name}）`, "ok");
        loadCustomModels();
      });
      ops.appendChild(selBtn);
      if (isAdmin) {
        const delBtn = document.createElement("button");
        delBtn.className = "model-item-del";
        delBtn.textContent = "×";
        delBtn.title = "删除";
        delBtn.addEventListener("click", async () => {
          if (!confirm(`确认删除模型 ${m.name}？`)) return;
          await authFetch(`/api/custom-models/${m.id}`, { method: "DELETE" });
          if (state.selectedModelId === m.id) state.selectedModelId = null;
          loadCustomModels();
        });
        ops.appendChild(delBtn);
      }
      div.appendChild(ops);
      list.appendChild(div);
    });
  } catch (e) { $("#modelList").innerHTML = '<div class="model-empty">加载失败</div>'; }
}
$("#btnAddModel").addEventListener("click", async () => {
  const name = $("#modelName").value.trim();
  const base_url = $("#modelBaseUrl").value.trim();
  const api_key = $("#modelApiKey").value.trim();
  const model_name = $("#modelModelName").value.trim();
  if (!name || !base_url || !api_key || !model_name) {
    setStatus("请完整填写 Base URL、API Key、模型名称", "error"); return;
  }
  const body = { name, base_url, api_key, model_name };
  try {
    const r = await authFetch("/api/custom-models", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) { const e = await r.json(); throw new Error(e.detail || "添加失败"); }
    $("#modelName").value = $("#modelBaseUrl").value = $("#modelApiKey").value = $("#modelModelName").value = "";
    setStatus("模型已添加", "ok");
    loadCustomModels();
  } catch (e) { setStatus(e.message, "error"); }
});

/* =====================================================
   上传与绘制
===================================================== */
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => { e.preventDefault(); dropzone.classList.remove("dragover"); if (e.dataTransfer.files.length) loadImageFile(e.dataTransfer.files[0]); });
fileInput.addEventListener("change", () => { if (fileInput.files.length) loadImageFile(fileInput.files[0]); });
$("#btnReplace").addEventListener("click", () => fileInput.click());

function loadImageFile(file) {
  if (!file.type.startsWith("image/")) { setStatus("请上传图片文件", "error"); return; }
  const url = URL.createObjectURL(file);
  const img = new Image();
  img.onload = () => {
    if (state.imageUrl) URL.revokeObjectURL(state.imageUrl);
    state.image = img;
    state.imageBlob = file;
    state.imageUrl = url;
    state.rect = null;
    state.maskBlob = null;
    dropzone.style.display = "none";
    imageStage.style.display = "block";   // 先显示，确保 fitZoom 能取到容器尺寸
    setupCanvas();
    btnReplace.style.display = "";
    toolbarHint.textContent = `${img.naturalWidth} × ${img.naturalHeight}`;
    if (isLocalAction()) updateLocalPreview();
    else redraw();
    updateRunState();
  };
  img.src = url;
}

function setupCanvas() {
  imageCanvas.width = state.image.naturalWidth;
  imageCanvas.height = state.image.naturalHeight;
  ctx.drawImage(state.image, 0, 0);
  state.originalImageData = ctx.getImageData(0, 0, imageCanvas.width, imageCanvas.height);
  maskCanvas.width = state.image.naturalWidth;
  maskCanvas.height = state.image.naturalHeight;
  maskCtx.fillStyle = "#000";
  maskCtx.fillRect(0, 0, maskCanvas.width, maskCanvas.height);
  fitZoom();   // 适配容器 + 居中
}

/* =====================================================
   视图：缩放 / 平移
===================================================== */
function applyView() {
  const w = state.image.naturalWidth * state.zoom;
  const h = state.image.naturalHeight * state.zoom;
  imageCanvas.style.width = w + "px";
  imageCanvas.style.height = h + "px";
  imageCanvas.style.left = state.panX + "px";
  imageCanvas.style.top = state.panY + "px";
  zoomVal.textContent = Math.round(state.zoom * 100) + "%";
}

/* 统一光标：移动/平移时抓取，否则十字 */
function updateCursor() {
  const c = (state.panMode || state.spacePressed || state.panning) ? "grabbing" : "crosshair";
  imageStage.style.cursor = c;
  imageCanvas.style.cursor = c;
}

function fitZoom() {
  if (!state.image) return;
  const stageW = imageStage.clientWidth;
  const stageH = imageStage.clientHeight;
  const fit = Math.min(stageW / state.image.naturalWidth, stageH / state.image.naturalHeight, 1);
  state.zoom = Math.max(0.05, fit);
  centerView();
}

function centerView() {
  const w = state.image.naturalWidth * state.zoom;
  const h = state.image.naturalHeight * state.zoom;
  state.panX = (imageStage.clientWidth - w) / 2;
  state.panY = (imageStage.clientHeight - h) / 2;
  applyView();
}

function zoomAt(factor, cx, cy) {
  // cx, cy 为鼠标相对 imageStage 的坐标；缩放后保持鼠标下的点不动
  const stageRect = imageStage.getBoundingClientRect();
  const mx = (cx ?? (stageRect.left + stageRect.width / 2)) - stageRect.left;
  const my = (cy ?? (stageRect.top + stageRect.height / 2)) - stageRect.top;
  const px = (mx - state.panX) / state.zoom;  // 鼠标下点对应的原图像素坐标
  const py = (my - state.panY) / state.zoom;
  const newZoom = Math.min(6, Math.max(0.05, state.zoom * factor));
  state.zoom = newZoom;
  state.panX = mx - px * newZoom;
  state.panY = my - py * newZoom;
  clampPan();
  applyView();
}

/* 限制平移范围：图片边缘至少保留一部分在画布内，避免拖丢 */
function clampPan() {
  if (!state.image) return;
  const w = state.image.naturalWidth * state.zoom;
  const h = state.image.naturalHeight * state.zoom;
  const stageW = imageStage.clientWidth;
  const stageH = imageStage.clientHeight;
  // 扩大移动范围：图片可拖到画布边缘甚至略微超出，仅保证至少 keep 可见（不拖丢）
  // keep = 图片尺寸的 15%，但不超过 40px —— 大图几乎可贴边，小图保留一截可见
  const keepX = Math.min(40, w * 0.15);
  const keepY = Math.min(40, h * 0.15);
  state.panX = Math.min(stageW - keepX, Math.max(keepX - w, state.panX));
  state.panY = Math.min(stageH - keepY, Math.max(keepY - h, state.panY));
}

function redraw() {
  if (!state.image) return;
  if (isLocalAction()) {
    const params = currentPresetParams();
    const interpolated = strengthParams(params || {}, state.filterStrength);
    const out = applyLocalPreset(state.originalImageData, interpolated);
    ctx.putImageData(out, 0, 0);
    return;
  }
  ctx.clearRect(0, 0, imageCanvas.width, imageCanvas.height);
  ctx.drawImage(state.image, 0, 0);
  if (state.mode === "rect" && state.rect) drawRectOverlay();
  if (state.mode === "mask") drawMaskOverlay();
}

function drawRectOverlay() {
  const { x, y, w, h } = state.rect;
  ctx.save();
  // 遮罩：evenodd 路径，框外暗、框内保持原图清晰
  ctx.beginPath();
  ctx.rect(0, 0, imageCanvas.width, imageCanvas.height);
  ctx.rect(x, y, w, h);
  ctx.fillStyle = "rgba(0,0,0,0.35)";
  ctx.fill("evenodd");
  // 边框：实线主色
  const lineW = Math.max(2, imageCanvas.width * 0.003);
  ctx.strokeStyle = "#e8a75c";
  ctx.lineWidth = lineW;
  ctx.strokeRect(x, y, w, h);
  // 四角锚点（表示可拖动）
  const s = Math.max(8, imageCanvas.width * 0.012);
  ctx.fillStyle = "#fff";
  ctx.strokeStyle = "#e8a75c";
  ctx.lineWidth = 2;
  [[x, y], [x + w, y], [x, y + h], [x + w, y + h]].forEach(([cx, cy]) => {
    ctx.fillRect(cx - s / 2, cy - s / 2, s, s);
    ctx.strokeRect(cx - s / 2, cy - s / 2, s, s);
  });
  // 尺寸标签
  const label = `${Math.round(w)} × ${Math.round(h)}`;
  const fs = Math.max(11, imageCanvas.width * 0.014);
  ctx.font = `${fs}px -apple-system, sans-serif`;
  const tw = ctx.measureText(label).width;
  const lx = x;
  const ly = y - 26 > 10 ? y - 26 : y + 8;
  ctx.fillStyle = "rgba(0,0,0,0.72)";
  ctx.fillRect(lx, ly, tw + 14, fs + 10);
  ctx.fillStyle = "#fff";
  ctx.fillText(label, lx + 7, ly + fs + 1);
  ctx.restore();
}
function drawMaskOverlay() {
  ctx.save();
  ctx.globalAlpha = 0.45;
  ctx.drawImage(maskCanvas, 0, 0);
  ctx.globalCompositeOperation = "source-in";
  ctx.fillStyle = "#e05a4a";
  ctx.fillRect(0, 0, imageCanvas.width, imageCanvas.height);
  ctx.restore();
}

/* =====================================================
   鼠标交互
===================================================== */
function canvasPos(e) {
  const rect = imageCanvas.getBoundingClientRect();
  return { x: (e.clientX - rect.left) * (imageCanvas.width / rect.width), y: (e.clientY - rect.top) * (imageCanvas.height / rect.height) };
}
function pointInRect(p, r) {
  return p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h;
}
/* 限制选框在图片边界内 */
function clampRect() {
  const r = state.rect;
  if (!r) return;
  r.x = Math.max(0, Math.min(r.x, imageCanvas.width - r.w));
  r.y = Math.max(0, Math.min(r.y, imageCanvas.height - r.h));
  redraw();
}

imageStage.addEventListener("mousedown", (e) => {
  if (!state.image) return;
  // 平移：移动模式下的左键、鼠标中键、或 空格 + 左键
  if ((state.panMode && e.button === 0) || e.button === 1 || (e.button === 0 && state.spacePressed)) {
    e.preventDefault();
    state.panning = true;
    state.panStart = { x: e.clientX - state.panX, y: e.clientY - state.panY };
    imageStage.classList.add("panning");
    updateCursor();
    return;
  }
  // 框选/涂抹：左键落在图片(canvas)上，且非本地滤镜
  if (e.button !== 0 || isLocalAction()) return;
  if (e.target !== imageCanvas) return;
  const p = canvasPos(e);
  if (state.mode === "rect") {
    // 点在已有框内 → 拖动整个框；否则拖新框
    if (state.rect && pointInRect(p, state.rect)) {
      state.movingRect = true;
      state.dragStart = p;
      state.rectStart = { x: state.rect.x, y: state.rect.y };
      return;
    }
    state.drawing = true;
    state.dragStart = p;
    state.rect = { x: p.x, y: p.y, w: 0, h: 0 };
  } else if (state.mode === "mask") {
    state.drawing = true;
    state.dragStart = p;
    drawMaskDot(p);
  }
});
imageStage.addEventListener("mousemove", (e) => {
  if (state.panning) {
    state.panX = e.clientX - state.panStart.x;
    state.panY = e.clientY - state.panStart.y;
    clampPan();
    applyView();
    return;
  }
  if (state.movingRect) {
    const p = canvasPos(e);
    state.rect.x = state.rectStart.x + (p.x - state.dragStart.x);
    state.rect.y = state.rectStart.y + (p.y - state.dragStart.y);
    redraw();
    return;
  }
  if (!state.drawing || !state.image) {
    // 非拖拽：框内 hover 显示移动光标
    if (state.mode === "rect" && state.rect && !state.panMode && !state.spacePressed && e.target === imageCanvas) {
      const p = canvasPos(e);
      imageCanvas.style.cursor = pointInRect(p, state.rect) ? "move" : "crosshair";
    }
    return;
  }
  const p = canvasPos(e);
  if (state.mode === "rect") { state.rect.w = p.x - state.dragStart.x; state.rect.h = p.y - state.dragStart.y; redraw(); }
  else if (state.mode === "mask") drawMaskDot(p);
});
window.addEventListener("mouseup", () => {
  if (state.panning) {
    state.panning = false;
    imageStage.classList.remove("panning");
    updateCursor();
    return;
  }
  if (state.movingRect) {
    state.movingRect = false;
    clampRect();
    return;
  }
  if (!state.drawing) return;
  state.drawing = false;
  if (state.mode === "rect") normalizeRect();
  if (state.mode === "mask") maskToBlob();
});

// 滚轮缩放（以鼠标为中心）
imageStage.addEventListener("wheel", (e) => {
  if (!state.image) return;
  e.preventDefault();
  const factor = e.deltaY < 0 ? 1.1 : 1 / 1.1;
  zoomAt(factor, e.clientX, e.clientY);
}, { passive: false });

// 空格键：按住时空格+左键 = 平移；Esc 取消框选
window.addEventListener("keydown", (e) => {
  if (e.code === "Space") { state.spacePressed = true; updateCursor(); }
  if (e.code === "Escape") {
    if (state.rect) { state.rect = null; redraw(); setStatus("已取消框选", ""); }
    else if (state.panMode) { state.panMode = false; btnPanMode.classList.remove("active"); updateCursor(); }
  }
});
window.addEventListener("keyup", (e) => {
  if (e.code === "Space") { state.spacePressed = false; updateCursor(); }
});

// 视图控制按钮
btnZoomIn.addEventListener("click", () => state.image && zoomAt(1.25));
btnZoomOut.addEventListener("click", () => state.image && zoomAt(0.8));
btnZoomReset.addEventListener("click", () => { if (state.image) fitZoom(); });

// 滤镜/场景强度滑杆（两个滑杆同步）
filterStrength.addEventListener("input", () => setFilterStrength(parseInt(filterStrength.value, 10)));
sceneStrength.addEventListener("input", () => setFilterStrength(parseInt(sceneStrength.value, 10)));

// 「移动」按钮：切换移动模式（左键拖拽平移图片）
btnPanMode.addEventListener("click", () => {
  if (!state.image) { setStatus("请先上传图片", "error"); return; }
  state.panMode = !state.panMode;
  btnPanMode.classList.toggle("active", state.panMode);
  updateCursor();
  if (state.panMode) {
    state.drawing = false;
    setStatus("移动模式：按住左键拖拽可移动图片，再点「移动」退出", "ok");
  } else {
    setStatus("已退出移动模式", "");
  }
});

// 「框选重绘」按钮：进入框选重绘模式（inpaint + 框选）
btnRectRedraw.addEventListener("click", () => {
  if (!state.image) { setStatus("请先上传图片", "error"); return; }
  state.inpaintMode = "rect";
  state.panMode = false;   // 退出移动模式
  btnPanMode.classList.remove("active");
  updateCursor();
  // 高亮框选重绘按钮，取消侧栏工具高亮
  document.querySelectorAll("#toolGrid .tool").forEach((t) => t.classList.remove("active"));
  document.querySelectorAll("#portraitList .portrait-item").forEach((t) => t.classList.remove("active"));
  document.querySelectorAll("#filterGrid .filter-item, #sceneGrid .scene-item").forEach((t) => t.classList.remove("active"));
  state.currentAction = { type: "tool", id: "inpaint" };
  state.rect = null;
  $("#params").innerHTML = "";
  $("#strengthRow").style.display = "none";
  btnRun.style.display = "";
  btnApply.style.display = "none";
  renderToolParams("inpaint");
  updateMode();
  if (state.image) redraw();
  updateRunState();
});
function normalizeRect() {
  const r = state.rect;
  if (!r) return;
  const x = Math.min(r.x, r.x + r.w), y = Math.min(r.y, r.y + r.h);
  const w = Math.abs(r.w), h = Math.abs(r.h);
  if (w < 4 || h < 4) { state.rect = null; redraw(); return; }
  state.rect = { x, y, w, h };
  clampRect();
}
function drawMaskDot(p) {
  const r = Math.max(14, imageCanvas.width * 0.035);
  maskCtx.fillStyle = "#fff";
  maskCtx.beginPath();
  maskCtx.arc(p.x, p.y, r, 0, Math.PI * 2);
  maskCtx.fill();
  redraw();
}
function maskToBlob() {
  return new Promise((resolve) => maskCanvas.toBlob((b) => { state.maskBlob = b; resolve(b); }, "image/png"));
}
$("#btnClearRect").addEventListener("click", () => { state.rect = null; redraw(); setStatus("已取消框选", ""); });
$("#btnClearMask").addEventListener("click", () => {
  maskCtx.fillStyle = "#000";
  maskCtx.fillRect(0, 0, maskCanvas.width, maskCanvas.height);
  state.maskBlob = null;
  redraw();
});

/* =====================================================
   结果与历史记录
===================================================== */
function setResult(blob, label) {
  if (!blob) return;
  if (state.resultUrl) URL.revokeObjectURL(state.resultUrl);   // 历史项持有独立 URL，安全释放旧的
  const url = URL.createObjectURL(blob);
  state.resultBlob = blob;
  state.resultLabel = label;
  state.resultUrl = url;
  compareOriginal.src = state.imageUrl || "";
  compareOutput.src = url;
  previewEmpty.style.display = "none";
  btnDownload.href = url;
  btnDownload.style.display = "";
  btnApply.style.display = "";   // 有结果即可「应用为当前图」
}

function addHistory(blob, label) {
  const item = {
    id: Date.now().toString(36) + Math.random().toString(36).slice(2, 5),
    url: URL.createObjectURL(blob), blob, label,
  };
  state.history.unshift(item);
  if (state.history.length > 20) {
    const removed = state.history.pop();
    URL.revokeObjectURL(removed.url);
  }
  renderHistory();
}

function renderHistory() {
  historySection.style.display = state.history.length ? "" : "none";
  historyList.innerHTML = "";
  state.history.forEach((h) => {
    const div = document.createElement("div");
    div.className = "history-item" + (h.url === state.resultUrl ? " current" : "");
    div.innerHTML = `<img src="${h.url}" alt="" /><span class="history-label">${h.label}</span>`;
    div.title = h.label;
    div.addEventListener("click", () => loadHistory(h));
    historyList.appendChild(div);
  });
}

function loadHistory(h) {
  state.resultUrl = h.url;
  state.resultBlob = h.blob;
  state.resultLabel = h.label;
  compareOutput.src = h.url;
  btnDownload.href = h.url;
  btnApply.style.display = "";
  renderHistory();
  setStatus(`已回看：${h.label}`, "ok");
}

function clearHistory() {
  state.history.forEach((h) => URL.revokeObjectURL(h.url));
  state.history = [];
  renderHistory();
}
btnClearHistory.addEventListener("click", clearHistory);

/* 本地滤镜/场景即时预览（不记历史，避免拖动强度时刷屏） */
function updateLocalPreview() {
  if (!state.image) return;
  redraw();
  const name = currentPresetParams()?.name || "";
  const label = (state.currentAction?.type === "filter" ? "滤镜·" : "场景·") + name;
  imageCanvas.toBlob((blob) => setResult(blob, label), "image/png");
  setStatus("本地预览（无 AI）", "ok");
}

/* 把当前结果固化为新当前图，之后可继续 AI 局部调整（滤镜与 AI 结果通用） */
function applyResult() {
  const blob = state.resultBlob;
  if (!blob) return;
  addHistory(blob, state.resultLabel || "处理结果");   // 应用前先记入历史
  const url = URL.createObjectURL(blob);
  const img = new Image();
  img.onload = () => {
    if (state.imageUrl) URL.revokeObjectURL(state.imageUrl);
    state.image = img;
    state.imageBlob = blob;
    state.imageUrl = url;
    state.rect = null;
    state.maskBlob = null;
    imageCanvas.width = img.naturalWidth;
    imageCanvas.height = img.naturalHeight;
    ctx.drawImage(img, 0, 0);
    state.originalImageData = ctx.getImageData(0, 0, imageCanvas.width, imageCanvas.height);
    maskCanvas.width = img.naturalWidth;
    maskCanvas.height = img.naturalHeight;
    maskCtx.fillStyle = "#000";
    maskCtx.fillRect(0, 0, maskCanvas.width, maskCanvas.height);
    fitZoom();
    // 重置为「原图」滤镜态，清空所有选中
    state.currentAction = { type: "filter", id: "original" };
    state.filterStrength = 1.0;
    filterStrength.value = 100; sceneStrength.value = 100;
    filterStrengthVal.textContent = "100%"; sceneStrengthVal.textContent = "100%";
    document.querySelectorAll("#filterGrid .filter-item").forEach((n) => n.classList.toggle("active", n.dataset.id === "original"));
    document.querySelectorAll("#sceneGrid .scene-item").forEach((n) => n.classList.remove("active"));
    document.querySelectorAll("#toolGrid .tool").forEach((n) => n.classList.remove("active"));
    document.querySelectorAll("#portraitList .portrait-item").forEach((n) => n.classList.remove("active"));
    $("#params").innerHTML = "";
    $("#strengthRow").style.display = "none";
    btnApply.style.display = "none";
    btnRun.style.display = "";
    updateMode();
    compareOriginal.src = url;
    compareOutput.src = "";
    toolbarHint.textContent = `${img.naturalWidth} × ${img.naturalHeight}`;
    setStatus("效果已应用为当前图，可继续选择其他功能", "ok");
    updateRunState();
  };
  img.src = url;
}
btnApply.addEventListener("click", applyResult);

/* =====================================================
   生成预览（AI 工具）
===================================================== */
function updateRunState() {
  const a = state.currentAction;
  if (!a || isLocalAction()) { btnRun.disabled = true; return; }
  const needImage = !(a.type === "tool" && a.id === "text2img");
  btnRun.disabled = needImage && !state.imageBlob;
}
function appendCrop(fd) {
  if (state.mode === "rect" && state.rect) {
    fd.append("x", Math.round(state.rect.x));
    fd.append("y", Math.round(state.rect.y));
    fd.append("w", Math.round(state.rect.w));
    fd.append("h", Math.round(state.rect.h));
  }
}
function buildRequest() {
  const a = state.currentAction;
  if (!a) return null;
  const fd = new FormData();
  if (a.type === "portrait") {
    fd.append("image", state.imageBlob);
    fd.append("action", a.id);
    fd.append("strength", $("#strength")?.value || "1");
    appendCrop(fd);
    return { url: "/api/portrait", fd };
  }
  const t = a.id;
  if (t === "enhance") {
    fd.append("image", state.imageBlob);
    fd.append("auto", $("#p_auto").checked ? "true" : "false");
    fd.append("brightness", $("#p_b")?.value || "0.06");
    fd.append("contrast", $("#p_c")?.value || "0.12");
    fd.append("saturation", $("#p_s")?.value || "0.15");
    return { url: "/api/enhance", fd };
  }
  if (t === "remove_bg") {
    fd.append("image", state.imageBlob);
    const bg = $("#p_bg")?.value;
    if (bg && bg !== "#ffffff") fd.append("background", bg);
    return { url: "/api/remove-bg", fd };
  }
  if (t === "upscale") {
    fd.append("image", state.imageBlob);
    fd.append("scale", $("#p_scale")?.value || "2");
    return { url: "/api/upscale", fd };
  }
  if (t === "inpaint") {
    fd.append("image", state.imageBlob);
    if (state.inpaintMode === "rect" && state.rect) {
      fd.append("x", Math.round(state.rect.x));
      fd.append("y", Math.round(state.rect.y));
      fd.append("w", Math.round(state.rect.w));
      fd.append("h", Math.round(state.rect.h));
    } else if (state.maskBlob) {
      fd.append("mask", state.maskBlob, "mask.png");
    }
    fd.append("prompt", $("#p_prompt")?.value || "");
    return { url: "/api/inpaint", fd };
  }
  if (t === "text2img") {
    fd.append("prompt", $("#p_prompt").value);
    fd.append("negative", $("#p_negative")?.value || "");
    const s = parseInt($("#p_size")?.value || "512", 10);
    fd.append("width", s); fd.append("height", s);
    return { url: "/api/text2img", fd };
  }
  if (t === "instruct_edit") {
    fd.append("image", state.imageBlob);
    fd.append("prompt", $("#p_prompt").value);
    fd.append("image_guidance", $("#p_ig")?.value || "1.5");
    appendCrop(fd);  // 框选 + 指令局部编辑
    return { url: "/api/instruct-edit", fd };
  }
  return null;
}

btnRun.addEventListener("click", async () => {
  const a = state.currentAction;
  if (!a || isLocalAction()) return;
  if (a.type === "tool" && a.id === "inpaint") {
    if (state.inpaintMode === "rect" && !state.rect) { setStatus("请先框选要重绘的区域", "error"); return; }
    if (state.inpaintMode === "mask" && !state.maskBlob) { setStatus("请先涂抹要擦除的区域", "error"); return; }
  }
  if (a.type === "tool" && (a.id === "text2img" || a.id === "instruct_edit")) {
    if (!$("#p_prompt").value.trim()) { setStatus("请输入描述/指令", "error"); return; }
  }
  if (a.type === "tool" && a.id === "inpaint" && state.inpaintMode === "mask") await maskToBlob();

  const req = buildRequest();
  if (!req) return;
  setStatus("处理中，请稍候…", "loading");
  btnRun.disabled = true;
  try {
    const resp = await authFetch(req.url, { method: "POST", body: req.fd });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || `请求失败（${resp.status}）`);
    }
    const blob = await resp.blob();
    const label = resultLabel();
    setResult(blob, label);
    addHistory(blob, label);
    const t = resp.headers.get("X-Process-Time");
    setStatus(`完成${t ? "（耗时 " + t + "s）" : ""}`, "ok");
  } catch (err) {
    setStatus(err.message, "error");
  } finally {
    updateRunState();
  }
});

/* 生成当前操作的结果标签（用于历史记录） */
function resultLabel() {
  const a = state.currentAction;
  if (!a) return "处理结果";
  if (a.type === "portrait") {
    const name = portraitName(a.id);
    return "人像·" + name;
  }
  if (a.type === "tool") {
    const t = TOOLS.find((x) => x.id === a.id);
    return "工具·" + (t ? t.name : a.id);
  }
  return "处理结果";
}
function portraitName(id) {
  const names = { blemish_removal: "祛除瑕疵", skin_smooth: "皮肤调整", face_reshape: "面部重塑", expression: "表情管理", eye_enhance: "眼睛增强", makeup_hair: "妆容头发调整" };
  return names[id] || id;
}

/* =====================================================
   认证视图 / 登录注册 / 管理员
===================================================== */
const authView = $("#authView");
const mainView = $("#mainView");
const adminView = $("#adminView");

function showAuth() { authView.style.display = ""; mainView.style.display = "none"; adminView.style.display = "none"; }
function showMain() { authView.style.display = "none"; mainView.style.display = ""; adminView.style.display = "none"; }
function showAdmin() { authView.style.display = "none"; mainView.style.display = "none"; adminView.style.display = ""; }

function setAuthTip(msg, type) {
  const el = $("#authTip");
  el.textContent = msg || "";
  el.className = "auth-tip" + (type ? " " + type : "");
}

function renderUserInfo() {
  if (!currentUser) return;
  const badge = currentUser.role === "admin"
    ? '<span class="role-badge admin">管理员</span>'
    : '<span class="role-badge">用户</span>';
  $("#userInfo").innerHTML = `${currentUser.phone}${badge}`;
  $("#btnAdmin").style.display = currentUser.role === "admin" ? "" : "none";
}

/* tab 切换 */
function switchAuthTab(tab) {
  $("#tabLogin").classList.toggle("active", tab === "login");
  $("#tabRegister").classList.toggle("active", tab === "register");
  $("#loginForm").style.display = tab === "login" ? "" : "none";
  $("#registerForm").style.display = tab === "register" ? "" : "none";
  setAuthTip("", "");
}
$("#tabLogin").addEventListener("click", () => switchAuthTab("login"));
$("#tabRegister").addEventListener("click", () => switchAuthTab("register"));

/* 发送验证码（公开接口） */
$("#btnSendCode").addEventListener("click", async () => {
  const phone = $("#regPhone").value.trim();
  if (!/^\d{11}$/.test(phone)) { setAuthTip("请输入 11 位手机号", "error"); return; }
  try {
    const r = await fetch("/api/auth/send-code", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ phone }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "发送失败");
    setAuthTip(`验证码已发送（开发模式）：${d.dev_code}`, "ok");
  } catch (e) { setAuthTip(e.message, "error"); }
});

/* 登录 */
$("#btnLogin").addEventListener("click", async () => {
  const phone = $("#loginPhone").value.trim();
  const password = $("#loginPassword").value;
  if (!phone || !password) { setAuthTip("请输入手机号和密码", "error"); return; }
  try {
    const r = await fetch("/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ phone, password }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "登录失败");
    setAuth(d.token, d.user);
    afterLogin();
  } catch (e) { setAuthTip(e.message, "error"); }
});

/* 注册 */
$("#btnRegister").addEventListener("click", async () => {
  const phone = $("#regPhone").value.trim();
  const code = $("#regCode").value.trim();
  const password = $("#regPassword").value;
  if (!/^\d{11}$/.test(phone)) { setAuthTip("请输入 11 位手机号", "error"); return; }
  if (!code) { setAuthTip("请输入验证码", "error"); return; }
  if (password.length < 6) { setAuthTip("密码至少 6 位", "error"); return; }
  try {
    const r = await fetch("/api/auth/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ phone, code, password }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "注册失败");
    setAuth(d.token, d.user);
    afterLogin();
  } catch (e) { setAuthTip(e.message, "error"); }
});

function afterLogin() {
  renderUserInfo();
  showMain();
  initMain();
  ["loginPhone", "loginPassword", "regPhone", "regCode", "regPassword"].forEach((id) => { $("#" + id).value = ""; });
  setAuthTip("", "");
}

/* 退出登录 */
$("#btnLogout").addEventListener("click", async () => {
  try { await fetch("/api/auth/logout", { method: "POST", headers: { "Authorization": "Bearer " + token } }); } catch (e) { /* ignore */ }
  clearAuth();
  showAuth();
});

/* 管理员 */
$("#btnAdmin").addEventListener("click", () => { showAdmin(); loadAdminData(); });
$("#btnBackMain").addEventListener("click", () => showMain());

async function loadAdminData() {
  try {
    const [statsR, usersR] = await Promise.all([authFetch("/api/admin/stats"), authFetch("/api/admin/users")]);
    const stats = await statsR.json();
    const users = await usersR.json();
    $("#adminStats").innerHTML = `
      <div class="stat-card"><div class="num">${stats.total}</div><div class="label">总用户</div></div>
      <div class="stat-card"><div class="num">${stats.users}</div><div class="label">普通用户</div></div>
      <div class="stat-card"><div class="num">${stats.admins}</div><div class="label">管理员</div></div>`;
    const list = $("#adminUserList");
    list.innerHTML = "";
    users.users.forEach((u) => {
      const div = document.createElement("div");
      div.className = "admin-user";
      const role = u.role === "admin" ? '<span class="u-role admin">管理员</span>' : '<span class="u-role">用户</span>';
      const del = u.role === "admin" ? "" : '<button class="del-btn" title="删除">删除</button>';
      div.innerHTML = `<span><span class="u-phone">${u.phone}</span>${role}<span class="u-time">注册于 ${(u.created_at || "").slice(0, 10)}</span></span>${del}`;
      const delBtn = div.querySelector(".del-btn");
      if (delBtn) delBtn.addEventListener("click", async () => {
        if (!confirm(`确认删除用户 ${u.phone}？`)) return;
        const r = await authFetch(`/api/admin/users/${u.id}`, { method: "DELETE" });
        if (r.ok) loadAdminData();
        else setStatus("删除失败", "error");
      });
      list.appendChild(div);
    });
  } catch (e) {
    $("#adminUserList").innerHTML = '<div class="model-empty">加载失败</div>';
  }
}

/* =====================================================
   初始化
===================================================== */
function initMain() {
  checkBackend();
  renderFilters();
  renderScenes();
  renderTools();
  loadPortrait();
  loadCustomModels();
  updateRunState();
}

async function bootstrap() {
  if (token) {
    try {
      const r = await authFetch("/api/auth/me");
      if (r.ok) {
        currentUser = await r.json();
        renderUserInfo();
        showMain();
        initMain();
        return;
      }
    } catch (e) { /* ignore */ }
    clearAuth();
  }
  showAuth();
}
bootstrap();
