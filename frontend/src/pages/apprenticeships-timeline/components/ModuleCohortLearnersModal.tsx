import LoadingBars from '../../../components/feature/LoadingBars';
import { useEffect, useMemo, useState } from 'react';
import { fetchWithTimeout } from '../../../utils/fetchWithTimeout';

export interface ModuleCohortLearnersTarget {
  cohortId: string;
  moduleBlockId: string;
  moduleLabel: string;
  programmeName: string;
  cohortLabel: string;
  /** Set for LMS Training Plan modules: learners come from the LMS instead of Subprogramme Students. */
  lmsModuleId?: string;
}

interface CohortLearner {
  learnerIdentity: string;
  name: string;
  email: string;
  status?: string;
  selected: boolean;
}

interface OutsideLearner {
  learnerIdentity: string;
  name: string;
  email: string;
  status?: string;
}

interface CohortLearnersPayload {
  cohortTotal: number;
  selectedCount: number;
  /** Assigned learners who are in this cohort (equals selectedCount for the current plan). */
  selectedInCohort: number;
  cohortMatched: boolean;
  groupName: string;
  learners: CohortLearner[];
  outsideCohort: OutsideLearner[];
}

type Filter = 'all' | 'module' | 'cohort';

interface Props {
  target: ModuleCohortLearnersTarget;
  onClose: () => void;
}

export default function ModuleCohortLearnersModal({ target, onClose }: Props) {
  const [data, setData] = useState<CohortLearnersPayload | null>(null);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('all');

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError('');
    void (async () => {
      try {
        const url = target.lmsModuleId
          ? `/api/training-plan/lms-learner-counts/${encodeURIComponent(target.lmsModuleId)}/learners/`
          : `/api/training-plan/cohorts/${encodeURIComponent(target.cohortId)}/modules/${encodeURIComponent(target.moduleBlockId)}/cohort-learners/`;
        const response = await fetchWithTimeout(url, { cache: 'no-store', timeoutMs: 20000 });
        const payload = await response.json().catch(() => ({})) as Partial<CohortLearnersPayload> & { detail?: string };
        if (cancelled) return;
        if (!response.ok) {
          setError(payload.detail || 'Could not load cohort learners.');
          return;
        }
        setData({
          cohortTotal: payload.cohortTotal ?? 0,
          selectedCount: payload.selectedCount ?? 0,
          selectedInCohort: payload.selectedInCohort ?? payload.selectedCount ?? 0,
          cohortMatched: payload.cohortMatched ?? true,
          groupName: payload.groupName ?? '',
          learners: Array.isArray(payload.learners) ? payload.learners : [],
          outsideCohort: Array.isArray(payload.outsideCohort) ? payload.outsideCohort : [],
        });
      } catch {
        if (!cancelled) setError('Could not load cohort learners.');
      }
    })();
    return () => { cancelled = true; };
  }, [target.cohortId, target.moduleBlockId, target.lmsModuleId]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const visibleLearners = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (data?.learners || []).filter(learner => {
      if (filter === 'module' && !learner.selected) return false;
      if (filter === 'cohort' && learner.selected) return false;
      if (!query) return true;
      return [learner.name, learner.email].some(value => (value || '').toLowerCase().includes(query));
    });
  }, [data, filter, search]);

  const isLms = Boolean(target.lmsModuleId);
  const query = search.trim().toLowerCase();
  const visibleOutside = (data?.outsideCohort || []).filter(learner =>
    !query || [learner.name, learner.email].some(value => (value || '').toLowerCase().includes(query)));
  const cohortOnlyCount = data ? data.cohortTotal - data.selectedInCohort : 0;
  const filters: Array<{ key: Filter; label: string; count: number }> = data
    ? [
        { key: 'all', label: 'All cohort', count: data.cohortTotal },
        { key: 'module', label: 'In this module', count: data.selectedInCohort },
        { key: 'cohort', label: 'Cohort only', count: cohortOnlyCount },
      ]
    : [];

  return (
    <div className="fixed inset-0 z-[120] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={`Learners for ${target.moduleLabel}`}>
      <div className="absolute inset-0 bg-slate-950/35 backdrop-blur-[5px]" onClick={onClose} />
      <div className="relative flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 px-5 py-4" style={{ background: '#1B2A4A' }}>
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white/60">{target.programmeName} - {target.cohortLabel}{data?.groupName ? ` - ${data.groupName}` : ''}</p>
            <h3 className="mt-1 text-base font-extrabold text-white">{isLms ? 'LMS module learners' : 'Module learners'}</h3>
            <p className="mt-1 text-xs text-white/70">{target.moduleLabel}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close"
            className="flex h-8 w-8 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/15 hover:text-white">
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        {!data && !error && (
          <div className="flex items-center justify-center gap-2 px-5 py-12 text-sm text-slate-500">
            <LoadingBars inline />
          </div>
        )}
        {error && <p role="alert" className="px-5 py-10 text-center text-sm text-red-600">{error}</p>}

        {data && (
          <>
            <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 px-5 py-3">
              <p className="mr-auto text-sm text-slate-600">
                <span className="text-lg font-extrabold text-kbc-navy">{data.selectedCount}</span>
                <span className="font-semibold"> / {data.cohortTotal}</span> {isLms ? 'assigned in the LMS' : 'cohort learners in this module'}
                {data.outsideCohort.length > 0 && (
                  <span className="block text-xs text-slate-500">
                    {data.selectedInCohort} from this cohort, {data.outsideCohort.length} from outside it
                  </span>
                )}
              </p>
              {filters.map(item => (
                <button key={item.key} type="button" onClick={() => setFilter(item.key)}
                  className={`rounded-full border px-3 py-1 text-xs font-bold transition-colors ${filter === item.key ? 'border-kbc-navy bg-kbc-navy text-white' : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'}`}>
                  {item.label} <span className="opacity-70">{item.count}</span>
                </button>
              ))}
            </div>
            <div className="px-5 pt-3">
              <input type="search" value={search} onChange={event => setSearch(event.target.value)}
                placeholder="Search by name or email…"
                className="h-9 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-kbc-navy" />
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto px-5 py-3">
              {visibleLearners.length > 0 ? (
                <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                  {visibleLearners.map(learner => (
                    <li key={learner.learnerIdentity}
                      className={`flex items-center gap-3 px-3 py-2 ${learner.selected ? 'bg-emerald-50/60' : ''}`}>
                      <input type="checkbox" checked={learner.selected} readOnly tabIndex={-1}
                        aria-label={learner.selected ? `${learner.name} is in this module` : `${learner.name} is not in this module`}
                        className="pointer-events-none h-4 w-4 shrink-0 accent-emerald-600" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-bold text-slate-800">{learner.name || learner.email}</p>
                        {learner.email && <p className="truncate text-xs text-slate-500">{learner.email}</p>}
                      </div>
                      {learner.status && <span className="hidden shrink-0 text-[11px] font-semibold text-slate-400 sm:inline">{learner.status}</span>}
                      <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${learner.selected ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-500'}`}>
                        {learner.selected ? 'In module' : 'Cohort only'}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="py-6 text-center text-sm text-slate-500">
                  {data.learners.length ? 'No learners match.'
                    : isLms ? (data.cohortMatched ? 'This LMS cohort has no learners.' : 'This module is not linked to an LMS cohort.')
                    : "No learners are assigned to this cohort's modules yet."}
                </p>
              )}

              {visibleOutside.length > 0 && filter !== 'cohort' && (
                <div className="mt-4">
                  <p className="mb-2 text-xs font-extrabold uppercase tracking-wide text-amber-700">
                    Assigned to this module but not in this cohort ({data.outsideCohort.length})
                  </p>
                  <ul className="divide-y divide-amber-100 rounded-lg border border-amber-200 bg-amber-50/50">
                    {visibleOutside.map(learner => (
                      <li key={learner.learnerIdentity} className="flex items-center gap-3 px-3 py-2">
                        <input type="checkbox" checked readOnly tabIndex={-1} aria-hidden="true"
                          className="pointer-events-none h-4 w-4 shrink-0 accent-amber-500" />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-bold text-slate-800">{learner.name || learner.email}</p>
                          {learner.email && <p className="truncate text-xs text-slate-500">{learner.email}</p>}
                        </div>
                        {learner.status && <span className="hidden shrink-0 text-[11px] font-semibold text-slate-400 sm:inline">{learner.status}</span>}
                        <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">Other cohort</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

            </div>
            <p className="border-t border-slate-200 px-5 py-2 text-[11px] text-slate-400">
              {isLms
                ? "Read only, from the LMS. The cohort is every LMS learner in this module's cohort; ticked learners are assigned to this module in the LMS."
                : "Read only. The cohort's learners are everyone assigned to any of its modules through Subprogramme Students. Change them from Subprogramme Students."}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
