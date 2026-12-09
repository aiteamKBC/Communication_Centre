import { useEffect, useRef, useState } from 'react';
import { Pause, Play, Volume2, VolumeX } from 'lucide-react';

const formatTime = (seconds: number) => {
  const value = Number.isFinite(seconds) ? Math.floor(seconds) : 0;
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, '0')}`;
};

export default function RecordingPlayer({ src, label }: { src: string; label: string }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState('');
  const diagnostic = useRef<AbortController | null>(null);
  useEffect(() => () => { diagnostic.current?.abort(); }, [src]);
  const loadError = () => {
    diagnostic.current?.abort();
    const controller = new AbortController();
    diagnostic.current = controller;
    setError('Could not load recording. Press play to retry.');
    // Media elements do not expose HTTP error bodies. Ask for the server's explanation
    // after a failure, and cancel immediately if the retry returns audio instead.
    void fetch(src, { signal: controller.signal }).then(async response => {
      if (response.ok || !response.headers.get('content-type')?.includes('application/json')) {
        await response.body?.cancel();
        return;
      }
      const body: unknown = await response.json();
      if (!controller.signal.aborted && typeof body === 'object' && body !== null && 'detail' in body
          && typeof body.detail === 'string' && body.detail) setError(body.detail);
    }).catch(() => {});
  };
  const toggle = () => {
    const player = audio.current;
    if (!player) return;
    if (player.paused) {
      if (player.error) player.load();
      diagnostic.current?.abort();
      setError('');
      void player.play().catch((reason: unknown) => {
        if (!(reason instanceof DOMException && reason.name === 'AbortError') && !player.error) {
          setError('Could not play recording. Press play to retry.');
        }
      });
    }
    else player.pause();
  };
  return (
    <div className={`recording-player${error ? ' has-error' : ''}`} role="group" aria-label={label}>
      <audio ref={audio} preload="none" src={src} onPlay={() => { setPlaying(true); setError(''); }}
        onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} onTimeUpdate={event => setCurrent(event.currentTarget.currentTime)}
        onLoadedMetadata={event => setDuration(Number.isFinite(event.currentTarget.duration) ? event.currentTarget.duration : 0)}
        onDurationChange={event => setDuration(Number.isFinite(event.currentTarget.duration) ? event.currentTarget.duration : 0)}
        onError={loadError} />
      <button type="button" className="recording-play" onClick={toggle} aria-label={playing ? 'Pause recording' : 'Play recording'}>
        {playing ? <Pause size={16} fill="currentColor" /> : <Play size={16} fill="currentColor" />}
      </button>
      <span className="recording-time">{formatTime(current)} <span>/</span> {formatTime(duration)}</span>
      <input className="recording-progress" type="range" min="0" max={duration || 0} step="0.1" value={Math.min(current, duration)}
        aria-label="Recording progress" disabled={!duration} onChange={event => { if (audio.current) audio.current.currentTime = Number(event.target.value); }}
        style={{ backgroundSize: `${duration ? current / duration * 100 : 0}% 100%` }} />
      <button type="button" className="recording-volume" aria-label={muted ? 'Unmute recording' : 'Mute recording'} onClick={() => {
        if (audio.current) { audio.current.muted = !audio.current.muted; setMuted(audio.current.muted); }
      }}>{muted ? <VolumeX size={17} /> : <Volume2 size={17} />}</button>
      {error && <span className="recording-error" role="status">{error}</span>}
    </div>
  );
}
