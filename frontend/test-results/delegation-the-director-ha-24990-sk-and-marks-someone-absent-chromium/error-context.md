# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: delegation.spec.ts >> the director hands over a list, recalls a task and marks someone absent
- Location: tests\ui\delegation.spec.ts:121:1

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: 1
Received: 2

Call Log:
- Timeout 10000ms exceeded while waiting on the predicate
```

# Page snapshot

```yaml
- generic [ref=e5]:
  - complementary "Engagement Centre navigation" [ref=e6]:
    - generic [ref=e7]:
      - img "Kent Business College" [ref=e8]
      - generic [ref=e9]:
        - strong [ref=e10]: Engagement Centre
        - generic [ref=e11]: Kent Business College
      - button "Close navigation" [expanded] [ref=e12] [cursor=pointer]:
        - img [ref=e13]
    - navigation [ref=e16]:
      - generic [ref=e17]:
        - paragraph [ref=e18]: Monitor
        - button "Overview" [ref=e19] [cursor=pointer]:
          - img [ref=e20]
          - generic [ref=e22]: Overview
        - button "Coaches" [ref=e23] [cursor=pointer]:
          - img [ref=e24]
          - generic [ref=e26]: Coaches
        - button "Scorecards" [ref=e27] [cursor=pointer]:
          - img [ref=e28]
          - generic [ref=e30]: Scorecards
        - button "Satisfaction" [ref=e31] [cursor=pointer]:
          - img [ref=e32]
          - generic [ref=e34]: Satisfaction
        - button "Review meetings" [ref=e35] [cursor=pointer]:
          - img [ref=e36]
          - generic [ref=e38]: Review meetings
        - button "Review outcomes" [ref=e39] [cursor=pointer]:
          - img [ref=e40]
          - generic [ref=e42]: Review outcomes
        - button "Emails" [ref=e43] [cursor=pointer]:
          - img [ref=e44]
          - generic [ref=e46]: Emails
      - generic [ref=e47]:
        - paragraph [ref=e48]: Calls
        - button "Calls" [ref=e49] [cursor=pointer]:
          - img [ref=e50]
          - generic [ref=e52]: Calls
        - button "Missed calls & voicemails" [ref=e53] [cursor=pointer]:
          - img [ref=e54]
          - generic [ref=e56]: Missed calls & voicemails
        - button "Attendance edits" [ref=e57] [cursor=pointer]:
          - img [ref=e58]
          - generic [ref=e60]: Attendance edits
        - button "Task delegation" [ref=e61] [cursor=pointer]:
          - img [ref=e62]
          - generic [ref=e64]: Task delegation
        - button "Calling desk" [ref=e65] [cursor=pointer]:
          - img [ref=e66]
          - generic [ref=e68]: Calling desk
      - generic [ref=e69]:
        - paragraph [ref=e70]: Setup
        - button "Zoom Phone" [ref=e71] [cursor=pointer]:
          - img [ref=e72]
          - generic [ref=e74]: Zoom Phone
        - button "Learner allocation" [ref=e75] [cursor=pointer]:
          - img [ref=e76]
          - generic [ref=e78]: Learner allocation
        - button "Event allocation" [ref=e79] [cursor=pointer]:
          - img [ref=e80]
          - generic [ref=e82]: Event allocation
        - button "Coach booking links" [ref=e83] [cursor=pointer]:
          - img [ref=e84]
          - generic [ref=e86]: Coach booking links
        - button "Settings" [ref=e87] [cursor=pointer]:
          - img [ref=e88]
          - generic [ref=e90]: Settings
    - generic [ref=e91]:
      - text: Signed in as
      - strong [ref=e92]: me@example.org
  - generic [ref=e93]:
    - banner [ref=e94]:
      - link "Back to Communication Centre Leave this dashboard" [ref=e95] [cursor=pointer]:
        - /url: /dashboard
        - img [ref=e96]
        - generic [ref=e98]:
          - text: Back to Communication Centre
          - generic [ref=e99]: Leave this dashboard
      - generic [ref=e100]:
        - generic "Europe/London — adjusts automatically for British Summer Time" [ref=e101]: "All times: London"
        - generic [ref=e102]: me@example.org
        - button "Sign out" [ref=e103] [cursor=pointer]:
          - img [ref=e104]
          - generic [ref=e106]: Sign out
    - main [ref=e107]:
      - generic [ref=e110]:
        - generic [ref=e111]:
          - generic [ref=e112]:
            - generic [ref=e113]: Kent Business College · Engagement · Director
            - heading "Task delegation" [level=1] [ref=e114]
            - generic [ref=e115]: 20 Oct 2026 · Me
          - generic [ref=e116]:
            - button "+ Request a call" [ref=e117] [cursor=pointer]
            - button "Refresh" [ref=e118] [cursor=pointer]
        - status [ref=e119]: Next Day delegated.
        - generic [ref=e121]:
          - region "Hand over a list" [ref=e122]:
            - generic [ref=e123]:
              - generic [ref=e124]:
                - paragraph [ref=e125]: Until you recall it
                - heading "Hand over a list" [level=2] [ref=e126]
                - paragraph [ref=e127]: Choose whose list, then the whole list or some of its learners, and who calls them. Their calls count for them; recalling gives everything back as it stands.
              - button "Mark someone absent…" [ref=e129] [cursor=pointer]
            - generic [ref=e131]:
              - text: Whose list
              - combobox "Whose list" [ref=e132]:
                - option "Choose…"
                - option "Alice"
                - option "Liza"
                - option "Safiyah" [selected]
                - option "Shared queue"
            - radiogroup "Which list" [ref=e133]:
              - radio "2 Next Day 1 already covered" [checked] [ref=e134] [cursor=pointer]:
                - generic [ref=e135]: "2"
                - generic [ref=e136]: Next Day
                - generic [ref=e137]: 1 already covered
              - radio "1 Missed" [ref=e138] [cursor=pointer]:
                - generic [ref=e139]: "1"
                - generic [ref=e140]: Missed
              - radio "0 Due" [ref=e141] [cursor=pointer]:
                - generic [ref=e142]: "0"
                - generic [ref=e143]: Due
              - radio "0 Learner Satisfaction" [ref=e144] [cursor=pointer]:
                - generic [ref=e145]: "0"
                - generic [ref=e146]: Learner Satisfaction
              - radio "0 Employer Satisfaction" [ref=e147] [cursor=pointer]:
                - generic [ref=e148]: "0"
                - generic [ref=e149]: Employer Satisfaction
              - radio "0 Extra Calls by Manager" [ref=e150] [cursor=pointer]:
                - generic [ref=e151]: "0"
                - generic [ref=e152]: Extra Calls by Manager
              - radio "0 Technical issues" [ref=e153] [cursor=pointer]:
                - generic [ref=e154]: "0"
                - generic [ref=e155]: Technical issues
              - radio "0 Follow-ups" [ref=e156] [cursor=pointer]:
                - generic [ref=e157]: "0"
                - generic [ref=e158]: Follow-ups
            - generic [ref=e159]:
              - radiogroup "Which learners" [ref=e160]:
                - generic [ref=e161]:
                  - radio "The whole list (1), and its new learners" [checked] [ref=e162]
                  - text: The whole list (1), and its new learners
                - generic [ref=e163]:
                  - radio "Chosen learners" [ref=e164]
                  - text: Chosen learners
              - generic [ref=e165]:
                - group "Give it to" [ref=e166]:
                  - generic [ref=e167]: Give it to
                  - generic [ref=e168]:
                    - text: Specialist
                    - combobox "Specialist" [ref=e169]:
                      - option "Choose…" [selected]
                      - option "Alice"
                      - option "Liza"
                  - generic [ref=e170]:
                    - text: On their Today page
                    - combobox "On their Today page" [disabled] [ref=e171]:
                      - option "First, before everything" [selected]
                - button "Add another specialist" [ref=e173] [cursor=pointer]
              - button "Delegate the whole Next Day" [ref=e175] [cursor=pointer]
          - region "Tasks" [ref=e176]:
            - generic [ref=e177]:
              - generic [ref=e178]:
                - paragraph [ref=e179]: What each task did
                - heading "Tasks" [level=2] [ref=e180]
              - generic [ref=e181]:
                - generic [ref=e182]:
                  - text: Day
                  - generic [ref=e183]:
                    - textbox "Day Open date calendar" [ref=e184]: 2026-10-20
                    - button "Open date calendar" [ref=e185] [cursor=pointer]:
                      - img [ref=e186]
                - button "Refresh" [ref=e188] [cursor=pointer]
            - table [ref=e190]:
              - rowgroup [ref=e191]:
                - row "List Covered by Learners Open now Called Reached Closed Delegated" [ref=e192]:
                  - columnheader "List" [ref=e193]
                  - columnheader "Covered by" [ref=e194]
                  - columnheader "Learners" [ref=e195]
                  - columnheader "Open now" [ref=e196]
                  - columnheader "Called" [ref=e197]
                  - columnheader "Reached" [ref=e198]
                  - columnheader "Closed" [ref=e199]
                  - columnheader "Delegated" [ref=e200]
                  - columnheader [ref=e201]
              - rowgroup [ref=e202]:
                - row "Safiyah’s Next Day after their Next Day Alice Not opened yet 1 1 1 0 0 boss 20/10/2026, 09:00:00 Recall" [ref=e203]:
                  - cell "Safiyah’s Next Day after their Next Day" [ref=e204]:
                    - strong [ref=e205]: Safiyah’s Next Day
                    - generic [ref=e206]: after their Next Day
                  - cell "Alice Not opened yet" [ref=e207]:
                    - text: Alice
                    - generic [ref=e208]: Not opened yet
                  - cell "1" [ref=e209]
                  - cell "1" [ref=e210]
                  - cell "1" [ref=e211]
                  - cell "0" [ref=e212]
                  - cell "0" [ref=e213]
                  - cell "boss 20/10/2026, 09:00:00" [ref=e214]:
                    - text: boss
                    - generic [ref=e215]: 20/10/2026, 09:00:00
                  - cell "Recall" [ref=e216]:
                    - button "Recall" [ref=e217] [cursor=pointer]
          - region "History" [ref=e218]:
            - generic [ref=e220]:
              - paragraph [ref=e221]: Every change, by whom
              - heading "History" [level=2] [ref=e222]
            - list "Delegation history" [ref=e223]:
              - listitem [ref=e224]:
                - strong [ref=e225]: Delegated
                - generic [ref=e226]: Next Day to Alice · 1 learner
                - generic [ref=e227]: boss · 20/10/2026, 09:00:00
```

# Test source

```ts
  33  |   to_agent_id: ALICE, to_name: 'Alice', catch_new: false, after_topic: 'nextday', learners: ['ann@example.org'], absence_id: null,
  34  |   created_at: '2026-10-20T08:00:00Z', created_by: 'boss', recalled_at: null, recalled_by: '', seen_at: null,
  35  | };
  36  | const AGENTS = [[ALICE, 'Alice'], [LIZA, 'Liza'], [SAFIYAH, 'Safiyah']] as const;
  37  | 
  38  | async function open(page: Page, path: string, as: { role: 'operator' | 'director'; agent: number | null }) {
  39  |   const posts: { path: string; body: Record<string, unknown> }[] = [];
  40  |   const errors: string[] = [];
  41  |   page.on('pageerror', error => errors.push(error.message));
  42  |   await page.setViewportSize({ width: 1440, height: 1100 });
  43  |   await page.addInitScript(() => {
  44  |     localStorage.setItem('kbc-auth-user', JSON.stringify({ id: 1, email: 'me@example.org', username: 'me', displayName: 'Me', groups: [], access: {}, loggedInAt: new Date().toISOString() }));
  45  |   });
  46  |   await page.routeWebSocket('**', socket => {
  47  |     if (['127.0.0.1', 'localhost'].includes(new URL(socket.url()).hostname)) socket.connectToServer();
  48  |     else socket.close();
  49  |   });
  50  |   await page.route('**/*', route => {
  51  |     const url = new URL(route.request().url());
  52  |     if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort();
  53  |     if (!url.pathname.startsWith('/api/')) return route.continue();
  54  |     const json = (body: unknown) => route.fulfill({ json: body });
  55  |     if (route.request().method() === 'POST') {
  56  |       posts.push({ path: url.pathname, body: route.request().postDataJSON() });
  57  |       return json({ ok: true, task_ids: [9], seen: 1, recalled: 1, absence_id: 3 });
  58  |     }
  59  |     if (url.pathname === '/api/callcentre/config/') return json({ csrf_token: 't', agent_id: as.agent, agents: [], sources: [], cycle: null });
  60  |     if (url.pathname === '/api/callcentre/live/') return json({ enabled: true, calls: [] });
  61  |     if (url.pathname === '/api/callcentre/inbound/') return json({ summary: { open: 0, received: 0, done: 0, median_minutes: null, within_hour: 0, days: 90 }, items: [] });
  62  |     if (url.pathname === '/api/callcentre/delegation/') {
  63  |       return json({ set_up: true, not_set_up: '', day: '2026-10-20', absences: [],
  64  |         agents: AGENTS.map(([id, display_name]) => ({ id, display_name })),
  65  |         tasks: [{ ...TASK, counts: { open: 1, called: 1, reached: 0, closed: 0 } }],
  66  |         history: [{ id: 1, task_id: 5, absence_id: null, action: 'delegated', actor: 'boss', created_at: '2026-10-20T08:00:00Z',
  67  |           data: { category: 'nextday', to_agent_id: ALICE, learners: 1, catch_new: false } }] });
  68  |     }
  69  |     if (url.pathname === '/api/callcentre/overview/') {
  70  |       return json({
  71  |         today: '2026-10-20', next_workday: '2026-10-21', holidays: [], month: '2026-10', generated_at: new Date().toISOString(),
  72  |         access: { role: as.role, agent_id: as.agent, is_superuser: false, display_name: 'Me', email: 'me@example.org' },
  73  |         agents: AGENTS.map(([id, display_name]) => ({ id, display_name, zoom_account: 'student', zoom_phone_number: '', target_seconds: 10800,
  74  |           today: { attempts: 0, connected: 0, seconds: 0 },
  75  |           month: { attempts: 0, connected: 0, seconds: 0, resolved: 0, pending: 0, sla_breaches: 0, unique_learners: 0, emails: 0, daily: [] },
  76  |           sync: { last_success_at: null, error: '', recordings_error: '' } })),
  77  |         cases: CASES, tasks: [TASK], absences: [], cases_truncated: false, resolutions: { agent: 0, ai: 0, system: 0 }, unclaimed_breaches: 0,
  78  |         sources: [], cycle: { last_success_at: new Date().toISOString(), details: {} }, connections: { calling: true, email_mode: 'dry_run', ai: false },
  79  |         call_reviews: null,
  80  |       } as unknown as Overview);
  81  |     }
  82  |     return json({});
  83  |   });
  84  |   await page.goto(path);
  85  |   await expect(page.locator('h1').first(), `Browser errors: ${errors.join('; ')}`).toBeVisible();
  86  |   return { posts, errors };
  87  | }
  88  | 
  89  | test('the receiver sees the new task where the director placed it, works it on its own list and it counts as seen', async ({ page }) => {
  90  |   const { posts, errors } = await open(page, '/dashboard/call-centre?view=operator', { role: 'operator', agent: ALICE });
  91  |   await expect(page.getByRole('region', { name: 'New tasks from the director' }))
  92  |     .toContainText('New task from the director: 1 of Safiyah’s Next Day, after your Next Day.');
  93  |   // Their topics in order, with the task after their own Next Day; Ann is not on Alice's own lists.
  94  |   const tiles = await page.locator('.dk-tile').evaluateAll(nodes => nodes.map(node => node.getAttribute('aria-label')));
  95  |   expect(tiles.slice(0, 4)).toEqual(['Due: 0 people', 'Next Day: 1 person', 'Safiyah’s Next Day: 1 person', 'Missed: 1 person']);
  96  |   if (SHOTS) await page.screenshot({ path: `${SHOTS}delegation-today.png`, fullPage: true });
  97  |   // Call next goes topic by topic: Alice's own Next Day (Dee) before the task (Ann).
  98  |   await expect(page.locator('section[aria-labelledby="dk-next"]')).toContainText('Dee Ford');
  99  |   await page.getByRole('button', { name: 'Open', exact: true }).click();
  100 |   await expect(page).toHaveURL(/section=task%3A5|section=task:5/);
  101 |   await expect.poll(() => posts.map(post => post.path)).toContain('/api/callcentre/delegation/seen/');
  102 |   expect(posts.find(post => post.path.endsWith('/seen/'))!.body).toEqual({ task_ids: [5] });
  103 |   await expect(page.getByRole('tab', { name: 'Safiyah’s Next Day (1)' })).toHaveAttribute('aria-selected', 'true');
  104 |   const row = page.locator('[data-sheet-row="11"]');
  105 |   await expect(row).toContainText('For Safiyah');
  106 |   await expect(row.getByRole('button', { name: 'Call Ann Lee' })).toBeEnabled();
  107 |   await expect(page.locator('[data-sheet-row="13"]')).toHaveCount(0);
  108 |   expect(errors).toEqual([]);
  109 | });
  110 | 
  111 | test('the owner sees a covered learner read-only, and the rest of the list as usual', async ({ page }) => {
  112 |   const { errors } = await open(page, `/dashboard/call-centre?view=operator&section=nextday`, { role: 'operator', agent: SAFIYAH });
  113 |   await expect(page.getByRole('tab', { name: 'Next Day (1)' })).toBeVisible();
  114 |   const ann = page.locator('[data-sheet-row="11"]');
  115 |   await expect(ann).toContainText('Covered by Alice');
  116 |   await expect(ann.getByRole('button', { name: 'Call Ann Lee' })).toBeDisabled();
  117 |   await expect(page.locator('[data-sheet-row="13"]').getByRole('button', { name: 'Call Ben Kay' })).toBeEnabled();
  118 |   expect(errors).toEqual([]);
  119 | });
  120 | 
  121 | test('the director hands over a list, recalls a task and marks someone absent', async ({ page }) => {
  122 |   const { posts, errors } = await open(page, '/dashboard/call-centre?view=delegation', { role: 'director', agent: null });
  123 |   await expect(page.locator('h1').first()).toHaveText('Task delegation');
  124 |   await page.locator('label:has-text("Whose list") select').selectOption(`agent:${SAFIYAH}`);
  125 |   const nextDay = page.getByRole('radio', { name: /Next Day/ });
  126 |   await expect(nextDay).toContainText('2');
  127 |   await expect(nextDay).toContainText('1 already covered');
  128 |   await nextDay.click();
  129 |   await page.locator('.td-builder label:has-text("Specialist") select').selectOption(String(LIZA));
  130 |   await expect(page.locator('.td-builder label:has-text("On their Today page") select')).toHaveValue('nextday');
  131 |   if (SHOTS) await page.screenshot({ path: `${SHOTS}delegation-director.png`, fullPage: true });
  132 |   await page.getByRole('button', { name: 'Delegate the whole Next Day' }).click();
> 133 |   await expect.poll(() => posts.length).toBe(1);
      |                                         ^ Error: expect(received).toBe(expected) // Object.is equality
  134 |   expect(posts[0].body).toEqual({ action: 'delegate', source: 'agent', from_agent_id: SAFIYAH, category: 'nextday',
  135 |     parts: [{ to_agent_id: LIZA, learners: [], catch_new: true, after_topic: 'nextday' }] });
  136 | 
  137 |   // Chosen learners, split between two specialists: Ben (the only one not covered) goes to the first part.
  138 |   await nextDay.click();
  139 |   await page.getByLabel('Chosen learners').check();
  140 |   await page.getByRole('button', { name: 'All', exact: true }).click();
  141 |   await page.locator('.td-builder label:has-text("Specialist") select').selectOption(String(LIZA));
  142 |   await page.getByRole('button', { name: 'Delegate 1 learner' }).click();
  143 |   await expect.poll(() => posts.length).toBe(2);
  144 |   expect(posts[1].body).toMatchObject({ parts: [{ to_agent_id: LIZA, learners: ['ben@example.org'], catch_new: false }] });
  145 | 
  146 |   const tasks = page.getByRole('region', { name: 'Tasks' });
  147 |   await expect(tasks.locator('tbody tr').first()).toContainText('Safiyah’s Next Day');
  148 |   await tasks.getByRole('button', { name: 'Recall' }).click();
  149 |   await expect.poll(() => posts.length).toBe(3);
  150 |   expect(posts[2].body).toEqual({ action: 'recall', task_ids: [5] });
  151 | 
  152 |   await page.getByRole('button', { name: 'Mark someone absent…' }).click();
  153 |   const dialog = page.getByRole('dialog', { name: 'Mark someone absent' });
  154 |   await dialog.locator('label:has-text("Who is absent") select').selectOption(String(SAFIYAH));
  155 |   await dialog.locator('label:has-text("Who covers their phone line") select').selectOption(String(LIZA));
  156 |   const list = dialog.getByRole('region', { name: 'Next Day' });
  157 |   await list.getByLabel('Hand it over').check();
  158 |   await list.locator('label:has-text("Specialist") select').selectOption(String(ALICE));
  159 |   if (SHOTS) await dialog.screenshot({ path: `${SHOTS}delegation-absent.png` });
  160 |   await dialog.getByRole('button', { name: 'Mark Safiyah absent' }).click();
  161 |   await expect.poll(() => posts.length).toBe(4);
  162 |   expect(posts[3].body).toEqual({ action: 'absent', agent_id: SAFIYAH, line_cover_id: LIZA,
  163 |     lists: [{ category: 'nextday', parts: [{ to_agent_id: ALICE, learners: [], catch_new: true, after_topic: 'nextday' }] }] });
  164 |   expect(errors).toEqual([]);
  165 | });
  166 | 
```