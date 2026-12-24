import { DAY_START, toHours, toTime } from "../time.js";

export default function TimeField({ label, value, onChange, from = DAY_START, compact = false }) {
  const max = DAY_START + 23.75;
  return (
    <div className={compact ? "time compact" : "time"}>
      <output>{value}</output>
      <input
        type="range"
        aria-label={label}
        aria-valuetext={value}
        min={from}
        max={max}
        step="0.25"
        value={toHours(value)}
        onChange={(e) => onChange(toTime(Number(e.target.value)))}
      />
      <div className="ends">
        <span>{toTime(from)}</span>
        <span>{toTime(max)}</span>
      </div>
    </div>
  );
}
