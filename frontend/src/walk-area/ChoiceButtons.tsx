interface ChoiceButtonsProps<Value> {
  /** 何を選ぶものか。読み上げに使う */
  label: string;
  choices: { value: Value; name: string }[];
  chosen: Value;
  onChoose: (value: Value) => void;
}

/** 横に並べたボタンから、1 つを選ぶ。 */
export function ChoiceButtons<Value extends string | number>({
  label,
  choices,
  chosen,
  onChoose,
}: ChoiceButtonsProps<Value>) {
  return (
    <fieldset className="flex flex-wrap gap-1 rounded-lg bg-field p-1">
      <legend className="sr-only">{label}</legend>
      {choices.map(({ value, name }) => (
        <button
          key={value}
          type="button"
          aria-pressed={value === chosen}
          onClick={() => onChoose(value)}
          className="rounded-md px-4 py-2 text-sm aria-pressed:bg-accent aria-pressed:text-background"
        >
          {name}
        </button>
      ))}
    </fieldset>
  );
}
