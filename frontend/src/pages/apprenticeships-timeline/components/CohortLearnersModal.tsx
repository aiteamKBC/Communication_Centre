import LoadingBars from '../../../components/feature/LoadingBars';
import { useEffect, useMemo, useState } from 'react';
import { fetchWithTimeout } from '../../../utils/fetchWithTimeout';

export interface CohortLearnersTarget {
  /** Programme name shown in the header. */
  programmeName: string;
  /** Cohorts to list, in timeline order. */
  cohorts: Array<{ id: string; label: string }>;
  /** When set, only this cohort is shown (opened from a cohort row). */
  focusCohortId?: string;
}

interface CohortLearner {
  learnerIdentity: string;
  name: string;
  email: string;
}

interface CohortSection {
  cohortId: string;
  cohortName: string;
  startDate: string;
  total: number;
  learners: CohortLearner[];
}

interface Props {
  target: CohortLearnersTarget;
  onClose: () => void;
}

export default function CohortLearnersModal({ target, onClose }: Props) {
  const [sections, setSections] = useState<CohortSection[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());

  const cohortIds = useMemo(
    () => (target.focusCohortId ? [target.focusCohortId] : target.cohorts.map(cohort => cohort.id)),
    [target],
  );
  const cohortIdsKey = cohortIds.join('|');

  useEffect(() => {
    let cancelled = false;
    setSections(null);
    setError('');
    const params = new URLSearchParams();
    cohortIdsKey.split('|').filter(Boolean).forEach(id => params.append('cohortId', id));
    void (async () => {
      try {
        const response = await fetchWithTimeout(`/api/training-plan/cohort-learner-list/?${params.toString()}`, { cache: 'no-store', timeoutMs: 20000 });
        const payload = await response.json().catch(() => ({})) as { cohorts?: CohortSection[]; total?: number; detail?: string };
        if (cancelled) return;
        if (!response.ok) {
          setError(payload.detail || 'Could not load cohort learners.');
          return;
        }
        setSections(Array.isArray(payload.cohorts) ? payload.cohorts : []);
        setTotal(payload.total ?? 0);
      } catch {
        if (!cancelled) setError('Could not load cohort learners.');
      }
    })();
    return () => { cancelled = true; };
  }, [cohortIdsKey]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const labelById = useMemo(() => new Map(target.cohorts.map(cohort => [cohort.id, cohort.label])), [target.cohorts]);
  const query = search.trim().toLowerCase();
  const visibleSections = useMemo(() => (sections || []).map(section => ({
    ...section,
    visibleLearners: query
      ? section.learners.filter(learner => [learner.name, learner.email].some(value => (value || '').toLowerCase().includes(query)))
      : section.learners,
  })), [sections, query]);

  const isSingleCohort = Boolean(target.focusCohortId);
  const focusLabel = target.focusCohortId ? labelById.get(target.focusCohortId) || '' : '';
  const toggle = (cohortId: string) => setCollapsed(current => {
    const next = new Set(current);
    if (next.has(cohortId)) next.delete(cohortId); else next.add(cohortId);
    return next;
  });
  const allCollapsed = Boolean(sections?.length) && sections!.every(section => collapsed.has(section.cohortId));

  return (
    <div className="fixed inset-0 z-[120] flex items-center justify-center p-4" role="dialog" aria-modal="true"
      aria-label={isSingleCohort ? `Learners in ${focusLabel}` : `Learners in ${target.programmeName}`}>
      <div className="absolute inset-0 bg-slate-950/35 backdrop-blur-[5px]" onClick={onClose} />
      <div className="relative flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 px-5 py-4" style={{ background: '#1B2A4A' }}>
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white/60">{target.programmeName}</p>
            <h3 className="mt-1 text-base font-extrabold text-white">
              {isSingleCohort ? `${focusLabel} learners` : 'Programme learners'}
            </h3>
            {sections && (
              <p className="mt-1 text-xs text-white/70">
                {total} learner{total === 1 ? '' : 's'}
                {!isSingleCohort && ` across ${sections.length} cohort${sections.length === 1 ? '' : 's'}`}
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} aria-label="Close"
            className="flex h-8 w-8 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/15 hover:text-white">
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        {!sections && !error && (
          <div className="flex items-center justify-center gap-2 px-5 py-12 text-sm text-slate-500">
            <LoadingBars inline />
          </div>
        )}
        {error && <p role="alert" className="px-5 py-10 text-center text-sm text-red-600">{error}</p>}

        {sections && (
          <>
            <div className="flex items-center gap-2 border-b border-slate-200 px-5 py-3">
              <input type="search" value={search} onChange={event => setSearch(event.target.value)}
                placeholder="Search by name or email…"
                className="h-9 min-w-0 flex-1 rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-kbc-navy" />
              {!isSingleCohort && sections.length > 1 && (
                <button type="button"
                  onClick={() => setCollapsed(allCollapsed ? new Set() : new Set(sections.map(section => section.cohortId)))}
                  className="h-9 shrink-0 rounded-lg border border-slate-200 px-3 text-xs font-bold text-slate-600 hover:bg-slate-50">
                  {allCollapsed ? 'Expand all' : 'Collapse all'}
                </button>
              )}
            </div>

            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-5 py-3">
              {visibleSections.map(section => {
                const isCollapsed = !isSingleCohort && collapsed.has(section.cohortId) && !query;
                const label = labelById.get(section.cohortId) || section.cohortName;
                return (
                  <section key={section.cohortId} className="overflow-hidden rounded-lg border border-slate-200">
                    <button type="button" onClick={() => !isSingleCohort && toggle(section.cohortId)}
                      aria-expanded={!isCollapsed}
                      className={`flex w-full items-center gap-2 bg-slate-50 px-3 py-2 text-left ${isSingleCohort ? 'cursor-default' : 'hover:bg-slate-100'}`}>
                      {!isSingleCohort && (
                        <i className={isCollapsed ? 'ri-arrow-right-s-line text-slate-400' : 'ri-arrow-down-s-line text-slate-400'} />
                      )}
                      <span className="text-sm font-extrabold text-kbc-navy">{label}</span>
                      {section.startDate && <span className="text-[11px] text-slate-400">{section.startDate}</span>}
                      <span className="ml-auto rounded-full bg-kbc-navy px-2 py-0.5 text-[11px] font-bold text-white">
                        {query ? `${section.visibleLearners.length} / ${section.total}` : section.total} learner{section.total === 1 ? '' : 's'}
                      </span>
                    </button>
                    {!isCollapsed && (
                      section.visibleLearners.length ? (
                        <ul className="divide-y divide-slate-100">
                          {section.visibleLearners.map(learner => (
                            <li key={learner.learnerIdentity} className="flex items-center gap-3 px-3 py-2">
                              <div className="min-w-0 flex-1">
                                <p className="truncate text-sm font-bold text-slate-800">{learner.name || learner.email}</p>
                                {learner.email && <p className="truncate text-xs text-slate-500">{learner.email}</p>}
                              </div>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="px-3 py-3 text-xs text-slate-400">
                          {query ? 'No learners match.' : "No learners are assigned to this cohort's modules yet."}
                        </p>
                      )
                    )}
                  </section>
                );
              })}
            </div>
            <p className="border-t border-slate-200 px-5 py-2 text-[11px] text-slate-400">
              A cohort's learners are everyone assigned to any of its modules through Subprogramme Students. A learner in several cohorts is counted once in the total.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
