// 업로드 페이지: POST /api/videos 만 호출한다.
const form = document.getElementById("upload-form");
const msg = document.getElementById("msg");
const uploadBtn = document.getElementById("upload-btn");
const progress = document.getElementById("progress");
const progressBar = document.getElementById("progress-bar");

function setMsg(text, type = "") {
  msg.className = `msg ${type}`;
  msg.textContent = text;
}

function done() {
  uploadBtn.disabled = false;
  progress.classList.add("hidden");
}

// fetch는 업로드 진행률을 알려주지 않으므로 XMLHttpRequest 사용
form.addEventListener("submit", (e) => {
  e.preventDefault();

  uploadBtn.disabled = true;
  progress.classList.remove("hidden");
  progressBar.style.width = "0%";
  setMsg("업로드 중...");

  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/videos");

  xhr.upload.onprogress = (ev) => {
    if (ev.lengthComputable) progressBar.style.width = `${(ev.loaded / ev.total) * 100}%`;
  };

  xhr.onload = () => {
    done();
    if (xhr.status === 201) {
      const movie = JSON.parse(xhr.responseText);
      setMsg(`업로드 완료! (id: ${movie.id})`, "ok");
      form.reset();
    } else {
      let detail = "업로드 실패";
      try { detail = JSON.parse(xhr.responseText).detail; } catch {}
      setMsg(typeof detail === "string" ? detail : "입력값을 확인하세요.", "err");
    }
  };

  xhr.onerror = () => {
    done();
    setMsg("네트워크 오류", "err");
  };

  xhr.send(new FormData(form));
});