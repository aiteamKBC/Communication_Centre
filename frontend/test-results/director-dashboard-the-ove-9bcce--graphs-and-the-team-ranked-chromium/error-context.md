# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: director-dashboard.spec.ts >> the overview shows the board live, what needs the director, the month in graphs and the team ranked
- Location: tests\ui\director-dashboard.spec.ts:104:1

# Error details

```
Error: expect(locator).toHaveCSS(expected) failed

Locator:  getByRole('region', { name: 'The board today' }).getByRole('listitem').filter({ hasText: 'Alice Brown' })
Expected: "rgb(56, 36, 73)"
Received: "rgb(244, 240, 248)"
Timeout:  10000ms

Call log:
  - Expect "toHaveCSS" with timeout 10000ms
  - waiting for getByRole('region', { name: 'The board today' }).getByRole('listitem').filter({ hasText: 'Alice Brown' })
    22 × locator resolved to <li class="dd-line talking">…</li>
       - unexpected value "rgb(244, 240, 248)"

```

```yaml
- listitem:
  - 'button "Alice Brown: open their page"'
```

# Test source

```ts
  11  | const AGENTS = people.map(([id, name, scale]) => {
  12  |   const days = daily(scale);
  13  |   const sum = (key: 'attempts' | 'connected' | 'seconds') => days.reduce((total, day) => total + day[key], 0);
  14  |   return {
  15  |     id, display_name: name, zoom_account: 'office', zoom_phone_number: `+44162295890${id}`, target_seconds: 10800,
  16  |     today: { attempts: Math.round(20 * scale), connected: Math.round(11 * scale), seconds: Math.round(9000 * scale) },
  17  |     month: { attempts: sum('attempts'), connected: sum('connected'), seconds: sum('seconds'), resolved: Math.round(30 * scale), pending: 4,
  18  |       sla_breaches: id === 3 ? 2 : 0, unique_learners: Math.round(60 * scale), emails: 3, daily: days },
  19  |     sync: { last_success_at: '2026-10-20T11:55:00Z', error: '', recordings_error: '' },
  20  |   };
  21  | });
  22  | const kinds = ['attendance', 'pr', 'mcm', 'epa', 'learner_satisfaction', 'otj', 'evidence'];
  23  | const CASES = Array.from({ length: 46 }, (_, index) => ({
  24  |   id: index + 1, source_type: kinds[index % kinds.length], learner_name: `Learner ${index + 1}`, learner_email: `l${index + 1}@example.org`,
  25  |   issue_name: '', status: index % 9 === 0 ? 'ai_suggested_close' : index % 6 === 0 ? 'pending_learner' : 'open',
  26  |   sla_breached: index % 8 === 0, missed_call: index % 5 === 0, promise_missed: index % 13 === 0,
  27  |   allocated_agent_id: index % 10 === 0 ? null : (index % 4) + 1, next_followup_at: null, promised_at: null, booking_at: null,
  28  |   ai_summary: 'Learner confirmed attendance is back on track.', ai_confidence: 0.82, resolution_option: '',
  29  |   due_at: '2026-10-19T10:00:00Z', claimed_agent_id: null, attempts: 1,
  30  | }));
  31  | // With an employer specialist, unallocated employer calls are theirs, and a learner with two unallocated cases is one learner.
  32  | const extra = { status: 'open', sla_breached: false, missed_call: false, promise_missed: false, allocated_agent_id: null, next_followup_at: null,
  33  |   promised_at: null, booking_at: null, ai_summary: '', ai_confidence: null, resolution_option: '', due_at: '2026-10-21T10:00:00Z',
  34  |   claimed_agent_id: null, attempts: 0, issue_name: '' };
  35  | CASES.push({ ...extra, id: 90, source_type: 'employer_feedback', learner_name: 'Boss', learner_email: 'boss@acme.example' },
  36  |   { ...extra, id: 91, source_type: 'pr', learner_name: 'Learner 1', learner_email: 'l1@example.org' });
  37  | const OVERVIEW = {
  38  |   today: '2026-10-20', next_workday: '2026-10-21', holidays: [], month: '2026-10', generated_at: '2026-10-20T12:00:00Z',
  39  |   access: { role: 'director', agent_id: null, is_superuser: true, display_name: 'Director', email: 'director@example.org' },
  40  |   agents: AGENTS, cases: CASES, employer_specialists: [2], cases_truncated: false, resolutions: { agent: 70, ai: 9, system: 14 }, unclaimed_breaches: 1,
  41  |   sources: [], cycle: { last_success_at: new Date().toISOString() }, connections: { calling: true, email_mode: 'dry_run', ai: true },
  42  |   call_reviews: {
  43  |     agents: { 1: { excellent: 9, good: 14, bad: 1, not_rated: 0 }, 2: { excellent: 4, good: 12, bad: 3, not_rated: 0 }, 3: { excellent: 2, good: 6, bad: 0, not_rated: 0 } },
  44  |     flags: [{ recording_id: 5, started_at: '2026-10-17T10:00:00Z', agent_id: 2, agent_name: 'Tina Shah', rating: 'bad',
  45  |       went_wrong: ['Did not confirm the catch-up date.'], needs_change: ['Agree a date before ending the call.'], summary: '', analysed_at: '2026-10-17T11:00:00Z' }],
  46  |   },
  47  | };
  48  | 
  49  | async function open(page: Page, path = '/dashboard/call-centre') {
  50  |   await page.addInitScript(() => {
  51  |     if (window.top !== window) return;
  52  |     localStorage.setItem('kbc-auth-user', JSON.stringify({
  53  |       id: 1, email: 'director@example.org', username: 'director', displayName: 'Director', groups: [], access: {}, loggedInAt: new Date().toISOString(),
  54  |     }));
  55  |   });
  56  |   await page.routeWebSocket('**', socket => {
  57  |     if (['127.0.0.1', 'localhost'].includes(new URL(socket.url()).hostname)) socket.connectToServer();
  58  |     else socket.close();
  59  |   });
  60  |   const asked: URL[] = [];
  61  |   await page.route('**/*', route => {
  62  |     const url = new URL(route.request().url());
  63  |     if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort();
  64  |     if (!url.pathname.startsWith('/api/')) return route.continue();
  65  |     asked.push(url);
  66  |     const json = (body: unknown) => route.fulfill({ json: body });
  67  |     const at = (seconds: number) => new Date(Date.now() - seconds * 1000).toISOString();
  68  |     switch (url.pathname) {
  69  |       case '/api/callcentre/config/':
  70  |         return json({ csrf_token: 'test', agent_id: null, is_manager: true, is_superuser: true, email_mode: 'dry_run', ai_enabled: true, agents: [], sources: [], cycle: null });
  71  |       case '/api/callcentre/overview/': return json(OVERVIEW);
  72  |       case '/api/callcentre/live/':
  73  |         return json({ enabled: true, calls: [
  74  |           { call_id: 'a', agent_id: 1, agent: 'Alice Brown', direction: 'outbound', state: 'talking', line: '+441622958901', number: '+447700900001',
  75  |             name: 'Ann Smith', role: 'learner', email: 'ann@example.org', case_id: 7, started_at: at(260), connected_at: at(245) },
  76  |           { call_id: 'b', agent_id: 2, agent: 'Tina Shah', direction: 'inbound', state: 'ringing', line: '+441622958902', number: '+447700900002',
  77  |             name: 'Ben Ray', role: 'line_manager', email: 'ben@example.org', case_id: null, started_at: at(8) },
  78  |         ], presence: { error: '', agents: {
  79  |           1: { status: 'on_phone_call', label: 'On a call', at: at(245), source: 'webhook' }, 2: { status: 'available', label: 'Available', at: at(900), source: 'webhook' },
  80  |           3: { status: 'available', label: 'Available', at: at(300), source: 'zoom' }, 4: { status: 'away', label: 'Away', at: at(1200), source: 'zoom' } } } });
  81  |       case '/api/callcentre/inbound/':
  82  |         return json({ items: [], summary: { open: 3, received: 6, done: 3, median_minutes: 40, within_hour: 2, days: 7 } });
  83  |       case '/api/callcentre/zoom-changes/':
  84  |         return json({ checked_at: '2026-10-20T11:00:00Z', changes: [{ number: '+441622958903', account: 'Accountant', what: 'automatic recording turned off', serious: true, at: '2026-10-20T10:00:00Z' }] });
  85  |       case '/api/callcentre/missing-recordings/': return json({ calls: [] });
  86  |       case '/api/callcentre/scorecard/':
  87  |         return json({ week: '2026-10-19', cards: AGENTS.map(agent => ({
  88  |           agent: { id: agent.id, name: agent.display_name }, calls: 40, answered: 22, not_answered: 18, reach_rate: 55, learners_reached: 19,
  89  |           talk_seconds: 9000, talk_out_seconds: 8400, incoming_answered: 2, talk_in_seconds: 600, target_seconds: 54000, working_days: 2,
  90  |           short_answered: 0, wrap_up_median_seconds: 95, forms_saved: 20, forms_missing: 0, closed: 6,
  91  |           callbacks: { received: 4, done: 3, open: 1, median_minutes: 35 }, recordings_missing: 0, reviews: { excellent: 4, good: 10, bad: 1 } })) });
  92  |       case '/api/callcentre/call-log/':
  93  |         return json({ calls: [], total: 0, page: 1, page_size: 25, has_next: false, summary: { calls: 0, answered: 0, not_matched: 0, closed: 0, booked: 0, feedback: 0 } });
  94  |       case '/api/auth/access/': return json({ id: 1, email: 'director@example.org', access: {}, groups: [] });
  95  |       default: return json({});
  96  |     }
  97  |   });
  98  |   const errors: string[] = [];
  99  |   page.on('pageerror', error => errors.push(error.message));
  100 |   await page.goto(path);
  101 |   return { asked, errors };
  102 | }
  103 | 
  104 | test('the overview shows the board live, what needs the director, the month in graphs and the team ranked', async ({ page }) => {
  105 |   await page.setViewportSize({ width: 1440, height: 1000 });
  106 |   const { errors } = await open(page);
  107 |   await expect(page.getByRole('heading', { name: 'Overview', exact: true }), errors.join('; ')).toBeVisible();
  108 |   const board = page.getByRole('region', { name: 'The board today' });
  109 |   await expect(board.getByRole('listitem').filter({ hasText: 'Alice Brown' })).toContainText(/On a call · 4:0\d · Ann Smith/);
  110 |   await expect(board.getByRole('listitem').filter({ hasText: 'Tina Shah' })).toContainText('Being rung · Ben Ray (line manager)');
> 111 |   await expect(board.getByRole('listitem').filter({ hasText: 'Alice Brown' })).toHaveCSS('background-color', 'rgb(56, 36, 73)');
      |                                                                                ^ Error: expect(locator).toHaveCSS(expected) failed
  112 |   await expect(board.getByRole('meter', { name: 'Grace Lee: talk time today' })).toBeVisible();
  113 |   await page.getByLabel(/Needs you, \d+ items?/).click();
  114 |   const needs = page.getByRole('region', { name: 'Needs you' });
  115 |   await expect(needs.getByRole('button', { name: /3 learners waiting for a call back/ })).toBeVisible();
  116 |   await expect(needs.getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })).toBeVisible();
  117 |   await expect(needs.getByRole('button', { name: /^5 learners in the shared queue/ })).toBeVisible();
  118 |   await expect(page.locator('.dd-figure').filter({ has: page.getByText('Calls made', { exact: true }) }).locator('strong')).toHaveText('860');
  119 |   await expect(page.getByRole('img', { name: /Talk time per working day/ }).locator('.recharts-bar-rectangle').first()).toBeVisible();
  120 |   await expect(page.getByRole('img', { name: /Calls made per working day/ })).toBeVisible();
  121 |   await page.screenshot({ path: test.info().outputPath('overview.png'), fullPage: true });
  122 | 
  123 |   // Director and calling desk navigation stay together in the same sidebar.
  124 |   const nav = page.getByRole('navigation').first();
  125 |   for (const name of ['Overview', 'Scorecards', 'Calls', 'Today', 'My calls', 'Zoom Phone', 'Learner allocation', 'Settings']) {
  126 |     await expect(nav.getByRole('button', { name, exact: true })).toBeVisible();
  127 |   }
  128 |   await expect(nav.getByRole('button', { name: 'Specialists', exact: true })).toHaveCount(0);
  129 |   await needs.getByRole('button', { name: /learners waiting for a call back/ }).click();
  130 |   await expect(page.getByRole('heading', { name: 'Missed calls & voicemails', level: 1 })).toBeVisible();
  131 | });
  132 | 
  133 | test('each specialist has a page: live line, lists today, month, graphs, caseload, quality, week and calls', async ({ page }) => {
  134 |   await page.setViewportSize({ width: 1440, height: 1000 });
  135 |   const { asked } = await open(page);
  136 |   await page.getByRole('region', { name: 'The team' }).getByRole('button', { name: /Tina Shah/ }).click();
  137 |   await expect(page.getByRole('heading', { name: 'Tina Shah', level: 2 })).toBeVisible();
  138 |   await expect(page.getByText('Ranked 2 of 4 by talk time this month')).toBeVisible();
  139 |   await expect(page.getByRole('region', { name: 'Now' })).toContainText('Being rung');
  140 |   await expect(page.getByRole('list', { name: "Tina's open cases by stage" })).toBeVisible();
  141 |   await expect(page.getByRole('button', { name: /Did not confirm the catch-up date/ })).toBeVisible();
  142 |   const week = page.getByRole('region', { name: 'Weekly scorecard' });
  143 |   await expect(week.getByRole('row')).toHaveCount(2);   // header + Tina only
  144 |   await expect(page.getByRole('region', { name: 'Tina’s lists' })).toBeVisible();
  145 |   await expect.poll(() => asked.some(url => url.pathname.endsWith('/call-log/') && url.searchParams.get('agent_id') === '2')).toBe(true);
  146 |   // Missed calls to call back have their own page; the specialist page no longer repeats them.
  147 |   expect(asked.some(url => url.pathname.endsWith('/inbound/') && url.searchParams.get('agent_id') === '2')).toBe(false);
  148 |   await page.screenshot({ path: test.info().outputPath('specialist.png'), fullPage: true });
  149 |   await page.getByRole('button', { name: 'Omar Patel' }).click();
  150 |   await expect(page.getByRole('heading', { name: 'Omar Patel', level: 2 })).toBeVisible();
  151 |   await page.getByRole('button', { name: '← Overview' }).click();
  152 |   await expect(page.getByRole('button', { name: /Grace Lee/ })).toBeVisible();
  153 |   await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible();
  154 | });
  155 | 
  156 | test('the old Import & export and Connections links land on Settings, which now holds both', async ({ page }) => {
  157 |   await page.setViewportSize({ width: 1280, height: 900 });
  158 |   await open(page, '/dashboard/call-centre?view=connections');
  159 |   await expect(page.getByRole('heading', { name: 'Settings', level: 1 })).toBeVisible();
  160 |   await expect(page.getByRole('navigation').first().getByRole('button', { name: 'Settings', exact: true })).toHaveAttribute('aria-current', 'page');
  161 | });
  162 | 
  163 | test('the overview works on a phone', async ({ page }) => {
  164 |   await page.setViewportSize({ width: 390, height: 844 });
  165 |   await open(page);
  166 |   await expect(page.getByRole('region', { name: 'The board today' })).toBeVisible();
  167 |   const width = await page.evaluate(() => document.documentElement.scrollWidth);
  168 |   expect(width).toBeLessThanOrEqual(390);
  169 |   await page.screenshot({ path: test.info().outputPath('overview-phone.png'), fullPage: true });
  170 | });
  171 | 
  172 | test('the director can move between the calling desk and overview without switching navigation', async ({ page }) => {
  173 |   await page.setViewportSize({ width: 1440, height: 1000 });
  174 |   await open(page);
  175 |   const nav = page.getByRole('navigation').first();
  176 |   await nav.getByRole('button', { name: 'Today', exact: true }).click();
  177 |   await expect(page.getByRole('heading', { name: 'Today', level: 1 })).toBeVisible();
  178 |   await expect(nav.getByRole('button', { name: 'Today', exact: true })).toHaveAttribute('aria-current', 'page');
  179 |   await expect(nav.getByRole('button', { name: 'Overview', exact: true })).toBeVisible();
  180 |   await nav.getByRole('button', { name: 'My calls', exact: true }).click();
  181 |   await expect(page.getByRole('heading', { name: 'My calls', level: 1 })).toBeVisible();
  182 |   await nav.getByRole('button', { name: 'Overview', exact: true }).click();
  183 |   await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible();
  184 |   await expect(nav.getByRole('button', { name: 'Today', exact: true })).toBeVisible();
  185 | });
  186 | 
  187 | for (const width of [1440, 390]) {
  188 |   test(`overview banner actions align at ${width}px`, async ({ page }) => {
  189 |     await page.setViewportSize({ width, height: 900 });
  190 |     await open(page);
  191 |     const request = await page.getByRole('button', { name: /Request a call/ }).boundingBox();
  192 |     const priorities = await page.getByLabel(/Needs you, \d+ items?/).boundingBox();
  193 |     const refresh = await page.getByRole('button', { name: 'Refresh', exact: true }).boundingBox();
  194 |     expect(request && priorities && refresh).toBeTruthy();
  195 |     expect(Math.abs((request!.y + request!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  196 |     expect(Math.abs((refresh!.y + refresh!.height / 2) - (priorities!.y + priorities!.height / 2))).toBeLessThan(2);
  197 |     expect(request!.height).toBeLessThan(55);
  198 |     const requestButton = page.getByRole('button', { name: /Request a call/ });
  199 |     await requestButton.hover();
  200 |     await expect.poll(() => requestButton.evaluate(element => {
  201 |       const wave = getComputedStyle(element, '::after');
  202 |       return Math.round(parseFloat(wave.top) / element.clientHeight * 100);
  203 |     })).toBe(-175);
  204 |     const prioritiesButton = page.getByLabel(/Needs you, \d+ items?/);
  205 |     await prioritiesButton.click();
  206 |     await expect(page.getByRole('region', { name: 'Needs you' })).toBeVisible();
  207 |     const opened = await prioritiesButton.boundingBox();
  208 |     expect(Math.abs(opened!.y - priorities!.y)).toBeLessThan(1);
  209 |     await expect(prioritiesButton).toHaveCSS('outline-style', 'none');
  210 |   });
  211 | }
```