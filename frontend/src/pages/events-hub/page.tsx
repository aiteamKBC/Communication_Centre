import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import useAccessControl from '../../hooks/useAccessControl';

// The server signs a one-minute pass at the click and redirects to the Events hub (callcentre/events_views.py).
const EVENTS_OPEN = '/api/callcentre/events/open/';

/** The internal dashboard's Events Dashboard card: opens the Events hub, as a director, in this tab.
 * ``replace`` keeps this page out of the history, so Back from Events returns to the dashboard. */
export default function EventsHubPage() {
  const { eventsDashboard } = useAccessControl();
  useEffect(() => {
    if (eventsDashboard) window.location.replace(EVENTS_OPEN);
  }, [eventsDashboard]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4 font-sans text-kbc-navy">
      <div className="rounded-lg border border-gray-200 bg-white px-5 py-4 text-sm shadow-sm" role="status">
        {eventsDashboard ? (
          <span className="flex items-center gap-2 font-bold">
            <i className="ri-loader-4-line animate-spin text-kbc-amber" /> Opening the Events dashboard…
          </span>
        ) : (
          <>
            <p className="font-bold">Your account does not have the Events dashboard.</p>
            <p className="mt-1 text-gray-600">Ask an administrator to give you the Events dashboard role.</p>
            <Link to="/dashboard" className="mt-3 inline-block font-semibold underline">Back to the dashboard</Link>
          </>
        )}
      </div>
    </div>
  );
}
