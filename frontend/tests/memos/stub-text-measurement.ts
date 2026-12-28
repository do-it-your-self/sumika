/** jsdom は文字の位置を持たないので、CodeMirror が行の大きさを測る所は、空の値を返す。 */
export function stubTextMeasurement() {
  Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
  Range.prototype.getBoundingClientRect = () => new DOMRect();
}
