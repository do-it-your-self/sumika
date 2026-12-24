import { useState } from "react";
import type { CircledPlace } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { addPlace, type CircledView, removePlace } from "./circled-view";

export interface Circling {
  /** 画面を止めて、囲める間は true */
  isActive: boolean;
  /** 囲んだ画面。外すまで、質問に付ける */
  view: CircledView | null;
  start: () => void;
  finish: () => void;
  add: (scene: SplatScene, place: CircledPlace) => void;
  remove: (place: CircledPlace) => void;
}

/** 質問に付ける、画面の囲み。 */
export function useCircling(): Circling {
  const [isActive, setIsActive] = useState(false);
  const [view, setView] = useState<CircledView | null>(null);
  return {
    isActive,
    view,
    start: () => setIsActive(true),
    finish: () => setIsActive(false),
    add: (scene, place) => setView(addPlace(view, scene, place)),
    remove: (place) => {
      if (view) setView(removePlace(view, place));
    },
  };
}
