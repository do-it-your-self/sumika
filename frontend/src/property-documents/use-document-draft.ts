import { useState } from "react";
import type { DocumentDetail, DocumentText } from "../api";
import { chooseFiles } from "./choose-files";
import { removeFile, sendFile, sendText } from "./send-document";

/**
 * 書きかけの資料。ファイルを添えたり外したりしても、保存するまでは送らない。
 * 途中で失敗したら、もう一度保存すると、まだ送れていないものだけを送る。
 */
export function useDocumentDraft(
  propertyId: number,
  original?: DocumentDetail,
  /** 初めから選んであるファイル */
  initialFiles: File[] = [],
) {
  const [saved, setSaved] = useState(original);
  const [initial] = useState(() => chooseFiles([], initialFiles));
  const [removedIds, setRemovedIds] = useState<number[]>([]);
  const [chosen, setChosen] = useState(initial.chosen);
  const [refusals, setRefusals] = useState(initial.refusals);

  function choose(files: File[]) {
    const result = chooseFiles(chosen, files);
    setChosen(result.chosen);
    setRefusals(result.refusals);
  }

  function cancelChoice(file: File) {
    setChosen((files) => files.filter((other) => other !== file));
  }

  async function save(text: DocumentText) {
    let document = await sendText(propertyId, saved?.id, text);
    setSaved(document);
    for (const id of removedIds) await removeFile(id);
    for (const file of chosen) {
      const attached = await sendFile(document.id, file);
      document = { ...document, files: [...document.files, attached] };
      setSaved(document);
      cancelChoice(file);
    }
  }

  return {
    /** 保存していないファイルの変更があるか */
    hasFileChange: chosen.length > 0 || removedIds.length > 0,
    /** もう添えてあるファイル。外したものは入れない */
    attached: (saved?.files ?? []).filter(({ id }) => !removedIds.includes(id)),
    /** 選んだだけで、まだ送っていないファイル */
    chosen,
    /** 選んだのに添えられなかったファイルの、理由 */
    refusals,
    choose,
    cancelChoice,
    remove: (id: number) => setRemovedIds((ids) => [...ids, id]),
    save,
  };
}
