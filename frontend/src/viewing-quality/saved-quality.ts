import {
  readViewingQuality,
  writeViewingQuality,
} from "../authentication/cognito";
import { skipsLogin } from "../authentication/development-login";
import { toQuality, type ViewingQuality } from "./quality";

/** ログインを飛ばしているときは、アカウントが無いので、このブラウザーに覚える */
const STORAGE_KEY = "viewing-quality";

export async function readQuality(): Promise<ViewingQuality> {
  if (skipsLogin()) return toQuality(localStorage.getItem(STORAGE_KEY));
  return toQuality(await readViewingQuality());
}

export async function saveQuality(quality: ViewingQuality): Promise<void> {
  if (skipsLogin()) localStorage.setItem(STORAGE_KEY, quality);
  else await writeViewingQuality(quality);
}
