// 수정 페이지: /edit?id=3
// 진입 시 GET /api/videos/{id} 로 기존 값을 채우고, 저장 시 PUT /api/videos/{id}
const id = new URLSearchParams(location.search).get("id");

const form = document.getElementById("edit-form");
const loadMsg = document.getElementById("load-msg");
const msg = document.getElementById("msg");
const saveBtn = document.getElementById("save-btn");
const progress = document.getElementById("progress");
const progressBar = document.getElementById("progress-bar");
const currentVideo = document.getElementById("current-video");
const currentLabel = document.getElementById("current-label");

function setMsg(text, type = "") {
  msg.className = `msg ${type}`;
  msg.textContent = text;
}

function fill(m) {
  currentLabel.textContent = `#${m.id} 현재 영상 (${m.file_name ?? ""})`;
  currentVideo.src = m.video_url;
  form.movie_name.value = m.movie_name;

  // 목록에 없는 장르면 옵션을 추가해서 선택되게 한다
  const genre = form.genre;
  if (![...genre.options].some((o) => o.value === m.genre)) {
    genre.add(new Option(m.genre, m.genre));
  }
  genre.value = m.genre;
}

// ── GET /api/videos/{id} : 기존 값 불러오기 ─────────────────
async function load() {
  if (!id || !/^\d+$/.test(id)) {
    loadMsg.className = "msg err";
    loadMsg.textContent = "잘못된 주소입니다. 조회 페이지에서 수정 버튼을 눌러주세요.";
    return;
  }
  try {
    const res = await fetch(`/api/videos/${id}`);
    if (res.status === 404) throw new Error(`id ${id}에 해당하는 영화가 없습니다.`);
    if (!res.ok) throw new Error("불러오지 못했습니다.");
    fill(await res.json());
    loadMsg.classList.add("hidden");
    form.classList.remove("hidden");
  } catch (err) {
    loadMsg.className = "msg err";
    loadMsg.textContent = err.message;
  }
}

function done() {
  saveBtn.disabled = false;
  progress.classList.add("hidden");
}

// ── PUT /api/videos/{id} : 저장 ─────────────────────────────
// 업로드 진행률을 보여주기 위해 XMLHttpRequest 사용
form.addEventListener("submit", (e) => {
  e.preventDefault();

  const data = new FormData();
  data.append("movie_name", form.movie_name.value);
  data.append("genre", form.genre.value);
  const file = form.video.files[0];
  if (file) data.append("video", file); // 파일을 골랐을 때만 보냄

  saveBtn.disabled = true;
  if (file) {
    progress.classList.remove("hidden");
    progressBar.style.width = "0%";
  }
  setMsg(file ? "영상 업로드 중..." : "저장 중...");

  const xhr = new XMLHttpRequest();
  xhr.open("PUT", `/api/videos/${id}`);

  xhr.upload.onprogress = (ev) => {
    if (ev.lengthComputable) progressBar.style.width = `${(ev.loaded / ev.total) * 100}%`;
  };

  xhr.onload = () => {
    done();
    if (xhr.status === 200) {
      setMsg("저장되었습니다. 조회 페이지로 이동합니다...", "ok");
      setTimeout(() => (location.href = "/list"), 800);
    } else {
      let detail = "저장 실패";
      try { detail = JSON.parse(xhr.responseText).detail; } catch {}
      setMsg(typeof detail === "string" ? detail : "입력값을 확인하세요.", "err");
    }
  };

  xhr.onerror = () => {
    done();
    setMsg("네트워크 오류", "err");
  };

  xhr.send(data);
});

load();