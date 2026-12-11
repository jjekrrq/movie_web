// 조회 페이지: 진입 시 GET /api/videos, id 입력 시 GET /api/videos/{id}
const list = document.getElementById("movie-list");
const listTitle = document.getElementById("list-title");
const searchForm = document.getElementById("search-form");
const idInput = document.getElementById("movie-id");

const escapeHtml = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const formatSize = (bytes) =>
  bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${(bytes / 1024).toFixed(0)} KB`;

function movieCard(m) {
  return `
    <div class="movie" data-id="${m.id}">
      <video src="${m.video_url}" controls preload="metadata"></video>
      <div class="info">
        <div class="name">#${m.id} ${escapeHtml(m.movie_name)}</div>
        <span class="tag">${escapeHtml(m.genre)}</span>
        <div class="meta">${formatSize(m.size)} · ${new Date(m.created_at).toLocaleString("ko-KR")}</div>
        <div class="actions">
          <a class="btn btn-sm ghost" href="/edit?id=${m.id}">수정</a>
          <button type="button" class="btn-sm danger delete-btn" data-id="${m.id}">삭제</button>
        </div>
      </div>
    </div>`;
}

function showMessage(text) {
  list.innerHTML = `<p class="empty">${text}</p>`;
}

// ── DELETE /api/videos/{id} : 삭제 ──────────────────────────
async function deleteMovie(id, button) {
  if (!confirm(`id ${id} 영상을 삭제할까요? 되돌릴 수 없습니다.`)) return;

  button.disabled = true;
  try {
    const res = await fetch(`/api/videos/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (res.status === 204 || res.status === 404) {
      // 404 = 이미 삭제된 영상이므로 화면에서도 지운다.
      list.querySelector(`.movie[data-id="${id}"]`)?.remove();
      if (!list.querySelector(".movie")) showMessage("표시할 영상이 없습니다.");
    } else {
      throw new Error();
    }
  } catch {
    alert("삭제에 실패했습니다.");
    button.disabled = false;
  }
}

list.addEventListener("click", (e) => {
  const btn = e.target.closest(".delete-btn");
  if (btn) deleteMovie(btn.dataset.id, btn);
});

// ── GET /api/videos : 전체 목록 ────────────────────────────
async function loadAll() {
  listTitle.textContent = "전체 영화";
  showMessage("불러오는 중...");
  try {
    const res = await fetch("/api/videos");
    if (!res.ok) throw new Error();
    const movies = await res.json();
    if (movies.length === 0) return showMessage("아직 업로드된 영상이 없습니다.");
    list.innerHTML = movies.map(movieCard).join("");
  } catch {
    showMessage("목록을 불러오지 못했습니다.");
  }
}

// ── GET /api/videos/{id} : id로 한 편 조회 ──────────────────
async function loadOne(id) {
  listTitle.textContent = `id ${id} 조회 결과`;
  showMessage("불러오는 중...");
  try {
    const res = await fetch(`/api/videos/${encodeURIComponent(id)}`);
    if (res.status === 404) return showMessage(`id ${id}에 해당하는 영화가 없습니다.`);
    if (!res.ok) throw new Error();
    list.innerHTML = movieCard(await res.json());
  } catch {
    showMessage("조회에 실패했습니다.");
  }
}

searchForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const id = idInput.value.trim();
  if (id) loadOne(id);
});

document.getElementById("all-btn").addEventListener("click", () => {
  idInput.value = "";
  loadAll();
});

// 페이지에 들어오면 전체 목록부터 보여준다.
loadAll();