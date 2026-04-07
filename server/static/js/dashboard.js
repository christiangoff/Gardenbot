/**
 * Gardenbot Dashboard — shared JS utilities
 */

// ── Send command to a device ──────────────────────────────────────────────
async function sendCommand(deviceId, command, params) {
  const apiKey = typeof API_KEY !== 'undefined' ? API_KEY : '';
  try {
    const resp = await fetch(`/api/v1/devices/${deviceId}/commands`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': apiKey,
      },
      body: JSON.stringify({ command, params }),
    });
    if (resp.ok) {
      showToast(`Command "${command}" sent to ${deviceId}`, 'success');
    } else {
      const err = await resp.json().catch(() => ({}));
      showToast(`Failed: ${err.description || resp.statusText}`, 'danger');
    }
  } catch (e) {
    showToast(`Network error: ${e.message}`, 'danger');
  }
}

// ── Toast notification ────────────────────────────────────────────────────
function showToast(message, type = 'info') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'position-fixed bottom-0 end-0 p-3';
    container.style.zIndex = '9999';
    document.body.appendChild(container);
  }

  const id = `toast-${Date.now()}`;
  const html = `
    <div id="${id}" class="toast align-items-center text-bg-${type} border-0" role="alert">
      <div class="d-flex">
        <div class="toast-body">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto"
                data-bs-dismiss="toast"></button>
      </div>
    </div>`;
  container.insertAdjacentHTML('beforeend', html);
  const toastEl = document.getElementById(id);
  const toast = new bootstrap.Toast(toastEl, { delay: 4000 });
  toast.show();
  toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
}

// ── Relative time display ─────────────────────────────────────────────────
function updateTimeAgo() {
  document.querySelectorAll('.timeago[data-ts]').forEach(el => {
    const ts = new Date(el.dataset.ts + (el.dataset.ts.endsWith('Z') ? '' : 'Z'));
    const diffSec = Math.floor((Date.now() - ts) / 1000);
    if (diffSec < 60) {
      el.textContent = `${diffSec}s ago`;
    } else if (diffSec < 3600) {
      el.textContent = `${Math.floor(diffSec / 60)}m ago`;
    } else if (diffSec < 86400) {
      el.textContent = `${Math.floor(diffSec / 3600)}h ago`;
    } else {
      el.textContent = `${Math.floor(diffSec / 86400)}d ago`;
    }
  });
}

document.addEventListener('DOMContentLoaded', () => {
  updateTimeAgo();
  setInterval(updateTimeAgo, 30000);
});
