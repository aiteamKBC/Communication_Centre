import { useEffect, useMemo, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { api, post } from '../api';
import Dialog from './Dialog';
import { fileText, importedLearners } from './csvLearners';
import '../styles/request-call.css';

type Learner = {
  email: string; name: string; phone: string; programme: string; coach: string; organisation: string;
  cohort: string; group: string; modules: string[];
  /** Why they cannot be given a call: withdrawn, on a break or on the Do not call list ('' when they can). */
  blocked?: '' | 'do_not_call' | 'withdrawn' | 'break'; blocked_label?: string; blocked_note?: string;
};
type Specialist = { id: number; display_name: string };
type Props = { open: boolean; csrf: string; today: string; agents: Specialist[]; onClose: () => void; onCreated: (message: string) => void };
type Result = { created: number; already: number; given: Record<string, number> };
type MatchRow = { name: string; email: string; match: { email: string; name: string; phone: string } | null; how: string; problem: string };

type FacetKey = 'coach' | 'programme' | 'cohort' | 'group' | 'module' | 'organisation';
type Filters = Record<FacetKey, string>;
type Show = 'all' | 'chosen' | 'unchosen';

const SHOWN = 400;
const LIMIT = 300;
/** A learner with nothing recorded for a filter: chosen with "Not recorded". */
const NONE = '__none__';
const FACETS: { key: FacetKey; label: string; all: string; values: (l: Learner) => string[] }[] = [
  { key: 'coach', label: 'Coach', all: 'All coaches', values: l => [l.coach] },
  { key: 'programme', label: 'Programme', all: 'All programmes', values: l => [l.programme] },
  { key: 'cohort', label: 'Cohort', all: 'All cohorts', values: l => [l.cohort] },
  { key: 'group', label: 'Group', all: 'All groups', values: l => [l.group] },
  { key: 'module', label: 'Module', all: 'All modules', values: l => l.modules },
  { key: 'organisation', label: 'Employer', all: 'All employers', values: l => [l.organisation] },
];
const NO_FILTERS: Filters = { coach: '', programme: '', cohort: '', group: '', module: '', organisation: '' };

const valuesOf = (l: Learner, facet: (typeof FACETS)[number]) => {
  const found = facet.values(l).map(value => (value || '').trim()).filter(Boolean);
  return found.length ? found : [NONE];
};
/** Whether a learner passes every filter in use, leaving out ``skip`` (to count that filter's own choices). */
const passes = (l: Learner, filters: Filters, skip?: FacetKey) => FACETS.every(facet => facet.key === skip || !filters[facet.key]
  || valuesOf(l, facet).includes(filters[facet.key]));
const label = (value: string) => (value === NONE ? 'Not recorded' : value);
const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

/** "Extra calls by manager": add a call for each learner of a list from the merged LMS + Aptem directory, for the
 * learner's own specialist (or the shared queue), one specialist, or spread at random across the specialists.
 * Learners are found with filters that stack (coach, programme, cohort, group, module, employer), as on the LMS coach
 * dashboard, or imported from a file. */
export default function RequestCall({ open, csrf, today, agents, onClose, onCreated }: Props) {
  const [learners, setLearners] = useState<Learner[] | null>(null);
  const [modulesAvailable, setModulesAvailable] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [show, setShow] = useState<Show>('all');
  const [chosen, setChosen] = useState<string[]>([]);
  const [assign, setAssign] = useState('shared');
  const [phone, setPhone] = useState('');
  const [due, setDue] = useState(today);
  const [title, setTitle] = useState('');
  const [purpose, setPurpose] = useState('');
  const [formUrl, setFormUrl] = useState('');
  // "Manual cancelled MCMs and PRs": each chosen learner's missed review, so the call books and emails for it.
  const [missedMode, setMissedMode] = useState(false);
  const [missed, setMissed] = useState<Record<string, '' | 'mcm' | 'pr'>>({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [requestKey, setRequestKey] = useState(() => crypto.randomUUID());
  const [imported, setImported] = useState<{ file: string; rows: MatchRow[] } | null>(null);
  const [importing, setImporting] = useState(false);

  useEffect(() => {
    if (!open || learners) return;
    api<{ learners: Learner[]; modules_available?: boolean }>('learners/')
      .then(data => {
        setLearners(data.learners.map(l => ({ ...l, cohort: l.cohort || '', group: l.group || '', modules: l.modules || [] })));
        setModulesAvailable(data.modules_available !== false);
      })
      .catch(reason => setLoadError(reason instanceof Error ? reason.message : 'The learner list could not be loaded.'));
  }, [open, learners]);

  const picked = useMemo(() => new Set(chosen), [chosen]);
  const byEmail = useMemo(() => new Map((learners || []).map(l => [l.email, l])), [learners]);

  // The search and the "show" choice apply to every filter's counts; each filter also follows all the others.
  const searched = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (learners || []).filter(l => (show === 'all' || (show === 'chosen') === picked.has(l.email))
      && (!query || [l.name, l.email, l.phone, l.programme, l.coach, l.organisation, l.cohort, l.group, ...l.modules]
        .join(' ').toLowerCase().includes(query)));
  }, [learners, search, show, picked]);

  const matching = useMemo(() => searched.filter(l => passes(l, filters)), [searched, filters]);

  const options = useMemo(() => Object.fromEntries(FACETS.map(facet => {
    const counts = new Map<string, number>();
    for (const l of searched) {
      if (!passes(l, filters, facet.key)) continue;
      for (const value of new Set(valuesOf(l, facet))) counts.set(value, (counts.get(value) || 0) + 1);
    }
    const current = filters[facet.key];
    if (current && !counts.has(current)) counts.set(current, 0);
    const sorted = [...counts.entries()].sort(([a], [b]) => (a === NONE ? 1 : b === NONE ? -1 : a.localeCompare(b, 'en', { sensitivity: 'base' })));
    return [facet.key, sorted];
  })) as Record<FacetKey, [string, number][]>, [searched, filters]);

  const shown = matching.slice(0, SHOWN);
  const selectable = matching.filter(l => !l.blocked);
  const shownSelectable = shown.filter(l => !l.blocked);
  const blockedCount = matching.length - selectable.length;
  const matchingChosen = matching.filter(l => picked.has(l.email)).length;
  const allMatchingChosen = selectable.length > 0 && matchingChosen === selectable.length;
  const activeFilters = FACETS.filter(facet => filters[facet.key]);
  // A column a filter has fixed says the same on every row: it gives its room to the others.
  const showCoach = !filters.coach || filters.coach === NONE;
  const showProgramme = !filters.programme || filters.programme === NONE;
  const filtered = activeFilters.length > 0 || !!search.trim() || show !== 'all';
  const single = chosen.length === 1 ? byEmail.get(chosen[0]) : undefined;
  const noNumber = chosen.filter(email => !byEmail.get(email)?.phone);
  const chosenLearners = chosen.map(email => byEmail.get(email)).filter((l): l is Learner => !!l);
  const unsetMissed = missedMode ? chosen.filter(email => !missed[email]).length : 0;
  const tally = { mcm: chosen.filter(email => missed[email] === 'mcm').length, pr: chosen.filter(email => missed[email] === 'pr').length };

  /** Extra call, or a list of cancelled reviews; the latter fills an empty title and purpose with its usual wording. */
  function switchKind(on: boolean) {
    setMissedMode(on);
    if (!on) return;
    if (!title.trim()) setTitle('Rebook cancelled MCMs and PRs');
    if (!purpose.trim()) setPurpose('This learner’s monthly coaching meeting or progress review was cancelled or missed. Call them, find a new time, and send the booking email so they can rebook it with their coach.');
  }

  function setFilter(key: FacetKey, value: string) {
    setFilters(current => ({ ...current, [key]: value }));
  }

  function clearFilters() {
    setFilters(NO_FILTERS);
    setSearch('');
    setShow('all');
  }

  function choose(given: string[], on: boolean) {
    // Withdrawn, on-break and Do not call learners are listed but never chosen.
    const emails = on ? given.filter(email => !byEmail.get(email)?.blocked) : given;
    const set = new Set(emails);
    setChosen(current => on ? [...current, ...emails.filter(email => !current.includes(email))] : current.filter(email => !set.has(email)));
    setPhone('');
  }

  /** Match the file's learners on the server (it knows every learner's second email) and add the matches to the list. */
  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setImporting(true);
    setError('');
    try {
      const rows = importedLearners(await fileText(file));
      if (!rows.length) throw new Error('The file has no learners in it.');
      const result = await post<{ rows: MatchRow[] }>('requests/match/', csrf, { rows });
      const found = result.rows.flatMap(row => row.match ? [row.match.email] : []);
      choose([...new Set(found)], true);
      setImported({ file: file.name, rows: result.rows });
      if (found.length) setShow('chosen');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The file could not be imported.');
    } finally {
      setImporting(false);
    }
  }

  function close() {
    setError('');
    onClose();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await post<Result>('requests/', csrf, {
        request_key: requestKey, learner_emails: chosen, phone: single ? phone : '', due_date: due, title, purpose, form_url: formUrl.trim(),
        ...(missedMode ? { missed_reviews: Object.fromEntries(chosen.map(email => [email, missed[email] || ''])) } : {}),
        assign: assign === 'shared' || assign === 'random' ? assign : Number(assign),
      });
      const given = Object.entries(result.given).map(([who, count]) => `${who} ${count}`).join(', ');
      onCreated(result.created
        ? `${result.created} ${result.created === 1 ? 'call' : 'calls'} added to Extra Calls by Manager (${given}).`
          + (result.already ? ` ${result.already} already added.` : '')
        : 'These calls were already added.');
      setRequestKey(crypto.randomUUID());
      setChosen([]);
      setMissed({});
      setPhone('');
      setTitle('');
      setPurpose('');
      setFormUrl('');
      setImported(null);
      clearFilters();
      onClose();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The calls could not be added.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={close} title="Extra calls by manager" className="rc-dialog">
      <div className="rc">
        <section className="rc-learners" aria-label="Choose learners">
          <div className="rc-step"><span>1</span><div><h3>Choose learners</h3>
            <p>Filters work together. The number beside each choice is how many learners it leaves.</p></div></div>

          <div className="rc-search">
            <input type="search" value={search} aria-label="Search learners"
              placeholder="Search name, email, phone, programme, group or module" onChange={event => setSearch(event.target.value)} />
            <label className={`ec-button rc-import${importing || !learners ? ' disabled' : ''}`}>
              {importing ? 'Matching…' : 'Import Excel or CSV'}
              <input type="file" accept=".csv,.xlsx,.xls,.xlsm,.ods,text/csv" className="ed-sr-only" disabled={importing || !learners} onChange={importFile} />
            </label>
          </div>

          <div className="rc-filters">
            {FACETS.map(facet => {
              const unavailable = facet.key === 'module' && !modulesAvailable;
              return (
                <label key={facet.key} className={filters[facet.key] ? 'active' : ''}>
                  <span>{facet.label}</span>
                  <select value={filters[facet.key]} disabled={!learners || unavailable}
                    title={unavailable ? 'The LMS attendance register could not be read: modules are not available now.' : undefined}
                    onChange={event => setFilter(facet.key, event.target.value)}>
                    <option value="">{unavailable ? 'Not available' : facet.all}</option>
                    {options[facet.key].map(([value, count]) => (
                      <option key={value} value={value}>{label(value)} ({count})</option>
                    ))}
                  </select>
                </label>
              );
            })}
          </div>

          {filtered && (
            <div className="rc-chips" aria-label="Filters in use">
              {search.trim() && <Chip name="Search" value={search.trim()} onRemove={() => setSearch('')} />}
              {activeFilters.map(facet => <Chip key={facet.key} name={facet.label} value={label(filters[facet.key])} onRemove={() => setFilter(facet.key, '')} />)}
              <button type="button" className="rc-link" onClick={clearFilters}>Clear filters</button>
            </div>
          )}

          {imported && <ImportReport file={imported.file} rows={imported.rows} onDismiss={() => setImported(null)} />}
          {loadError && <p className="ec-alert" role="alert">{loadError}</p>}

          <div className="rc-bar">
            <p role="status">{learners
              ? <><strong>{matching.length}</strong> {matching.length === 1 ? 'learner' : 'learners'}
                {matchingChosen > 0 && <span>, {matchingChosen} chosen</span>}
                {blockedCount > 0 && <span>, {blockedCount} cannot be called</span>}
                {matching.length > SHOWN && <span>. The first {SHOWN} are listed: filter to see the rest.</span>}</>
              : 'Loading learners…'}</p>
            <div className="rc-show" role="group" aria-label="Show">
              {([['all', 'Everyone'], ['chosen', `Chosen (${chosen.length})`], ['unchosen', 'Not chosen']] as [Show, string][]).map(([value, text]) => (
                <button key={value} type="button" aria-pressed={show === value} onClick={() => setShow(value)}>{text}</button>
              ))}
            </div>
            <div className="rc-bar-actions">
              {!allMatchingChosen && selectable.length > 0 && (
                <button type="button" onClick={() => choose(selectable.map(l => l.email), true)}>
                  Choose {selectable.length === 1 ? 'this learner' : `all ${selectable.length}`}
                </button>
              )}
              {matchingChosen > 0 && (
                <button type="button" onClick={() => choose(matching.map(l => l.email), false)}>
                  Remove {matchingChosen === 1 ? '1' : `these ${matchingChosen}`}
                </button>
              )}
            </div>
          </div>

          <div className="rc-table">
            <table>
              <colgroup><col className="rc-col-check" /><col className="rc-col-learner" />{showCoach && <col className="rc-col-coach" />}
                {showProgramme && <col className="rc-col-programme" />}<col className="rc-col-cohort" /><col className="rc-col-module" /><col className="rc-col-phone" /></colgroup>
              <thead>
                <tr>
                  <th scope="col">
                    <input type="checkbox" aria-label="Choose every learner shown" checked={shownSelectable.length > 0 && shownSelectable.every(l => picked.has(l.email))}
                      disabled={!shownSelectable.length} onChange={event => choose(shownSelectable.map(l => l.email), event.target.checked)} />
                  </th>
                  <th scope="col">Learner</th>{showCoach && <th scope="col">Coach</th>}{showProgramme && <th scope="col">Programme</th>}
                  <th scope="col">Cohort and group</th><th scope="col">Modules</th><th scope="col">Phone</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(l => {
                  const on = picked.has(l.email);
                  const why = l.blocked ? [l.blocked_label, l.blocked_note].filter(Boolean).join(': ') : '';
                  return (
                    <tr key={l.email} className={l.blocked ? 'blocked' : on ? 'chosen' : ''} aria-disabled={!!l.blocked || undefined} onClick={event => {
                      if (!l.blocked && !(event.target instanceof HTMLInputElement)) choose([l.email], !on);
                    }}>
                      <td><input type="checkbox" aria-label={l.blocked ? `${l.name || l.email} cannot be called: ${why}` : `Choose ${l.name || l.email}`}
                        checked={on} disabled={!!l.blocked} onChange={event => choose([l.email], event.target.checked)} /></td>
                      <td title={[l.name, l.email, l.organisation, why].filter(Boolean).join('\n')}>
                        <span className="rc-line rc-name">{l.name || l.email}
                          {l.blocked && <span className={`rc-flag ${l.blocked}`}>{l.blocked_label}</span>}</span>
                        <span className="rc-line rc-sub">{l.blocked_note || l.email}</span></td>
                      {showCoach && <td title={l.coach}><Line value={l.coach} /></td>}
                      {showProgramme && <td title={l.programme}><Line value={l.programme} /></td>}
                      <td title={[l.cohort, l.group].filter(Boolean).join('\n')}>
                        <Line value={l.cohort} />{l.group && <span className="rc-line rc-sub">{l.group}</span>}</td>
                      <td title={l.modules.join('\n')}>{l.modules.length
                        ? <div className="rc-tags"><span className="rc-tag">{l.modules[0]}</span>
                          {l.modules.length > 1 && <span className="rc-tag more">+{l.modules.length - 1}</span>}</div>
                        : <span className="rc-line rc-none">None</span>}</td>
                      <td>{l.phone ? <span className="rc-phone">{l.phone}</span> : <span className="rc-tag warn">No number</span>}</td>
                    </tr>
                  );
                })}
                {learners && !shown.length && <tr><td colSpan={5 + Number(showCoach) + Number(showProgramme)} className="rc-empty">No learner matches these filters. Remove one to see more.</td></tr>}
                {!learners && !loadError && <tr><td colSpan={5 + Number(showCoach) + Number(showProgramme)} className="rc-empty">Loading learners…</td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <form className="rc-details" onSubmit={submit} aria-label="Call details">
          <div className="rc-step"><span>2</span><div><h3>The calls</h3><p>Who makes them, by when and what to cover.</p></div></div>
          <div className="rc-details-body">
            <div className="rc-kind" role="radiogroup" aria-label="What the calls are for">
              {([[false, 'Extra call', 'A call for anything you describe below.'],
                [true, 'Cancelled MCMs and PRs', 'Rebook a missed review: pick MCM or PR for each learner.']] as [boolean, string, string][]).map(([value, name, hint]) => (
                <button key={name} type="button" role="radio" aria-checked={missedMode === value}
                  className={`rc-kind-option${missedMode === value ? ' on' : ''}`} onClick={() => switchKind(value)}>
                  <span className="rc-kind-dot" aria-hidden="true" />
                  <span><strong>{name}</strong><small>{hint}</small></span>
                </button>
              ))}
            </div>
            <div className={`rc-chosen${chosen.length > LIMIT || noNumber.length ? ' warn' : ''}`}>
              <div className="rc-chosen-head">
                <p className="rc-count"><strong>{chosen.length}</strong> {chosen.length === 1 ? 'learner' : 'learners'} chosen</p>
                {chosen.length > 0 && <button type="button" className="rc-link" onClick={() => { setChosen([]); setPhone(''); }}>Clear</button>}
              </div>
              {missedMode && chosen.length > 0 && (
                <div className="rc-tally" aria-label={`${tally.mcm} MCM, ${tally.pr} PR, ${unsetMissed} still to set`}>
                  <div className="rc-tally-bar" aria-hidden="true">
                    <span className="mcm" style={{ flexGrow: tally.mcm }} />
                    <span className="pr" style={{ flexGrow: tally.pr }} />
                    <span className="unset" style={{ flexGrow: unsetMissed }} />
                  </div>
                  <p>
                    <span className="mcm"><b>{tally.mcm}</b> MCM</span>
                    <span className="pr"><b>{tally.pr}</b> PR</span>
                    {unsetMissed > 0 && <span className="unset"><b>{unsetMissed}</b> to set</span>}
                  </p>
                </div>
              )}
              {chosen.length === 0 && <p className="ec-muted">Tick learners in the list, choose a filtered group at once, or import a file.</p>}
              {missedMode && chosen.length > 0 && (
                <div className="rc-missed">
                  <div className="rc-missed-head">
                    <span>Each learner missed</span>
                    <span className="rc-missed-all">Set all to
                      <button type="button" className="mcm" onClick={() => setMissed(Object.fromEntries(chosen.map(email => [email, 'mcm'])))}>MCM</button>
                      <button type="button" className="pr" onClick={() => setMissed(Object.fromEntries(chosen.map(email => [email, 'pr'])))}>PR</button>
                    </span>
                  </div>
                  <ul>
                    {chosenLearners.map(l => (
                      <li key={l.email} className={missed[l.email] ? '' : 'unset'}>
                        <span className="rc-missed-name" title={l.email}>
                          <strong>{l.name || l.email}</strong>
                          <small>{l.coach ? `Coach: ${l.coach}` : 'No coach on record'}</small>
                        </span>
                        <span className="rc-missed-pick" role="group" aria-label={`Missed review for ${l.name || l.email}`}>
                          {(['mcm', 'pr'] as const).map(kind => (
                            <button key={kind} type="button" className={kind} aria-pressed={missed[l.email] === kind}
                              onClick={() => setMissed({ ...missed, [l.email]: kind })}>{kind === 'mcm' ? 'MCM' : 'PR'}</button>
                          ))}
                        </span>
                        <button type="button" className="rc-missed-remove" aria-label={`Remove ${l.name || l.email}`} title="Remove" onClick={() => choose([l.email], false)}>
                          <svg viewBox="0 0 12 12" width="9" height="9" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
                        </button>
                      </li>
                    ))}
                  </ul>
                  {unsetMissed > 0 && <p className="rc-missed-warn">Pick MCM or PR for {plural(unsetMissed, 'learner')}.</p>}
                </div>
              )}
              {chosen.length > 0 && !missedMode && (
                <ul>
                  {chosenLearners.map(l => (
                    <li key={l.email} className={l.phone ? '' : 'no-number'}>
                      <span title={l.email}>{l.name || l.email}</span>
                      <button type="button" aria-label={`Remove ${l.name || l.email}`} title="Remove" onClick={() => choose([l.email], false)}>
                        <svg viewBox="0 0 12 12" width="9" height="9" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {chosen.length > LIMIT && <p className="danger">Choose at most {LIMIT} learners at a time.</p>}
              {noNumber.length > 0 && !single && (
                <p className="danger">{plural(noNumber.length, 'learner has', 'learners have')} no phone number.{' '}
                  <button type="button" className="rc-link" onClick={() => choose(noNumber, false)}>Remove {noNumber.length === 1 ? 'them' : `these ${noNumber.length}`}</button></p>
              )}
            </div>

            {error && <p className="ec-alert" role="alert">{error}</p>}

            <label>Who makes the calls
              <select name="assign" value={assign} onChange={event => setAssign(event.target.value)}>
                <option value="shared">Each learner’s own specialist</option>
                <option value="random">Random, shared evenly between specialists</option>
                <optgroup label="One specialist">
                  {agents.map(agent => <option key={agent.id} value={agent.id}>{agent.display_name}</option>)}
                </optgroup>
              </select>
              <small>{assign === 'shared' ? 'Each call joins Extra Calls by Manager on the desk of the specialist who looks after the learner, or the shared queue.'
                : assign === 'random' ? 'Each call goes to one specialist picked at random, evenly shared. Specialists marked absent and employer specialists are left out.'
                  : 'Every call goes to this specialist only, whoever looks after the learner.'}</small>
            </label>
            <label>Due date
              <input name="due_date" type="date" required min={today} value={due} onChange={event => setDue(event.target.value)} />
            </label>
            {single && (
              <label>Phone to call {single.name ? `${single.name} on` : ''}
                <input name="phone" type="tel" placeholder={single.phone || '+44…'} maxLength={40} value={phone} onChange={event => setPhone(event.target.value)} />
              </label>
            )}
            <label>Call title
              <input name="title" required minLength={3} maxLength={180} placeholder="A supportive check-in" value={title} onChange={event => setTitle(event.target.value)} />
            </label>
            <label>Purpose and suggested approach
              <textarea name="purpose" required minLength={10} maxLength={4000} placeholder="Explain the context, what to ask and the intended outcome." value={purpose} onChange={event => setPurpose(event.target.value)} />
            </label>
            <label>Form link (optional)
              <input name="form_url" type="url" pattern="https://.*" maxLength={1000} placeholder="https://forms.zohopublic.eu/…" value={formUrl} onChange={event => setFormUrl(event.target.value)} />
              <small>Each call shows an Open form button. The specialist fills it in on the call and ticks it as saved to close the call.</small>
            </label>
          </div>
          <div className="rc-submit">
            <button className="primary" type="submit" disabled={busy || !chosen.length || chosen.length > LIMIT || unsetMissed > 0}>
              {busy ? 'Adding…' : !chosen.length ? 'Choose learners first' : `Add ${plural(chosen.length, 'call')}`}
            </button>
            <small>A call closes when it is resolved. You can follow the list on the Extra calls page.</small>
          </div>
        </form>
      </div>
    </Dialog>
  );
}

/** One line of a table cell, cut short when too long (the cell's title shows it all). */
function Line({ value }: { value: string }) {
  return value ? <span className="rc-line">{value}</span> : <span className="rc-line rc-none">Not recorded</span>;
}

function Chip({ name, value, onRemove }: { name: string; value: string; onRemove: () => void }) {
  return (
    <span className="rc-chip"><span>{name}</span><strong title={value}>{value}</strong>
      <button type="button" aria-label={`Remove the ${name.toLowerCase()} filter`} title="Remove" onClick={onRemove}>
        <svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
      </button>
    </span>
  );
}

/** What the import found: how many learners it matched, the ones matched by name only (to check), and those it could not. */
function ImportReport({ file, rows, onDismiss }: { file: string; rows: MatchRow[]; onDismiss: () => void }) {
  const matched = rows.filter(row => row.match);
  const byName = matched.filter(row => row.how === 'name');
  const missed = rows.filter(row => !row.match);
  const noNumber = matched.filter(row => !row.match?.phone);
  return (
    <div className={`ec-alert rc-import-report${missed.length ? '' : ' ec-success'}`} role="status">
      <p><strong>{file}:</strong> {matched.length} of {rows.length} matched and added to the list.
        {noNumber.length > 0 && ` ${noNumber.length} of them ${noNumber.length === 1 ? 'has' : 'have'} no phone number.`}</p>
      {byName.length > 0 && (
        <details>
          <summary>{byName.length} matched by name only: check them</summary>
          <ul>{byName.map((row, index) => <li key={index}>{row.name}{row.email ? ` (${row.email})` : ''} → {row.match?.name}, {row.match?.email}</li>)}</ul>
        </details>
      )}
      {missed.length > 0 && (
        <details open>
          <summary>{missed.length} not matched</summary>
          <ul>{missed.map((row, index) => <li key={index}>{row.name || 'No name'}{row.email ? ` (${row.email})` : ''}: {row.problem}</li>)}</ul>
        </details>
      )}
      <button type="button" onClick={onDismiss}>Dismiss</button>
    </div>
  );
}
