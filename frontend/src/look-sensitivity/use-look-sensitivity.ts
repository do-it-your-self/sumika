import { useState } from "react";
import { readSensitivity, saveSensitivity } from "./sensitivity";

/** このブラウザーで選んだ視点の感度と、選び直して保存する関数。 */
export function useLookSensitivity() {
  const [sensitivity, setSensitivity] = useState(readSensitivity);

  function choose(next: number) {
    setSensitivity(next);
    saveSensitivity(next);
  }

  return [sensitivity, choose] as const;
}
