/** 選んだフォルダ。下のフォルダの中にあるファイルも入れる。 */
export interface ChosenFolder {
  name: string;
  files: File[];
}

/** フォルダを選ぶ窓で選んだもの。何も入っていないフォルダを選ぶと、undefined になる。 */
export function readChosenFolder(files: File[]): ChosenFolder | undefined {
  if (files.length === 0) return undefined;
  const [name] = files[0].webkitRelativePath.split("/");
  return { name, files: files.filter(isVisible) };
}

/** ドラッグして落としたフォルダ。フォルダが 1 つだけでなければ、undefined になる。 */
export async function readDroppedFolder(
  dropped: DataTransfer,
): Promise<ChosenFolder | undefined> {
  // 落とした直後にしか読めないので、待つ前に取り出しておく
  const entries = [...dropped.items].map((item) => item.webkitGetAsEntry());
  const [entry] = entries;
  if (entries.length !== 1 || !entry || !isDirectory(entry)) return undefined;
  return {
    name: entry.name,
    files: (await readFiles(entry)).filter(isVisible),
  };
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
