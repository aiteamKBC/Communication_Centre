# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: desk-today.spec.ts >> Today shows your line, who rang with their voicemail, the next call and your lists
- Location: tests\ui\desk-today.spec.ts:86:1

# Error details

```
Test timeout of 45000ms exceeded.
```

```
Error: locator.click: Test timeout of 45000ms exceeded.
Call log:
  - waiting for locator('dialog.ed-case-dialog').getByRole('button', { name: 'Close full case', exact: true })

```

# Test source

```ts
  12  |     attempts: 2, next_followup_at: null, due_at: '2026-10-20T12:00:00Z',
  13  |     sla_breached: false, sla_days_overdue: 0, learner_days_overdue: 0, misses: 1,
  14  |     booking_at: null, ai_summary: '', ai_confidence: null, resolution_option: '', resolved_at: null,
  15  |     resolved_by: '', archived: false, escalated: false, created_at: '2026-10-01T12:00:00Z',
  16  |     purpose: '', requested_by: '', helpdesk: null, promised_at: null, promise_missed: false,
  17  |     promises: { catch_up_session: 7 }, specialist_closes: false, missed_call: false,
  18  |     bookable: [], booking_email: false, booking_links: {}, allocated_agent_id: null, followup_agent_id: null, ...fields,
  19  |   };
  20  | }
  21  | const cases = [
  22  |   ...Array.from({ length: 7 }, (_, i) => ticket(i + 1)),
  23  |   ...Array.from({ length: 5 }, (_, i) => ticket(i + 20, { source_type: 'pr', issue_name: 'Progress review', promises: { book_pr: null } })),
  24  |   ...Array.from({ length: 3 }, (_, i) => ticket(i + 40, { source_type: 'learner_satisfaction', issue_name: 'Satisfaction', promises: {} })),
  25  |   ticket(50, { source_type: 'manual', purpose: 'Check in about the new job', promises: {} }),
  26  |   ticket(51, { followup_agent_id: 1, next_followup_at: '2026-10-19T08:00:00Z' }),
  27  | ];
  28  | const daily = Array.from({ length: 14 }, (_, i) => ({ day: `2026-10-${String(i + 1).padStart(2, '0')}`, attempts: i % 7 > 4 ? 0 : 10 + i, connected: i % 7 > 4 ? 0 : 6 + (i % 4), seconds: i % 7 > 4 ? 0 : 6000 + i * 400 }));
  29  | 
  30  | async function open(page: Page, section: string, width = 1440) {
  31  |   const asked: URL[] = [];
  32  |   const errors: string[] = [];
  33  |   page.on('pageerror', error => errors.push(error.message));
  34  |   await page.setViewportSize({ width, height: 1100 });
  35  |   await page.addInitScript(() => {
  36  |     localStorage.setItem('kbc-auth-user', JSON.stringify({ id: 1, email: 'alice@example.org', username: 'alice', displayName: 'Alice', groups: [], access: {}, loggedInAt: new Date().toISOString() }));
  37  |   });
  38  |   await page.routeWebSocket('**', socket => {
  39  |     if (['127.0.0.1', 'localhost'].includes(new URL(socket.url()).hostname)) socket.connectToServer();
  40  |     else socket.close();
  41  |   });
  42  |   await page.route('**/*', route => {
  43  |     const url = new URL(route.request().url());
  44  |     if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort();
  45  |     if (!url.pathname.startsWith('/api/')) return route.continue();
  46  |     asked.push(url);
  47  |     const json = (body: unknown) => route.fulfill({ json: body });
  48  |     if (route.request().method() !== 'GET') return route.abort();
  49  |     if (url.pathname === '/api/callcentre/config/') return json({ csrf_token: 't', agent_id: 1, agents: [], sources: [], cycle: null });
  50  |     const detail = url.pathname.match(/^\/api\/callcentre\/tickets\/(\d+)\/$/);
  51  |     if (detail) {
  52  |       const selected = cases.find(c => c.id === Number(detail[1]))!;
  53  |       return json({ ticket: { ...selected, source_data: {}, priority_why: '' }, issues: [selected], calls: [], events: [], emails: [],
  54  |         has_more_events: false, held_feedback: null });
  55  |     }
  56  |     if (url.pathname === '/api/callcentre/scorecard/') return json({ week: '2026-10-19', cards: [] });
  57  |     if (url.pathname === '/api/callcentre/my-history/') return route.fulfill({ status: 404, json: { error: 'Not in this test.' } });
  58  |     if (url.pathname === '/api/callcentre/live/') return json({ enabled: true, calls: [], presence: { agents: { 1: { status: 'available', label: 'Available', at: '', source: 'webhook' } }, error: '' } });
  59  |     if (url.pathname === '/api/callcentre/inbound/') return json({ summary: { open: 2, received: 3, done: 1, median_minutes: 40, within_hour: 1, days: 90 }, items: [
  60  |       { id: 1, caller_number: '+447700900101', caller_name: 'Ann Smith', caller_email: 'ann@example.org', caller_role: 'learner', line: '+441234', received_at: new Date(Date.now() - 3600e3).toISOString(), result: 'voicemail', agent: 'Alice', status: 'open', done_how: '', done_by: '', done_at: null, note: '', waited_minutes: 62, case_id: 1, voicemail_id: 9, voicemail: { duration_seconds: 24, transcript_status: 'done', transcript: 'Hi, it’s Ann, I missed Tuesday’s lecture because of a work deadline, could someone call me back about a catch-up session? Thanks.' } },
  61  |       { id: 2, caller_number: '+447700900102', caller_name: 'Mo Patel', caller_email: '', caller_role: 'learner', line: '+441234', received_at: new Date(Date.now() - 26 * 3600e3).toISOString(), result: 'no_answer', agent: 'Alice', status: 'open', done_how: '', done_by: '', done_at: null, note: '', waited_minutes: 1560, case_id: 2, voicemail_id: null, voicemail: null },
  62  |     ] });
  63  |     if (url.pathname === '/api/callcentre/overview/') {
  64  |       const overview: Overview = {
  65  |         today: '2026-10-20', next_workday: '2026-10-21', holidays: [], month: '2026-10', generated_at: new Date().toISOString(),
  66  |         access: { role: 'operator', agent_id: 1, is_superuser: false, display_name: 'Alice Morgan', email: 'alice@example.org' },
  67  |         agents: [{ id: 1, display_name: 'Alice Morgan', zoom_account: 'student', zoom_phone_number: '', target_seconds: 10800,
  68  |           today: { attempts: 14, connected: 8, seconds: 9240 },
  69  |           month: { attempts: 150, connected: 90, seconds: 80000, resolved: 31, pending: 12, sla_breaches: 0, unique_learners: 70, emails: 4, daily },
  70  |           sync: { last_success_at: null, error: '', recordings_error: '' } }],
  71  |         cases, cases_truncated: false, resolutions: { agent: 0, ai: 0, system: 0 }, unclaimed_breaches: 0,
  72  |         sources: [], cycle: { last_success_at: new Date().toISOString(), details: {} },
  73  |         connections: { calling: true, email_mode: 'dry_run', ai: false },
  74  |         call_reviews: { agents: { 1: { excellent: 5, good: 9, bad: 1, not_rated: 0 } }, flags: [] },
  75  |       } as unknown as Overview;
  76  |       return json(overview);
  77  |     }
  78  |     return json({});
  79  |   });
  80  |   await page.goto(`/dashboard/call-centre?view=operator${section ? `&section=${section}` : ''}`);
  81  |   await expect(page.locator('.ed-head h1'), `Browser errors: ${errors.join('; ')}`).toBeVisible();
  82  |   return { asked, errors };
  83  | }
  84  | 
  85  | 
  86  | test('Today shows your line, who rang with their voicemail, the next call and your lists', async ({ page }) => {
  87  |   const { asked, errors } = await open(page, '');
  88  |   await expect(page.getByRole('heading', { name: 'Today', level: 1 })).toBeVisible();
  89  |   await expect(page.getByText('Workspace:')).toHaveCount(0);
  90  |   const nav = page.getByRole('navigation');
  91  |   for (const item of ['Today', 'My lists (17)', 'Missed calls (2)', 'My calls', 'How I’m doing', 'Booking links', 'Zoom Phone']) {
  92  |     await expect(nav.getByRole('button', { name: item, exact: true })).toBeVisible();
  93  |   }
  94  |   await expect(nav.getByRole('button')).toHaveCount(7);
  95  |   const line = page.getByRole('region', { name: 'Your line' });
  96  |   await expect(line).toContainText('Available');
  97  |   await expect(line).toContainText('2h 34m');
  98  |   await expect(line).toContainText('Points today 126 of 300');
  99  |   // Callbacks: the specialist's own (no agent_id from a specialist), both waiting, the voicemail readable and playable.
  100 |   const inbound = asked.find(url => url.pathname === '/api/callcentre/inbound/')!;
  101 |   expect(Object.fromEntries(inbound.searchParams)).toEqual({ kind: 'callback', status: 'open', days: '90' });
  102 |   const ann = page.locator('.dk-rang-card').filter({ hasText: 'Ann Smith' });
  103 |   await expect(ann).toContainText('rang 1 h ago');
  104 |   await expect(ann.locator('q')).toContainText('missed Tuesday’s lecture');
  105 |   await ann.getByRole('button', { name: /^▶ Play/ }).click();
  106 |   await expect(ann.locator('audio')).toHaveAttribute('src', '/api/callcentre/voicemails/9/audio/');
  107 |   await expect(page.locator('.dk-rang-card.long')).toContainText('Mo Patel');
  108 |   await ann.getByRole('button', { name: 'Open case to call back' }).click();
  109 |   await expect.poll(() => asked.some(url => url.pathname === '/api/callcentre/tickets/1/')).toBe(true);
  110 |   const full = page.locator('dialog.ed-case-dialog');
  111 |   await expect(full.getByRole('heading', { name: 'Mo Patel 1', exact: true })).toBeVisible();
> 112 |   await full.getByRole('button', { name: 'Close full case', exact: true }).click();
      |                                                                            ^ Error: locator.click: Test timeout of 45000ms exceeded.
  113 |   await expect(full).toBeHidden();
  114 |   // Call next: the person first, the order and filters behind one line.
  115 |   await expect(page.locator('.ed-next-name')).toBeVisible();
  116 |   await expect(page.getByLabel('Ticket order', { exact: true })).toBeHidden();
  117 |   await page.getByText('Filter and order', { exact: true }).click();
  118 |   await expect(page.getByLabel('Ticket order', { exact: true })).toBeVisible();
  119 |   // A list tile opens My lists on that list.
  120 |   await expect(page.getByRole('button', { name: 'Next Day: 0 people', exact: true })).toBeVisible();
  121 |   await page.getByRole('button', { name: 'Due: 5 people', exact: true }).click();
  122 |   await expect(page).toHaveURL(/section=due/);
  123 |   await expect(page.getByRole('heading', { name: 'My lists', level: 1 })).toBeVisible();
  124 |   await expect(page.getByRole('tab', { name: 'Due (5)', exact: true })).toHaveAttribute('aria-selected', 'true');
  125 |   await expect(nav.getByRole('button', { name: 'My lists (17)', exact: true })).toHaveAttribute('aria-current', 'page');
  126 |   await page.getByRole('tab', { name: 'Follow-ups (1)', exact: true }).click();
  127 |   await expect(page.locator('.ed-person')).toHaveCount(1);
  128 |   expect(errors).toEqual([]);
  129 | });
  130 | 
  131 | test('How I’m doing holds the week, the month, call reviews and achievements as tabs', async ({ page }) => {
  132 |   await open(page, 'doing');
  133 |   await expect(page.getByRole('heading', { name: 'How I’m doing', level: 1 })).toBeVisible();
  134 |   const tabs = page.getByRole('tablist', { name: 'How you are doing' }).getByRole('tab');
  135 |   await expect(tabs).toHaveText(['This week', 'This month', 'Call reviews', 'Achievements']);
  136 |   await expect(tabs.first()).toHaveAttribute('aria-selected', 'true');
  137 |   await page.getByRole('tab', { name: 'This month', exact: true }).click();
  138 |   await expect(page.getByRole('heading', { name: 'Your month in calls' })).toBeVisible();
  139 |   await expect(page.locator('.dd-figure').first()).toContainText('150');
  140 |   await expect(page.getByRole('button', { name: 'Download my report', exact: true })).toBeVisible();
  141 |   await page.getByRole('tab', { name: 'Achievements', exact: true }).click();
  142 |   await expect(page.getByRole('heading', { name: 'Today’s badges' })).toBeVisible();
  143 | });
  144 | 
  145 | for (const [old, tab, page_] of [['next', '', 'Today'], ['reports', 'This month', 'How I’m doing'], ['progress', 'Achievements', 'How I’m doing'],
  146 |   ['week', 'This week', 'How I’m doing'], ['missed', 'Missed (8)', 'My lists']] as const) {
  147 |   test(`an old desk link (${old}) opens its new place`, async ({ page }) => {
  148 |     await open(page, old);
  149 |     await expect(page.getByRole('heading', { name: page_, level: 1 })).toBeVisible();
  150 |     if (tab) await expect(page.getByRole('tab', { name: tab, exact: true })).toHaveAttribute('aria-selected', 'true');
  151 |   });
  152 | }
  153 | 
  154 | test('on a phone the desk keeps to the screen width', async ({ page }) => {
  155 |   await open(page, '', 390);
  156 |   await expect(page.locator('.dk-rang-card')).toHaveCount(2);
  157 |   expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  158 | });
  159 | 
```