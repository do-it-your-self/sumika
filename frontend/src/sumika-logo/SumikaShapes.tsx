import "./sumika-shapes.css";

/** SUMIKA の文字と屋根と下の線の形。動きは付けないので、そのまま置けば組み上がった絵になる。 */
export function SumikaShapes() {
  return (
    <g className="sumika-shapes">
      <g transform="translate(40 0)">
        <path
          className="sumika-letter sumika-s"
          d="M26.5 91.5 C25 85.5 20.5 82 14 82 C7 82 1.5 86.5 1.5 93.5 C1.5 101 8 103.5 14 105.5 C20.5 107.5 26.5 110.5 26.5 118 C26.5 125.5 21 130 14 130 C7.5 130 2.5 126.5 1 120.5"
        />
      </g>
      <g transform="translate(88 0)">
        <path
          className="sumika-letter sumika-u"
          d="M0 82 V114 C0 124 7 130 16 130 C25 130 32 124 32 114 V82"
        />
      </g>
      <g transform="translate(142 0)">
        <path
          className="sumika-letter sumika-m"
          d="M0 130 V82 L20 111 L40 82 V130"
        />
      </g>
      <g transform="translate(204 0)">
        <path className="sumika-letter sumika-i" d="M0 82 V130" />
      </g>
      <g transform="translate(226 0)">
        <path
          className="sumika-letter sumika-k"
          d="M0 82 V130 M28 82 L1 110 M10.5 100.5 L30 130"
        />
      </g>
      <g transform="translate(272 0)">
        <path
          className="sumika-letter sumika-a"
          d="M0 130 L19 82 L38 130 M7.5 113.5 H30.5"
        />
      </g>
      <g transform="translate(220 62)">
        <path className="sumika-roof" d="M0 0 L48 -31 L96 0" />
      </g>
      <path className="sumika-underline" pathLength={1} d="M37 152 H313" />
    </g>
  );
}
