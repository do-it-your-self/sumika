import { useState } from "react";
import type { CircledPlace } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import {
  addPlace,
  type CircledView,
  quotePlace,
  removePlace,
} from "./circled-view";

export interface Circling {
  /** 画面を止めて、囲める間は true */
  isActive: boolean;
  /** 囲んだ画面 */
  view: CircledView | null;
  /** 質問に引用した囲み。外すまで、質問に付ける */
  quoted: CircledView | null;
  /** 引用した回数。同じ囲みをもう一度選んだときも増える */
  quoteCount: number;
  start: () => void;
  finish: () => void;
  add: (scene: SplatScene, place: CircledPlace) => void;
  /** 囲みを消す。引用していれば、引用からも外す */
  remove: (place: CircledPlace) => void;
  quote: (place: CircledPlace) => void;
  /** 引用から外す。囲みは残る */
  unquote: (place: CircledPlace) => void;
}

/** 画面の囲みと、そのうち質問に引用したもの。 */
export function useCircling(): Circling {
  const [isActive, setIsActive] = useState(false);
  const [view, setView] = useState<CircledView | null>(null);
  const [quoted, setQuoted] = useState<CircledView | null>(null);
  const [quoteCount, setQuoteCount] = useState(0);

  function unquote(place: CircledPlace) {
    if (quoted) setQuoted(removePlace(quoted, place));
  }

  return {
    isActive,
    view,
    quoted,
    quoteCount,
    start: () => setIsActive(true),
    finish: () => setIsActive(false),
    // 物の名前を待つ間に、ほかの囲みが増えることがある
    add: (scene, place) => setView((now) => addPlace(now, scene, place)),
    remove: (place) => {
      if (view) setView(removePlace(view, place));
      unquote(place);
    },
    quote: (place) => {
      if (!view) return;
      setQuoted(quotePlace(quoted, view, place));
      setQuoteCount(quoteCount + 1);
    },
    unquote,
  };
}
