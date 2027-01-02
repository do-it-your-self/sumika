interface StepButtonsProps {
  /** 前の手順へ戻る。最初の手順では渡さない */
  onBack?: () => void;
  /** 進むボタンの文字 */
  next: string;
  /** フォームを送って進むときは渡さない */
  onNext?: () => void;
  isNextDisabled?: boolean;
  /** 保存している間は、戻ることも、もう一度送ることもできない */
  isSaving?: boolean;
  /** 進めない理由か、保存の結果 */
  notice?: string | null;
}

/** ウィザードの手順の下に出す、戻るボタンと進むボタン。 */
export function StepButtons({
  onBack,
  next,
  onNext,
  isNextDisabled = false,
  isSaving = false,
  notice,
}: StepButtonsProps) {
  return (
    <div className="flex flex-wrap items-center gap-4">
      {onBack && (
        <button
          type="button"
          disabled={isSaving}
          onClick={onBack}
          className="rounded-lg bg-field px-5 py-3 font-bold disabled:opacity-50"
        >
          戻る
        </button>
      )}
      <button
        type="submit"
        disabled={isSaving || isNextDisabled}
        onClick={onNext}
        className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-50"
      >
        {next}
      </button>
      <p role="status">{notice}</p>
    </div>
  );
}
