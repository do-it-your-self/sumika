interface ChoiceFieldProps {
  label: string;
  name: string;
  /** 選べるもの。左から順に並べる */
  choices: { value: string; label: string }[];
  /** 選ばれている値。まだ選ばれていなければ undefined */
  value: string | undefined;
  onChange: (value: string) => void;
}

/** どれか 1 つを必ず選ぶ、横並びのボタン。 */
export function ChoiceField({
  label,
  name,
  choices,
  value,
  onChange,
}: ChoiceFieldProps) {
  return (
    <fieldset className="grid justify-items-start gap-2">
      <legend className="mb-2 text-sm text-foreground/70">{label}</legend>
      <div className="flex flex-wrap rounded-lg bg-field p-1">
        {choices.map((choice) => (
          <label
            key={choice.value}
            className="cursor-pointer rounded-md px-4 py-2 has-checked:bg-accent has-checked:text-background has-focus-visible:outline-2 has-focus-visible:outline-foreground"
          >
            <input
              type="radio"
              name={name}
              value={choice.value}
              required
              checked={choice.value === value}
              onChange={() => onChange(choice.value)}
              className="sr-only"
            />
            {choice.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
