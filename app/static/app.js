const fileInput = document.getElementById("fileInput");
const cameraFallbackInput = document.getElementById("cameraFallbackInput");
const scanBtn = document.getElementById("scanBtn");
const openCameraBtn = document.getElementById("openCameraBtn");
const closeCameraBtn = document.getElementById("closeCameraBtn");
const captureBtn = document.getElementById("captureBtn");
const cameraBox = document.getElementById("cameraBox");
const videoEl = document.getElementById("videoEl");
const canvasEl = document.getElementById("canvasEl");
const previewBox = document.getElementById("previewBox");
const previewImg = document.getElementById("previewImg");
const statusMsg = document.getElementById("statusMsg");
const latestResult = document.getElementById("latestResult");
const resultGrid = document.getElementById("resultGrid");
const cardsBody = document.getElementById("cardsBody");
const cardCount = document.getElementById("cardCount");
const searchInput = document.getElementById("searchInput");

let selectedFile = null;
let cameraStream = null;

function showStatus(text, type) {
  statusMsg.textContent = text;
  statusMsg.className = "status " + type;
}

function escapeHtml(val) {
  return String(val || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function stopCamera() {
  if (cameraStream) {
    cameraStream.getTracks().forEach((t) => t.stop());
    cameraStream = null;
  }
  cameraBox.classList.add("hidden");
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  if (!file) return;
  stopCamera();
  selectedFile = file;
  previewImg.src = URL.createObjectURL(file);
  previewBox.classList.remove("hidden");
  scanBtn.disabled = false;
  statusMsg.classList.add("hidden");
});

cameraFallbackInput.addEventListener("change", async () => {
  const file = cameraFallbackInput.files[0];
  if (!file) return;
  stopCamera();
  selectedFile = file;
  previewImg.src = URL.createObjectURL(file);
  previewBox.classList.remove("hidden");
  await uploadAndScan(file);
});

openCameraBtn.addEventListener("click", async () => {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    cameraFallbackInput.click();
    return;
  }
  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment" },
      audio: false,
    });
    videoEl.srcObject = cameraStream;
    cameraBox.classList.remove("hidden");
    previewBox.classList.add("hidden");
    statusMsg.classList.add("hidden");
  } catch (err) {
    showStatus("Could not open camera: " + err.message, "error");
  }
});

closeCameraBtn.addEventListener("click", stopCamera);

captureBtn.addEventListener("click", () => {
  if (!cameraStream) return;
  canvasEl.width = videoEl.videoWidth;
  canvasEl.height = videoEl.videoHeight;
  const ctx = canvasEl.getContext("2d");
  ctx.drawImage(videoEl, 0, 0);

  canvasEl.toBlob(async (blob) => {
    if (!blob) return;
    stopCamera();
    const captured = new File([blob], "camera-card.jpg", { type: "image/jpeg" });
    previewImg.src = URL.createObjectURL(captured);
    previewBox.classList.remove("hidden");
    await uploadAndScan(captured);
  }, "image/jpeg", 0.92);
});

scanBtn.addEventListener("click", async () => {
  if (!selectedFile) return;
  await uploadAndScan(selectedFile);
});

async function uploadAndScan(file) {
  scanBtn.disabled = true;
  showStatus("Scanning card...", "info");

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch("/api/scan", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || "Scan failed.");
    }

    showStatus("Card scanned and saved successfully (ID #" + data.card.id + ").", "success");
    renderLatestCard(data.card);
    await loadCards(searchInput.value);
  } catch (err) {
    showStatus(err.message, "error");
  } finally {
    if (selectedFile) scanBtn.disabled = false;
  }
}

function renderLatestCard(card) {
  const fields = [
    ["Full Name", card.full_name],
    ["Job Title", card.job_title],
    ["Company", card.company],
    ["Phone", card.phone],
    ["Email", card.email],
    ["Website", card.website],
    ["Address", card.address],
  ];

  resultGrid.innerHTML = fields
    .map(
      ([label, value]) =>
        `<div class="result-item">
           <span class="result-label">${escapeHtml(label)}</span>
           <span>${escapeHtml(value || "-")}</span>
         </div>`
    )
    .join("");

  latestResult.classList.remove("hidden");
}

async function loadCards(search = "") {
  try {
    const url = search ? `/api/cards?search=${encodeURIComponent(search)}` : "/api/cards";
    const res = await fetch(url);
    const data = await res.json();
    const cards = data.cards || [];

    cardCount.textContent = cards.length;

    if (cards.length === 0) {
      cardsBody.innerHTML = `<tr><td colspan="10" class="empty-row">No visitor cards saved yet.</td></tr>`;
      return;
    }

    cardsBody.innerHTML = cards
      .map(
        (c) => `
        <tr>
          <td>${c.id}</td>
          <td>${escapeHtml(c.full_name || "-")}</td>
          <td>${escapeHtml(c.job_title || "-")}</td>
          <td>${escapeHtml(c.company || "-")}</td>
          <td>${escapeHtml(c.phone || "-")}</td>
          <td>${escapeHtml(c.email || "-")}</td>
          <td>${escapeHtml(c.website || "-")}</td>
          <td>${escapeHtml(c.address || "-")}</td>
          <td>${escapeHtml(c.created_at || "-")}</td>
          <td><button class="btn-danger" onclick="deleteCard(${c.id})">Delete</button></td>
        </tr>`
      )
      .join("");
  } catch (err) {
    cardsBody.innerHTML = `<tr><td colspan="10" class="empty-row">Failed to load records.</td></tr>`;
  }
}

async function deleteCard(id) {
  if (!confirm("Delete visitor card #" + id + "?")) return;
  try {
    const res = await fetch(`/api/cards/${id}`, { method: "DELETE" });
    if (res.ok) {
      await loadCards(searchInput.value);
    }
  } catch (err) {
    showStatus("Failed to delete record.", "error");
  }
}

let searchTimer = null;
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadCards(searchInput.value), 250);
});

loadCards();
