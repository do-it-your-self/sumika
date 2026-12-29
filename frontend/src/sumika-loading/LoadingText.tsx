/**
 * 「読み込み中...」を、SUMIKA の文字と同じ、端の丸い線で描く。フォントを使わないので、
 * どの端末でも同じ形になる。線は、置いた所の文字の色になる。
 */
export function LoadingText() {
  return (
    // 字 1 つは縦横 100。端の丸い分は枠の外に出るので、切り取らない
    <svg
      className="h-8 overflow-visible fill-none stroke-current"
      viewBox="-3 0 632 100"
      strokeWidth="10.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      role="img"
      aria-label="読み込み中..."
    >
      {/* 読 */}
      <path d="M12 6 L23 11 M2 24 H36 M8 39 H30 M8 54 H30 M8 70 H30 V93 H8 Z" />
      <path d="M73 5 V33 M52 16 H96 M59 32 H87 M52 58 V47 H96 V58 M66 62 C66 77 61 86 50 94 M80 62 V84 C80 91 83 93 90 93 H96 V82" />
      {/* み */}
      <path
        transform="translate(114 0)"
        d="M24 14 H52 C49 36 40 62 30 78 C22 91 6 92 7 79 C8 68 20 63 36 64 C58 66 76 74 96 88 M78 42 C77 66 68 83 50 95"
      />
      {/* 込 */}
      <path
        transform="translate(228 0)"
        d="M10 10 L21 20 M5 40 H22 L11 57 C19 60 23 67 21 76 M4 92 C11 86 17 80 24 82 C34 90 50 93 96 92 M48 10 H63 C65 36 77 58 96 72 M67 33 C63 52 52 66 36 75"
      />
      {/* み */}
      <path
        transform="translate(342 0)"
        d="M24 14 H52 C49 36 40 62 30 78 C22 91 6 92 7 79 C8 68 20 63 36 64 C58 66 76 74 96 88 M78 42 C77 66 68 83 50 95"
      />
      {/* 中 */}
      <path transform="translate(456 0)" d="M12 26 H88 V66 H12 Z M50 6 V95" />
      {/* ... 長さの無い線は、丸い端だけが点になる */}
      <path d="M576 90 h0.01 M600 90 h0.01 M624 90 h0.01" strokeWidth="14" />
    </svg>
  );
}
