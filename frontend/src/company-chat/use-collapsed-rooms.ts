import { useState } from "react";

/** このブラウザーに覚える場所の名前 */
const STORAGE_KEY = "chat-rooms-collapsed";

/** 「チャット」の物件の一覧をたたんでいるか。画面を開き直しても、たたんだままにする。 */
export function useCollapsedRooms() {
  const [isCollapsed, setIsCollapsed] = useState(
    () => localStorage.getItem(STORAGE_KEY) === "true",
  );

  function toggle() {
    const next = !isCollapsed;
    localStorage.setItem(STORAGE_KEY, String(next));
    setIsCollapsed(next);
  }

  return { isCollapsed, toggle };
}
