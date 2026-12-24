import { useLanguage } from "../language.jsx";
import { hasCaffeine } from "../questions.js";
import { DAY_START, toHours } from "../time.js";

const position = (time) => ((toHours(time) - DAY_START) / 24) * 100;

export default function DayLine({ person }) {
  const { t } = useLanguage();
  const first = position(person.first_meal);
  const last = position(person.last_meal);

  return (
    <div className="day">
      <div className="track">
        <div className="eating" style={{ left: `${first}%`, width: `${last - first}%` }} />
        {hasCaffeine(person) && <div className="cup" style={{ left: `${position(person.last_caffeine)}%` }} />}
      </div>
      <div className="hours" aria-hidden="true">
        {["05:00", "11:00", "17:00", "23:00", "05:00"].map((hour, i) => (
          <span key={i}>{hour}</span>
        ))}
      </div>
      <p className="legend">
        <span className="key eating-key">{t.day.eating(person.first_meal, person.last_meal)}</span>
        {hasCaffeine(person) && <span className="key cup-key">{t.day.caffeine(person.last_caffeine)}</span>}
      </p>
    </div>
  );
}
