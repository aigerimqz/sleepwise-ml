import { useLanguage } from "../language.jsx";

const LEVELS = ["low", "medium", "high"];

export default function Level({ level }) {
  const { t } = useLanguage();
  const index = LEVELS.indexOf(level);
  return (
    <span className={`level ${level}`}>
      <b>{t.levels[level]}</b>
      <span className="bars">
        {LEVELS.map((name, i) => (
          <i key={name} className={i <= index ? "on" : ""} />
        ))}
      </span>
    </span>
  );
}
