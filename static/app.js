document.addEventListener("DOMContentLoaded", () => {
  // ========== JUDGE PAGE ==========
  function updateTotalsFor(vid) {
    const getVal = (name) => {
      const el = document.querySelector(`input[name='${name}'][data-vid='${vid}']`);
      return el ? Number(el.value) : 0;
    };
    const bp = getVal("body_paint");
    const it = getVal("interior");
    const eb = getVal("engine_bay");
    const sr = getVal("safety_reliability");
    const pr = getVal("presentation");
    const da = getVal("display_activity");
    const total = bp + it + eb + sr + pr + da;

    const totalEl = document.getElementById(`total-${vid}`);
    if (totalEl) totalEl.textContent = total;

    // labels
    const lbl = (name) => document.getElementById(`${name}-lbl-${vid}`);
    if (lbl("body_paint")) lbl("body_paint").textContent = bp;
    if (lbl("interior")) lbl("interior").textContent = it;
    if (lbl("engine_bay")) lbl("engine_bay").textContent = eb;
    if (lbl("safety_reliability")) lbl("safety_reliability").textContent = sr;
    if (lbl("presentation")) lbl("presentation").textContent = pr;
    if (lbl("display_activity")) lbl("display_activity").textContent = da;

    return { bp, it, eb, sr, pr, da, total };
  }

  function saveVote(vid, data, locked) {
    const statusEl = document.getElementById(`saveStatus-${vid}`);
    if (statusEl) statusEl.textContent = "Saving...";
    const payload = {
      vehicle_id: Number(vid),
      body_paint: data.bp, interior: data.it, engine_bay: data.eb,
      safety_reliability: data.sr, presentation: data.pr, display_activity: data.da,
      locked: !!locked
    };
    fetch("/api/save_vote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
    .then(r => r.json())
    .then(d => {
      if (statusEl) statusEl.textContent = d.ok ? (locked ? "Saved & locked" : "Saved") : (d.error || "Error");
    })
    .catch(() => { if (statusEl) statusEl.textContent = "Network error"; });
  }

  // slider input & change handlers
  document.querySelectorAll(".score-slider").forEach(slider => {
    const vid = slider.dataset.vid;
    slider.addEventListener("input", () => updateTotalsFor(vid));
    slider.addEventListener("change", () => {
      const vals = updateTotalsFor(vid);
      const cb = document.getElementById(`lock-${vid}`);
      if (cb && cb.checked) saveVote(vid, vals, true);
    });
  });

  // lock checkbox auto-save
  document.querySelectorAll(".lock-checkbox").forEach(cb => {
    cb.addEventListener("change", () => {
      const vid = cb.value;
      const vals = updateTotalsFor(vid);
      saveVote(vid, vals, cb.checked);
    });
  });

  // submit alignment: copy visible slider values into hidden fields in order
  const form = document.getElementById("judgeForm");
  if (form) {
    form.addEventListener("submit", (e) => {
      // confirm if not all locked
      if (window.JUDGE_CHECK_LOCKS) {
        const checkboxes = Array.from(document.querySelectorAll(".lock-checkbox"));
        const allLocked = checkboxes.length > 0 && checkboxes.every(cb => cb.checked);
        if (!allLocked) {
          const proceed = confirm("Not all scores are locked. Proceed and submit anyway?");
          if (!proceed) { e.preventDefault(); return; }
        }
      }
      // sync sliders to hidden fields
      const vids = Array.from(document.querySelectorAll("input[name='vehicle_id']")).map(i => i.value);
      const hidden = document.getElementById("hiddenSubmitFields");
      const names = ["body_paint","interior","engine_bay","safety_reliability","presentation","display_activity"];
      // clear & rebuild to maintain order
      hidden.innerHTML = "";
      vids.forEach(vid => {
        const vals = updateTotalsFor(vid);
        const map = { body_paint: vals.bp, interior: vals.it, engine_bay: vals.eb,
                      safety_reliability: vals.sr, presentation: vals.pr, display_activity: vals.da };
        names.forEach(n => {
          const h = document.createElement("input");
          h.type = "hidden"; h.name = n; h.value = map[n];
          hidden.appendChild(h);
        });
      });
    });
  }

  // ========== ADMIN VEHICLE PHOTO UPLOAD ==========
  document.querySelectorAll(".photo-drop").forEach(zone => {
    const row = zone.closest("td");
    const vid = zone.dataset.vid;
    const fileInput = row ? row.querySelector(".photo-file") : null;
    const statusEl = document.getElementById(`uploadStatus-${vid}`);

    function doUpload(file) {
      if (!file) return;
      const formData = new FormData();
      formData.append("photo", file);
      if (statusEl) statusEl.textContent = "Uploading...";
      fetch(`/admin/vehicle_photo/${vid}`, { method: "POST", body: formData })
        .then(r => r.json())
        .then(d => {
          if (d.ok) {
            if (statusEl) statusEl.textContent = "Uploaded";
            // Replace zone with image
            zone.innerHTML = `<img class="img-fluid rounded mb-1" src="${d.photo_url}" alt="Vehicle photo">`;
          } else {
            if (statusEl) statusEl.textContent = d.error || "Upload failed";
          }
        })
        .catch(() => { if (statusEl) statusEl.textContent = "Network error"; });
    }

    // click to open file dialog
    zone.addEventListener("click", () => { if (fileInput) fileInput.click(); });
    if (fileInput) {
      fileInput.addEventListener("change", () => doUpload(fileInput.files[0]));
    }

    // drag/drop
    ["dragenter","dragover","dragleave","drop"].forEach(ev =>
      zone.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); })
    );
    zone.addEventListener("dragover", () => zone.classList.add("drag-over"));
    zone.addEventListener("dragleave", () => zone.classList.remove("drag-over"));
    zone.addEventListener("drop", (e) => {
      zone.classList.remove("drag-over");
      const file = e.dataTransfer.files[0];
      doUpload(file);
    });
  });
});
