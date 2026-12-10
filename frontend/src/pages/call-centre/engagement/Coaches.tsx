import LoadingBars from '../../../components/feature/LoadingBars';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { PointerEvent, RefObject, ReactNode } from 'react';
import { ArrowUpRight, BookOpen, ChevronLeft, ChevronRight, Search, Users, UserRound, PhoneOff } from 'lucide-react';
import CoachActivity from '../../coach-centre/CoachActivity';
import CoachDesk from '../../coach-centre/CoachDesk';
import { useCallCentre } from '../api';

type Coach = {
  email: string; name: string; learners: number; missed_lectures: number; learners_with_missed: number;
  not_called: number; has_access: boolean;
};
type Listing = { coaches: Coach[]; unmatched_learners: number; complete: boolean };
type Order = 'name' | 'missed';

/** The director's Coaches tab: every coach with active learners, and any coach's desk opened from it. */
export default function Coaches({ coach, onOpen, onBack, onRequestCall, onRefresh, date, name, status }: {
  coach: string | null; onOpen: (email: string) => void; onBack: () => void;
  onRequestCall: () => void; onRefresh: () => void; date: string; name: string; status?: ReactNode;
}) {
  if (coach) {
    return (
      <>
        <CoachDesk key={coach} target={{ coach }} onBack={onBack} />
        <CoachActivity key={`log:${coach}`} coach={coach} />
      </>
    );
  }
  return <CoachIndex onOpen={onOpen} onRequestCall={onRequestCall} onRefresh={onRefresh} date={date} name={name} status={status} />;
}

function CoachIndex({ onOpen, onRequestCall, onRefresh, date, name, status }: { onOpen: (email: string) => void; onRequestCall: () => void; onRefresh: () => void; date: string; name: string; status?: ReactNode }) {
  const listing = useCallCentre<Listing>('coaches/');
  const [search, setSearch] = useState('');
  const [order, setOrder] = useState<Order>('name');
  const track = useRef<HTMLDivElement>(null);
  const move = (direction: number) => {
    const el = track.current;
    if (!el) return;
    const card = el.firstElementChild as HTMLElement | null;
    el.scrollBy({ left: direction * ((card?.offsetWidth || el.clientWidth) + 14), behavior: 'smooth' });
  };
  const shown = useMemo(() => {
    const query = search.trim().toLowerCase();
    const found = (listing.data?.coaches || []).filter(c => !query || `${c.name} ${c.email}`.toLowerCase().includes(query));
    return order === 'missed' ? [...found].sort((a, b) => b.missed_lectures - a.missed_lectures) : found;
  }, [listing.data, search, order]);

  if (!listing.data) {
    return listing.error
      ? <div role="alert"><p>{listing.error}</p><button type="button" onClick={listing.refresh}>Try again</button></div>
      : <div className="workspace-page-loading"><LoadingBars /></div>;
  }
  const { coaches, unmatched_learners: unmatched, complete } = listing.data;
  const totals = coaches.reduce((sum, c) => ({ learners: sum.learners + c.learners, missed: sum.missed + c.missed_lectures, notCalled: sum.notCalled + c.not_called }), { learners: 0, missed: 0, notCalled: 0 });
  return (
    <div className="dd coaches-index">
      <div className="coaches-intro">
        <div><span className="coaches-kicker">KENT BUSINESS COLLEGE · ENGAGEMENT · DIRECTOR</span><h1>Coaches</h1><p>{date} · {name}</p></div>
        <div className="coaches-intro-actions">
          <button type="button" className="primary" onClick={onRequestCall}>+ Request a call</button>
          <button type="button" onClick={() => { onRefresh(); listing.refresh(); }}>Refresh</button>
        </div>
      </div>
      {status}
      <div className="coaches-summary" aria-label="Coaching overview totals">
        <div><span className="coaches-summary-icon"><Users size={18} /></span><span><small>Coaches</small><strong>{coaches.length}</strong></span></div>
        <div><span className="coaches-summary-icon"><UserRound size={18} /></span><span><small>Active learners</small><strong>{totals.learners}</strong></span></div>
        <div className="amber"><span className="coaches-summary-icon amber"><BookOpen size={18} /></span><span><small>Missed lectures</small><strong>{totals.missed}</strong></span></div>
        <div className="rose"><span className="coaches-summary-icon rose"><PhoneOff size={18} /></span><span><small>Not called</small><strong>{totals.notCalled}</strong></span></div>
      </div>
      {!complete && <p className="ec-alert" role="alert">Not every learner source could be read just now, so these numbers may be short.</p>}
      {listing.error && <p className="ec-alert" role="alert">Could not refresh: {listing.error} Showing the last loaded list.</p>}
      {unmatched > 0 && (
        <p className="ec-alert">
          {unmatched} active learner{unmatched === 1 ? ' has' : 's have'} a coach with no single known email, so they are on no
          coach’s desk. Their coach email in the LMS needs fixing.
        </p>
      )}
      <section className="coaches-directory" aria-labelledby="coaches-directory-title">
      <div className="coaches-directory-heading"><div><h2 id="coaches-directory-title">Your coaches</h2></div><span className="coaches-count">{shown.length} of {coaches.length} coaches</span></div>
      <div className="ec-tools coaches-tools">
        <span className="coaches-search"><Search size={17} aria-hidden="true" /><input type="search" value={search} placeholder="Search by name or email" aria-label="Find a coach" onChange={event => setSearch(event.target.value)} /></span>
        <select value={order} aria-label="Order" onChange={event => setOrder(event.target.value as Order)}>
          <option value="name">By name</option>
          <option value="missed">Most missed lectures first</option>
        </select>
        {shown.length > 0 && <div className="coaches-carousel-controls">
          <button type="button" aria-label="Previous coaches" onClick={() => move(-1)}><ChevronLeft size={18} /></button>
          <button type="button" aria-label="Next coaches" onClick={() => move(1)}><ChevronRight size={18} /></button>
        </div>}
      </div>
      {shown.length === 0 ? <p className="ec-muted">{coaches.length ? 'No coach matches.' : 'No coach has active learners.'}</p> : (
        <CoachCarousel coaches={shown} onOpen={onOpen} track={track} />
      )}
      </section>
      <CoachActivity coaches={coaches} />
    </div>
  );
}

function CoachCarousel({ coaches, onOpen, track }: { coaches: Coach[]; onOpen: (email: string) => void; track: RefObject<HTMLDivElement | null> }) {
  const drag = useRef<{ x: number; scroll: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (hovered || focused || media.matches) return;
    const timer = window.setInterval(() => {
      const el = track.current;
      if (!el || el.scrollWidth <= el.clientWidth) return;
      const atEnd = el.scrollLeft >= el.scrollWidth - el.clientWidth - 2;
      const card = el.firstElementChild as HTMLElement | null;
      el.scrollTo({ left: atEnd ? 0 : el.scrollLeft + (card?.offsetWidth || el.clientWidth) + 14, behavior: 'smooth' });
    }, 3500);
    return () => window.clearInterval(timer);
  }, [hovered, focused, coaches]);

  const pointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType !== 'mouse' || event.button !== 0) return;
    suppressClick.current = false;
    drag.current = { x: event.clientX, scroll: event.currentTarget.scrollLeft, moved: false };
  };
  const pointerMove = (event: PointerEvent<HTMLDivElement>) => {
    const start = drag.current;
    if (!start) return;
    const distance = event.clientX - start.x;
    if (Math.abs(distance) > 5) {
      start.moved = true;
      event.currentTarget.setPointerCapture(event.pointerId);
      event.currentTarget.scrollLeft = start.scroll - distance;
    }
  };
  const pointerEnd = () => {
    if (drag.current?.moved) suppressClick.current = true;
    drag.current = null;
  };

  return (
    <div className="coaches-carousel" role="region" aria-label="Coaches carousel" aria-roledescription="carousel"
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
      <div ref={track} className="dd-people coaches-carousel-track" onPointerDown={pointerDown} onPointerMove={pointerMove}
        onPointerUp={pointerEnd} onPointerCancel={pointerEnd} onClickCapture={event => {
          if (suppressClick.current) { event.preventDefault(); event.stopPropagation(); suppressClick.current = false; }
        }}>
          {coaches.map(c => (
            <button key={c.email} type="button" className="dd-person" onClick={() => onOpen(c.email)}>
              <span className="coaches-person-top"><span className="coaches-avatar" aria-hidden="true">{(c.name || c.email).trim().split(/\s+/).slice(0, 2).map(part => part[0]?.toUpperCase()).join('')}</span><ArrowUpRight size={18} aria-hidden="true" /></span>
              <span className="dd-person-head">
                <strong>{c.name || c.email}</strong>
                <span>{c.email}</span>
              </span>
              <span><span className={`ec-tag ${c.has_access ? 'green' : ''}`}>{c.has_access ? 'Uses the coaches’ screen' : 'No coach access yet'}</span></span>
              <span className="dd-person-figures">
                <span><b>{c.learners}</b>learners</span>
                <span><b>{c.missed_lectures}</b>missed lectures</span>
                <span><b>{c.learners_with_missed}</b>learners missing</span>
                <span><b>{c.not_called}</b>not called</span>
              </span>
            </button>
          ))}
      </div>
    </div>
  );
}
