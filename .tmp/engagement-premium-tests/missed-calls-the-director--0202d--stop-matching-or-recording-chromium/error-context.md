# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: missed-calls.spec.ts >> the director sees who is ringing now and the changes in Zoom that stop matching or recording
- Location: tests\ui\missed-calls.spec.ts:180:1

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByRole('region', { name: 'Needs you' }).getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })
Expected: visible
Timeout: 10000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 10000ms
  - waiting for getByRole('region', { name: 'Needs you' }).getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })

```

```yaml
- complementary "Engagement Centre navigation":
  - img "Kent Business College"
  - strong: Engagement Centre
  - text: Kent Business College
  - button "Close navigation" [expanded]
  - navigation:
    - paragraph: Monitor
    - button "Overview"
    - button "Coaches"
    - button "Scorecards"
    - button "Satisfaction"
    - button "Review meetings"
    - button "Review outcomes"
    - button "Emails"
    - paragraph: Calls
    - button "Calls"
    - button "Missed calls & voicemails"
    - button "Attendance edits"
    - button "Task delegation"
    - button "Calling desk"
    - paragraph: Setup
    - button "Zoom Phone"
    - button "Learner allocation"
    - button "Event allocation"
    - button "Coach booking links"
    - button "Settings"
  - text: Signed in as
  - strong: operator@example.org
- banner:
  - link "Back to dashboard":
    - /url: /dashboard
  - text: "All times: London operator@example.org"
  - button "Sign out"
- main:
  - status
  - region "Overview":
    - paragraph: Kent Business College · Engagement · Director
    - heading "Overview" [level=1]
    - paragraph: 20 Oct 2026 · Operator
    - paragraph: See your team’s live call activity, the actions that need attention, and performance across calls and events.
    - button "+ Request a call"
    - group
    - button "Refresh"
  - region "The board today":
    - heading "The board today" [level=2]
    - paragraph: 0 on a call now · live from Zoom
    - list "Key":
      - listitem: On a call
      - listitem: Ringing
      - listitem: Available
      - listitem: Away or offline
      - listitem: Learner calls
      - listitem: Event calls
    - list:
      - listitem:
        - 'button "Operator: open their page"':
          - strong: Operator
          - text: Being rung · Ann Smith 0 calls 0 answered
          - 'meter "Operator: talk time today"'
          - text: 0h 0m 0s of 3h 0m 0s
  - region "October 2026":
    - paragraph: The month in calls so far
    - heading "October 2026" [level=2]
    - text: Month
    - 'button "Month: October 2026"': October 2026
    - text: Calls made
    - strong: "0"
    - text: 0 answered Answer rate
    - strong: —
    - text: Answered of calls made Talk time
    - strong: 0h 0m 0s
    - text: Confirmed by Zoom Learners reached
    - strong: "0"
    - text: Added up per specialist Cases resolved
    - strong: "0"
    - text: 0 by AI review · 0 by evidence Cases gone late
    - strong: "0"
    - text: Passed their call date this month
    - article:
      - heading "Talk time per day" [level=3]
      - paragraph: Each colour is a specialist; the gold line is the team’s daily target.
      - paragraph: Talk time appears here as Zoom confirms the month’s calls.
    - article:
      - heading "Calls per day" [level=3]
      - paragraph: Answered, and not answered (voicemail, no answer, busy).
      - paragraph: Calls appear here as Zoom confirms them.
  - region "The team":
    - paragraph: Ranked by talk time this month
    - heading "The team" [level=2]
    - button "Weekly scorecards"
    - table:
      - rowgroup:
        - row "Specialist Today Calls Answer rate Talk time Resolved Call quality Their open cases":
          - columnheader "Specialist"
          - columnheader "Today"
          - columnheader "Calls"
          - columnheader "Answer rate"
          - columnheader "Talk time"
          - columnheader "Resolved"
          - columnheader "Call quality"
          - columnheader "Their open cases"
      - rowgroup:
        - row "1 Operator 0h 0m 0s of 3h 0m 0s 0 0 answered — 0h 0m 0s 0 No rated calls 0 0 past their date":
          - cell "1 Operator":
            - button "1 Operator"
          - cell "0h 0m 0s of 3h 0m 0s"
          - cell "0 0 answered"
          - cell "—"
          - cell "0h 0m 0s"
          - cell "0"
          - cell "No rated calls"
          - cell "0 0 past their date"
```

# Test source

```ts
  85  |       return json({ values: { enabled: false, agent_ids: [] }, revision: 0, set_up: true, not_set_up: '', open_employer_cases: 0, agents: [], history: [] });
  86  |     }
  87  |     if (url.pathname === '/api/callcentre/live/') {
  88  |       return json({ enabled: true, calls: [{ call_id: 'c1', agent_id: 1, agent: 'Operator', direction: 'inbound', state: 'ringing', line: '+441622958955',
  89  |         number: '+447700900001', name: 'Ann Smith', role: 'learner', email: 'ann@example.org', case_id: 7, started_at: new Date().toISOString() }],
  90  |         presence: { error: '', agents: { 1: { status: 'Do_Not_Disturb', label: 'Do not disturb', at: '2026-10-20T11:50:00Z', source: 'webhook' } } } });
  91  |     }
  92  |     if (url.pathname === '/api/callcentre/zoom-changes/') {
  93  |       return json({ checked_at: '2026-10-20T11:00:00Z', changes: [{ number: '+441622958955', account: 'Accountant', what: 'automatic recording turned off',
  94  |         serious: true, specialists: ['Operator'], at: '2026-10-20T10:00:00Z' }] });
  95  |     }
  96  |     if (url.pathname === '/api/auth/access/') return json({ id: 1, email: 'operator@example.org', access: {}, groups: [] });
  97  |     return json({});
  98  |   });
  99  |   const errors: string[] = [];
  100 |   page.on('pageerror', error => errors.push(error.message));
  101 |   // A director opens a dashboard page (section: its view); a specialist a section of their desk.
  102 |   await page.goto(manager ? `/dashboard/call-centre${section ? `?view=${section}` : ''}` : `/dashboard/call-centre?view=operator&section=${section}`);
  103 |   const heading = manager ? { missed: 'Missed calls to call back', scorecards: 'Weekly scorecards' }[section] || 'The board today'
  104 |     : section === 'rang' ? 'Missed calls to call back' : 'My scorecard';
  105 |   await expect(page.getByRole('heading', { name: heading, exact: true }), `Browser errors: ${errors.join('; ')}`).toBeVisible();
  106 |   return { posts, asked };
  107 | }
  108 | 
  109 | test('a specialist sees who rang and was missed, opens the case to call back, or marks it done', async ({ page }) => {
  110 |   await page.setViewportSize({ width: 1440, height: 1100 });
  111 |   const { posts } = await open(page, false, 'rang');
  112 |   const missed = page.getByRole('region', { name: 'Missed calls' });
  113 |   await expect(missed).toContainText('Ann Smith');
  114 |   await expect(missed).toContainText('Learner');
  115 |   await expect(missed).toContainText('2 h');   // 95 minutes waiting
  116 |   await expect(missed.getByRole('button', { name: 'Open case to call back' })).toBeVisible();
  117 |   await expect(missed).not.toContainText('+447911000111');
  118 |   const ann = missed.getByRole('row').filter({ hasText: 'Ann Smith' });   // call-backs first
  119 |   await expect(ann.getByRole('button', { name: 'Mark done' })).toBeDisabled();   // needs what happened
  120 |   await ann.getByLabel('What happened with Ann Smith').fill('Called her mobile instead');
  121 |   await ann.getByRole('button', { name: 'Mark done' }).click();
  122 |   await expect.poll(() => posts.at(-1)).toMatchObject({ path: '/api/callcentre/inbound/', id: 1, action: 'done', note: 'Called her mobile instead' });
  123 |   // Enquiries: unknown numbers to read (who rang, when, the voicemail), with no call button.
  124 |   await missed.getByRole('tab', { name: 'Enquiries' }).click();
  125 |   await expect(missed).toContainText('Not a number we know');
  126 |   await expect(missed.getByRole('link', { name: /^Call / })).toHaveCount(0);
  127 |   await expect(missed.getByRole('button', { name: 'Open case to call back' })).toHaveCount(0);
  128 |   await missed.screenshot({ path: test.info().outputPath('missed-calls.png') });
  129 | });
  130 | 
  131 | test('a specialist’s week, then transcript search and calls without a recording under My calls', async ({ page }) => {
  132 |   await page.setViewportSize({ width: 1440, height: 1100 });
  133 |   const { asked } = await open(page, false, 'week');
  134 |   const card = page.getByRole('region', { name: 'Weekly scorecard' });
  135 |   await expect(card).toContainText('22 answered · 55%');
  136 |   await expect(card).toContainText('3 answered under 10 s (voicemail?)');
  137 |   await expect(card).toContainText('1m 35s');
  138 |   await card.getByRole('button', { name: 'Previous week' }).click();
  139 |   await expect.poll(() => asked.filter(url => url.pathname.endsWith('/scorecard/')).length).toBeGreaterThan(1);
  140 |   await page.screenshot({ path: test.info().outputPath('my-week.png'), fullPage: true });
  141 |   // Transcript search and calls without a recording sit with the specialist's calls.
  142 |   await page.getByRole('button', { name: 'My calls', exact: true }).click();
  143 |   const search = page.getByRole('region', { name: 'Search call transcripts' });
  144 |   await search.getByLabel('Phrase').fill('gateway');
  145 |   await search.getByRole('button', { name: 'Search' }).click();
  146 |   await expect(search.locator('mark')).toHaveText('gateway');
  147 |   await expect(page.getByRole('region', { name: 'Calls without a recording' })).toContainText('2m 5s');
  148 | });
  149 | 
  150 | test('a director has missed calls, enquiries and every voicemail on their own page, and every scorecard', async ({ page }) => {
  151 |   await page.setViewportSize({ width: 1440, height: 1100 });
  152 |   const { asked } = await open(page, true, 'missed');
  153 |   await expect(page.getByRole('navigation').first().getByRole('button', { name: 'Missed calls & voicemails' })).toHaveAttribute('aria-current', 'page');
  154 |   const missed = page.getByRole('region', { name: 'Missed calls' });
  155 |   await expect(missed).toContainText('Ann Smith');
  156 |   await missed.getByRole('tab', { name: 'Enquiries' }).click();
  157 |   await expect(missed).toContainText('Not a number we know');
  158 |   await missed.getByRole('tab', { name: 'Voicemails' }).click();
  159 |   await expect.poll(() => { const last = asked.filter(url => url.pathname.endsWith('/inbound/')).at(-1); return last && `${last.searchParams.get('kind')}:${last.searchParams.get('status')}`; })
  160 |     .toBe('voicemail:all');
  161 |   await expect(missed.getByRole('heading', { name: 'Voicemails' })).toBeVisible();
  162 |   await expect(missed.getByRole('button', { name: /^Play voicemail/ }).first()).toBeVisible();
  163 |   // The Calls page no longer repeats them.
  164 |   await page.getByRole('navigation').first().getByRole('button', { name: 'Calls', exact: true }).click();
  165 |   await expect(page.getByRole('region', { name: 'Missed calls' })).toHaveCount(0);
  166 |   await page.getByRole('navigation').first().getByRole('button', { name: 'Scorecards', exact: true }).click();
  167 |   await expect(page.getByRole('region', { name: 'Weekly scorecard' })).toContainText('Operator');
  168 | });
  169 | 
  170 | test('a learner ringing in shows a banner on their specialist’s desk that opens the case or hides', async ({ page }) => {
  171 |   await page.setViewportSize({ width: 1440, height: 1100 });
  172 |   await open(page, false, 'rang');
  173 |   const banner = page.getByRole('status').filter({ hasText: 'Ann Smith is calling you' });
  174 |   await expect(banner).toBeVisible();
  175 |   await expect(banner.getByRole('button', { name: 'Open their case' })).toBeVisible();
  176 |   await banner.getByRole('button', { name: 'Hide' }).click();
  177 |   await expect(banner).toHaveCount(0);
  178 | });
  179 | 
  180 | test('the director sees who is ringing now and the changes in Zoom that stop matching or recording', async ({ page }) => {
  181 |   await page.setViewportSize({ width: 1440, height: 1100 });
  182 |   await open(page, true);
  183 |   const board = page.getByRole('region', { name: 'The board today' });
  184 |   await expect(board).toContainText('Being rung · Ann Smith');
> 185 |   await expect(page.getByRole('region', { name: 'Needs you' }).getByRole('button', { name: /1 Zoom changes that stop matching or recording/ })).toBeVisible();
      |                                                                                                                                                 ^ Error: expect(locator).toBeVisible() failed
  186 |   await board.screenshot({ path: test.info().outputPath('live-now.png') });
  187 | });
  188 | 
```