import { useLanguage } from "../language.jsx";

export default function NumberField({ field, value, onChange }) {
  const { t, number } = useLanguage();
  const { name, min, max, step } = field;
  const { label, unit } = t.fields[name];
  const id = `field-${name}`;

  function move(direction) {
    const next = (Number(value) || 0) + direction * step;
    onChange(Math.min(max, Math.max(min, Math.round(next * 10) / 10)));
  }

  function type(e) {
    const text = e.target.value.replace(",", ".");
    if (/^\d*\.?\d*$/.test(text)) onChange(text);
  }

  function press(e) {
    if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
    e.preventDefault();
    move(e.key === "ArrowUp" ? 1 : -1);
  }

  return (
    <div className="number">
      <label htmlFor={id}>{label}, {unit}</label>
      <div className="stepper">
        <button type="button" aria-label={t.less(label)} onClick={() => move(-1)}>
          &minus;
        </button>
        <input
          id={id}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          required
          value={number(value)}
          onChange={type}
          onKeyDown={press}
        />
        <button type="button" aria-label={t.more(label)} onClick={() => move(1)}>
          +
        </button>
      </div>
    </div>
  );
}
