import { ChoiceButtons } from "../overhead-map/ChoiceButtons";

export type PictureVersion = "edited" | "original";

const CHOICES: { value: PictureVersion; name: string }[] = [
  { value: "edited", name: "作った画像" },
  { value: "original", name: "元の画像" },
];

interface PictureVersionsProps {
  shown: PictureVersion;
  onChange: (version: PictureVersion) => void;
}

/** 作った画像と元の画像の、どちらを見るかを選ぶ。 */
export function PictureVersions({ shown, onChange }: PictureVersionsProps) {
  return (
    <ChoiceButtons
      label="見る画像"
      choices={CHOICES}
      chosen={shown}
      onChoose={onChange}
    />
  );
}
