interface CheckListFieldProps {
  label: string;
  name: string;
  choices: { value: string; label: string }[];
  /** 初めから選んでおく値 */
  defaultValues?: string[];
}

/** いくつでも選べる、チェック欄の並び。 */
export function CheckListField({
  label,
  name,
  choices,
  defaultValues = [],
}: CheckListFieldProps) {
  return (
    <fieldset>
      <legend className="mb-1 text-sm text-foreground/70">{label}</legend>
      <div className="grid gap-x-4 sm:grid-cols-2 lg:grid-cols-3">
        {choices.map((choice) => (
          <label
            key={choice.value}
            className="flex cursor-pointer items-center gap-3 py-2"
          >
            <input
              type="checkbox"
              name={name}
              value={choice.value}
              defaultChecked={defaultValues.includes(choice.value)}
              className="size-5 shrink-0 accent-accent"
            />
            {choice.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
