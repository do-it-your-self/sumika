/** 選んだフォルダ。下のフォルダの中にあるファイルも入れる。 */
export interface ChosenFolder {
  name: string;
  files: File[];
}

/** 選んだか、ドラッグして落としたもの。 */
export interface Chosen {
  folders: ChosenFolder[];
  /** フォルダに入っていないファイル */
  files: File[];
}

/**
 * 選ぶ窓で選んだもの。
 * フォルダを選べないブラウザーでは、ファイルを選ぶ窓が開くので、フォルダに入っていないファイルになる。
 */
export function readChosen(files: File[]): Chosen {
  const [first] = files;
  if (!first?.webkitRelativePath) return { folders: [], files };
  const [name] = first.webkitRelativePath.split("/");
  return { folders: [{ name, files: files.filter(isVisible) }], files: [] };
}

/** ドラッグして落としたもの。 */
export async function readDropped(dropped: DataTransfer): Promise<Chosen> {
  // 落とした直後にしか読めないので、待つ前にすべて取り出しておく
  const entries = [...dropped.items]
    .map((item) => item.webkitGetAsEntry())
    .filter((entry) => entry !== null);
  const chosen: Chosen = { folders: [], files: [] };
  for (const entry of entries) {
    const files = await readFiles(entry);
    if (isDirectory(entry)) {
      chosen.folders.push({ name: entry.name, files: files.filter(isVisible) });
    } else {
      chosen.files.push(...files);
    }
  }
  return chosen;
}

async function readFiles(entry: FileSystemEntry): Promise<File[]> {
  if (!isDirectory(entry)) {
    return [
      await new Promise<File>((resolve, reject) =>
        (entry as FileSystemFileEntry).file(resolve, reject),
      ),
    ];
  }
  const files: File[] = [];
  const reader = entry.createReader();
  while (true) {
    // 一度に全部は返らないことがある。空になるまで読む
    const children = await new Promise<FileSystemEntry[]>((resolve, reject) =>
      reader.readEntries(resolve, reject),
    );
    if (children.length === 0) return files;
    for (const child of children) files.push(...(await readFiles(child)));
  }
}

function isDirectory(
  entry: FileSystemEntry,
): entry is FileSystemDirectoryEntry {
  return entry.isDirectory;
}

/** OS がフォルダの中に勝手に作るファイルは、選んだものに数えない。 */
function isVisible({ name }: File) {
  return !name.startsWith(".") && !["Thumbs.db", "desktop.ini"].includes(name);
}
