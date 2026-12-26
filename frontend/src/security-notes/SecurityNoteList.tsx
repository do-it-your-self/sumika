import { MapPin } from "lucide-react";
import { Link, type LinkProps } from "react-router";
import type { SecurityNote } from "../api";
import { linkToObject } from "../object-visit/object-in-link";
import { returnTo } from "../viewing/place-to-return";

const SEVERITIES = [
  { severity: "high", label: "重さ 高", color: "text-alert" },
  { severity: "medium", label: "重さ 中", color: "text-accent" },
  { severity: "low", label: "重さ 低", color: "text-foreground/70" },
] as const;

interface SecurityNoteListProps {
  propertyId: number;
  notes: SecurityNote[];
  /** 指摘の文を書いてもらっている間 */
  isWriting: boolean;
}

/** 防犯の指摘を、重さごとに並べる。行を押すと、その窓やドアが見える所から内見を始める。 */
export function SecurityNoteList({
  propertyId,
  notes,
  isWriting,
}: SecurityNoteListProps) {
  return SEVERITIES.map(({ severity, label, color }) => {
    const found = notes.filter((note) => note.severity === severity);
    if (found.length === 0) return null;
    return (
      <section key={severity} className="grid gap-3">
        <h4 className={`font-bold text-lg ${color}`}>{label}</h4>
        <ul className="grid gap-3">
          {found.map((note) => (
            <li key={note.object_id}>
              <NoteRow
                note={note}
                to={linkToObject(propertyId, note.object_id)}
                state={returnTo(`/company/properties/${propertyId}/security`)}
                isWriting={isWriting}
              />
            </li>
          ))}
        </ul>
      </section>
    );
  });
}

interface NoteRowProps {
  note: SecurityNote;
  to: string;
  state: LinkProps["state"];
  isWriting: boolean;
}

function NoteRow({ note, to, state, isWriting }: NoteRowProps) {
  return (
    <Link
      to={to}
      state={state}
      className="grid gap-2 rounded-lg border border-line bg-panel px-5 py-4 hover:border-accent"
    >
      <div className="flex items-center justify-between gap-4">
        <h5 className="font-bold">{note.name}</h5>
        <span className="flex shrink-0 items-center gap-1 text-accent">
          <MapPin aria-hidden="true" className="size-4" />
          3D で見る
        </span>
      </div>
      {note.text && <p>{note.text}</p>}
      {!note.text && isWriting && (
        <p className="text-foreground/70">説明を書いています…</p>
      )}
      <ul className="text-sm text-foreground/70">
        {note.evidence.map((sentence) => (
          <li key={sentence}>{sentence}</li>
        ))}
      </ul>
    </Link>
  );
}
