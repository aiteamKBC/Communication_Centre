import { useEffect, useId, useState } from 'react';
import DateInput from '../../../components/feature/DateInput';

function displayDate(value: string) {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return parts ? `${parts[3]}/${parts[2]}/${parts[1]}` : value;
}

function parseDate(value: string) {
  const text = value.trim();
  const parts = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text)
    || /^(\d{2})(\d{2})(\d{4})$/.exec(text);
  const iso = parts ? `${parts[3]}-${parts[2]}-${parts[1]}` : text;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const date = new Date(`${iso}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === iso ? iso : null;
}

export default function FilterDateInput({ label, value, onChange, invalid }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  invalid?: boolean;
}) {
  const [draft, setDraft] = useState(() => displayDate(value));
  const [blurred, setBlurred] = useState(false);
  const errorId = useId();
  const invalidDraft = blurred && Boolean(draft && !parseDate(draft));

  useEffect(() => {
    setDraft(displayDate(value));
    setBlurred(false);
  }, [value]);

  return <span className="mt-1 block min-w-0">
    <span className="relative block" dir="ltr">
      <input type="text" aria-label={label} dir="ltr" lang="en-GB" inputMode="numeric"
        placeholder="DD/MM/YYYY" maxLength={10} value={draft} autoComplete="off"
        aria-invalid={invalid || invalidDraft} aria-describedby={invalidDraft ? errorId : undefined}
        onChange={event => {
          const next = event.target.value;
          const iso = parseDate(next);
          setDraft(iso ? displayDate(iso) : next);
          setBlurred(false);
          if (!next.trim() || iso) onChange(iso || '');
        }}
        onBlur={() => setBlurred(true)}
        className="block h-8 w-full min-w-0 rounded-md border border-slate-200 bg-white pl-2 pr-9 text-left text-xs tabular-nums text-slate-700" />
      <DateInput calendarOnly calendarLabel={`Open ${label} calendar`} value={value} tabIndex={-1} aria-hidden="true"
        onChange={event => {
          setDraft(displayDate(event.target.value));
          setBlurred(false);
          onChange(event.target.value);
        }} />
    </span>
    {invalidDraft && <span id={errorId} role="alert" className="mt-1 block text-xs text-red-700">Enter a valid date as DD/MM/YYYY.</span>}
  </span>;
}
