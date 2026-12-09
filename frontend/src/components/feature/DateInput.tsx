import { useEffect, useRef, useState, type ChangeEvent, type InputHTMLAttributes } from 'react';
import { createPortal } from 'react-dom';
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react';
import './date-input.css';

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> & { calendarOnly?: boolean; calendarLabel?: string };
const isoDay = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
const parse = (value: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value); return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : new Date(); };

export default function DateInput({ value, min, max, onChange, disabled, calendarOnly, calendarLabel, ...props }: Props) {
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(() => parse(String(value || '')));
  const [position, setPosition] = useState({ top: 0, left: 0 });
  const buttonRef = useRef<HTMLButtonElement>(null);
  const popupRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const selected = String(value || '');
  const valid = (date: string) => (!min || date >= min) && (!max || date <= max);

  useEffect(() => {
    if (!open) return;
    const place = () => {
      const rect = buttonRef.current?.getBoundingClientRect();
      if (!rect) return;
      const width = Math.min(300, window.innerWidth - 16);
      const height = popupRef.current?.offsetHeight || 340;
      setPosition({ left: Math.max(8, Math.min(rect.right - width, window.innerWidth - width - 8)), top: rect.bottom + height + 8 <= window.innerHeight ? rect.bottom + 8 : Math.max(8, rect.top - height - 8) });
    };
    const outside = (event: PointerEvent) => {
      if (!popupRef.current?.contains(event.target as Node) && !buttonRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const key = (event: KeyboardEvent) => { if (event.key === 'Escape') { setOpen(false); buttonRef.current?.focus(); } };
    place(); window.addEventListener('resize', place); window.addEventListener('scroll', place, true);
    document.addEventListener('pointerdown', outside); document.addEventListener('keydown', key);
    return () => { window.removeEventListener('resize', place); window.removeEventListener('scroll', place, true); document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', key); };
  }, [open, month]);

  useEffect(() => {
    if (open) popupRef.current?.querySelector<HTMLButtonElement>('.is-selected:not(:disabled), .is-today:not(:disabled), .shared-calendar-grid button:not(:disabled), .shared-calendar-header button')?.focus();
  }, [open]);

  const choose = (next: string) => {
    // Preserve the existing input change handlers and form validation.
    if (inputRef.current) {
      const input = inputRef.current;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(input, next);
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
    }
    setOpen(false); buttonRef.current?.focus();
  };
  const year = month.getFullYear(), monthIndex = month.getMonth();
  const first = new Date(year, monthIndex, 1).getDay();
  const days = new Date(year, monthIndex + 1, 0).getDate();
  const today = isoDay(new Date());
  return <span className={`shared-date-input${calendarOnly ? ' shared-date-input--icon' : ''}`}>
    <input {...props} ref={inputRef} type="date" value={value} min={min} max={max} disabled={disabled} onChange={onChange as (event: ChangeEvent<HTMLInputElement>) => void} />
    <button ref={buttonRef} type="button" className="shared-date-trigger" disabled={disabled} aria-label={calendarLabel || `Open ${props['aria-label'] || 'date'} calendar`} aria-expanded={open} aria-haspopup="dialog" onClick={event => { event.preventDefault(); setMonth(parse(selected)); setOpen(!open); }}><CalendarDays size={17} aria-hidden="true" /></button>
    {open && createPortal(<div ref={popupRef} className="shared-calendar" role="dialog" aria-label="Choose date" style={{ top: position.top, left: position.left }}>
      <div className="shared-calendar-header"><strong aria-live="polite">{month.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}</strong><span>
        <button type="button" aria-label="Previous month" onClick={() => setMonth(new Date(year, monthIndex - 1, 1))}><ChevronLeft size={17} /></button>
        <button type="button" aria-label="Next month" onClick={() => setMonth(new Date(year, monthIndex + 1, 1))}><ChevronRight size={17} /></button>
      </span></div>
      <div className="shared-calendar-grid">{['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'].map((d, i) => <span className="shared-calendar-weekday" key={i}>{d}</span>)}
        {Array.from({ length: first }, (_, i) => <span key={`blank-${i}`} />)}
        {Array.from({ length: days }, (_, i) => { const date = new Date(year, monthIndex, i + 1); const iso = isoDay(date); return <button key={iso} type="button" disabled={!valid(iso)} className={`${iso === selected ? 'is-selected' : ''} ${iso === today ? 'is-today' : ''}`} aria-label={date.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} aria-pressed={iso === selected} onClick={() => choose(iso)}>{i + 1}</button>; })}
      </div>
      <div className="shared-calendar-footer"><button type="button" onClick={() => choose('')}>Clear</button><button type="button" disabled={!valid(today)} onClick={() => choose(today)}>Today</button></div>
    </div>, document.body)}
  </span>;
}
