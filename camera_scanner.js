(function () {
  let activeStream = null;
  let facingMode = "environment";

  function buildCameraModal() {
    if (document.getElementById("sp-camera-modal")) return;
    const modal = document.createElement("div");
    modal.id = "sp-camera-modal";
    modal.className = "hidden fixed inset-0 z-50 bg-black/95 flex flex-col justify-between p-4 text-white";
    modal.innerHTML = `
      <div class="flex items-center justify-between max-w-lg mx-auto w-full pt-2">
        <span class="text-sm font-extrabold tracking-tight">📷 sparlio. Scanner</span>
        <div class="flex items-center gap-2">
          <button type="button" id="sp-cam-flip" class="px-3 py-1.5 rounded-full bg-white/15 text-xs font-bold">🔄 Kamera wechseln</button>
          <button type="button" id="sp-cam-close" class="px-3 py-1.5 rounded-full bg-red-500/80 text-xs font-bold">✕ Schließen</button>
        </div>
      </div>

      <div class="relative max-w-lg mx-auto w-full my-auto rounded-3xl overflow-hidden border-2 border-lime-300/70 bg-black aspect-[3/4] flex items-center justify-center">
        <video id="sp-cam-video" autoplay playsinline muted class="w-full h-full object-cover"></video>
        <div class="pointer-events-none absolute inset-6 border border-dashed border-white/50 rounded-2xl"></div>
        <div id="sp-cam-err" class="hidden p-4 text-center text-xs text-red-300"></div>
      </div>

      <div class="max-w-lg mx-auto w-full pb-4 flex flex-col items-center gap-2">
        <p class="text-[11px] text-slate-300">Kassenbon, Einkaufszettel oder Produkt in den Rahmen halten</p>
        <button type="button" id="sp-cam-shutter" class="w-16 h-16 rounded-full bg-lime-300 border-4 border-white shadow-lg flex items-center justify-center text-2xl active:scale-95 transition">📸</button>
      </div>
      <canvas id="sp-cam-canvas" class="hidden"></canvas>
    `;
    document.body.appendChild(modal);

    document.getElementById("sp-cam-close").onclick = stopCameraModal;
    document.getElementById("sp-cam-flip").onclick = async () => {
      facingMode = facingMode === "environment" ? "user" : "environment";
      await startVideoStream();
    };
    document.getElementById("sp-cam-shutter").onclick = capturePhotoFromStream;
  }

  async function startVideoStream() {
    const video = document.getElementById("sp-cam-video");
    const errEl = document.getElementById("sp-cam-err");
    errEl.classList.add("hidden");

    if (activeStream) {
      activeStream.getTracks().forEach(t => t.stop());
      activeStream = null;
    }

    try {
      activeStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: facingMode }, width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false
      });
      video.srcObject = activeStream;
    } catch (e) {
      errEl.textContent = "Kamera-Zugriff nicht möglich (bitte Browser-Berechtigung erlauben oder 'Foto scannen' nutzen).";
      errEl.classList.remove("hidden");
    }
  }

  function stopCameraModal() {
    if (activeStream) {
      activeStream.getTracks().forEach(t => t.stop());
      activeStream = null;
    }
    const modal = document.getElementById("sp-camera-modal");
    if (modal) modal.classList.add("hidden");
  }

  function capturePhotoFromStream() {
    const video = document.getElementById("sp-cam-video");
    const canvas = document.getElementById("sp-cam-canvas");
    if (!video || !video.videoWidth) return;

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);

    canvas.toBlob((blob) => {
      if (!blob) return;
      const file = new File([blob], "sparlio_camera_scan.jpg", { type: "image/jpeg" });
      stopCameraModal();

      // Feed captured image directly into the existing handleRealScan pipeline
      const fileInput = document.getElementById("scan-file");
      if (fileInput && typeof window.handleRealScan === "function") {
        const dt = new DataTransfer();
        dt.items.add(file);
        fileInput.files = dt.files;
        window.handleRealScan(fileInput);
      }
    }, "image/jpeg", 0.9);
  }

  // Override triggerScan so Kamera opens real viewfinder and Foto opens gallery/files
  window.triggerScan = async function (useCam) {
    if (!useCam) {
      const inp = document.getElementById("scan-file");
      if (inp) {
        inp.removeAttribute("capture");
        inp.click();
      }
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const inp = document.getElementById("scan-file");
      if (inp) { inp.setAttribute("capture", "environment"); inp.click(); }
      return;
    }
    buildCameraModal();
    document.getElementById("sp-camera-modal").classList.remove("hidden");
    await startVideoStream();
  };
})();
