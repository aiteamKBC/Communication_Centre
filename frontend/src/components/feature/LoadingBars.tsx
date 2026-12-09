/* From Uiverse.io by aryamitra06 - https://uiverse.io/aryamitra06/silent-lion-21
 * MIT License, Copyright (c) aryamitra06 (Aryamitra Chaudhuri)
 */
import './loading-bars.css';

export default function LoadingBars({ inline = false }: { inline?: boolean }) {
  return (
    <span className={`loading-bars${inline ? " loading-bars--inline" : ""}`} role="status" aria-label="Loading">
      <span className="loading-bars__bar" />
      <span className="loading-bars__bar" />
      <span className="loading-bars__bar" />
    </span>
  );
}
