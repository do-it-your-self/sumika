import { QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useParams } from "react-router";
import { createQueryClient } from "../query-client";
import type { OpenedLink } from "../viewing-links/check-password";
import { closeLink } from "../viewing-links/opened-link";
import { PasswordForm } from "../viewing-links/PasswordForm";
import { Viewing } from "./ViewingPage";

/** 不動産会社が送った内見用の URL の画面。パスワードを確かめてから、ログインなしで内見を始める。 */
export function OpenedLinkPage() {
  const { token = "" } = useParams();
  // 別の URL に移ったら、パスワードの入力からやり直す
  return <LinkViewing key={token} token={token} />;
}

function LinkViewing({ token }: { token: string }) {
  // ログインしている人が開いても、その人のメモなどと混ざらないように、読んだデータを分けて持つ
  const [queryClient] = useState(createQueryClient);
  const [opened, setOpened] = useState<OpenedLink>();
  useEffect(() => closeLink, []);

  return (
    <QueryClientProvider client={queryClient}>
      {!opened && <PasswordForm token={token} onOpen={setOpened} />}
      {opened && (
        <Viewing
          propertyId={opened.propertyId}
          isVisitor
          savedConversation={opened.savedConversation}
        />
      )}
    </QueryClientProvider>
  );
}
