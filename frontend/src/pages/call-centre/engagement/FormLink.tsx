import type { OverviewCase } from '../api';

/** An extra call's form (e.g. Zoho Forms), opened in a new tab to fill in on the call. */
export default function FormLink({ c }: { c: Pick<OverviewCase, 'form_url'> }) {
  if (!c.form_url?.startsWith('https://')) return null;
  return (
    <p className="ec-form-link">
      <a className="ec-button" href={c.form_url} target="_blank" rel="noopener noreferrer">Open form ↗</a>
      {' '}<small>Fill it in on the call, then tick it as saved when you record the call.</small>
    </p>
  );
}
