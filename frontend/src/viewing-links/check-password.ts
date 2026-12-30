import { getOpenedViewingLink } from "../api";
import { closeLink, openLink } from "./opened-link";

export interface OpenedLink {
  propertyId: number;
}

/** パスワードを確かめて、内見を始めるために要るものを読む。違えば、API が返した理由を投げる。 */
export async function checkPassword(
  token: string,
  password: string,
): Promise<OpenedLink> {
  openLink(token, password);
  try {
    const { data: link } = await getOpenedViewingLink({ throwOnError: true });
    return { propertyId: link.property_id };
  } catch (error) {
    closeLink();
    throw error;
  }
}
