const NOT_DELIVERED =
  "保存できませんでした。answer のコマンドが動いているかを確かめて、もう一度押してください。";

/** 答えを送る。使えない答えなら、直してほしいことを note に出す。 */
export async function sendAnswer(answer, buttons, note) {
  for (const button of buttons) {
    button.disabled = true;
  }
  note.textContent = "";
  let fault = NOT_DELIVERED;
  try {
    const reply = await fetch("answer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(answer),
    });
    fault = (await reply.json()).fault;
  } catch {
    // コマンドが終わっているときは、NOT_DELIVERED を出す
  }
  if (fault === null) {
    showSaved();
    return;
  }
  note.textContent = fault;
  for (const button of buttons) {
    button.disabled = false;
  }
}

function showSaved() {
  const saved = document.createElement("main");
  saved.className = "saved";
  const title = document.createElement("h1");
  title.textContent = "保存しました";
  const next = document.createElement("p");
  next.textContent = "このページを閉じて、コマンドの画面に戻ってください。";
  saved.append(title, next);
  document.body.replaceChildren(saved);
}
