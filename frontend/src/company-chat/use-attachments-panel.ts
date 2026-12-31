import { useState } from "react";

/** このブラウザーに覚える場所の名前 */
const OPEN_KEY = "chat-attachments-open";
const WIDTH_KEY = "chat-attachments-width";
export const MIN_WIDTH = 240;
export const MAX_WIDTH = 560;
const DEFAULT_WIDTH = 320;

/** 幅を、狭すぎず広すぎない所に収める。 */
export function clampWidth(width: number) {
  return Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, width));
}

/**
 * 「チャット」の、メモとファイルの列を出しているかと、その幅（px）。
 * 画面を開き直しても、閉じたまま、変えた幅のままにする。
 */
export function useAttachmentsPanel() {
  const [isOpen, setIsOpen] = useState(
    () => localStorage.getItem(OPEN_KEY) !== "false",
  );
  const [width, setWidth] = useState(() =>
    clampWidth(Number(localStorage.getItem(WIDTH_KEY)) || DEFAULT_WIDTH),
  );

  function changeOpen(next: boolean) {
    localStorage.setItem(OPEN_KEY, String(next));
    setIsOpen(next);
  }

  /** 幅を変える。ドラッグの途中は覚えず、決まったときだけ save を true にして覚える */
  function resize(next: number, save: boolean) {
    const clamped = clampWidth(next);
    if (save) localStorage.setItem(WIDTH_KEY, String(clamped));
    setWidth(clamped);
  }

  return {
    isOpen,
    open: () => changeOpen(true),
    close: () => changeOpen(false),
    width,
    resize,
  };
}
