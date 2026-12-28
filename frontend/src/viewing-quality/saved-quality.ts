import {
  readViewingQuality,
  writeViewingQuality,
} from "../authentication/cognito";
import { skipsLogin } from "../authentication/development-login";
import { openedLinkCredential } from "../viewing-links/opened-link";
import { toQuality, type ViewingQuality } from "./quality";

/** アカウントが無いときに、このブラウザーに覚える場所の名前 */
const STORAGE_KEY = "viewing-quality";

/** ログインを飛ばしているか、内見用の URL から開いている。 */
function hasNoAccount() {
  return skipsLogin() || openedLinkCredential() !== undefined;
}

export async function readQuality(): Promise<ViewingQuality> {
  if (hasNoAccount()) return toQuality(localStorage.getItem(STORAGE_KEY));
  return toQuality(await readViewingQuality());
}

export async function saveQuality(quality: ViewingQuality): Promise<void> {
  if (hasNoAccount()) localStorage.setItem(STORAGE_KEY, quality);
  else await writeViewingQuality(quality);
}
