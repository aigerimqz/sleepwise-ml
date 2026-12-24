import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { getWhatIf } from "../api.js";
import Level from "../components/Level.jsx";
import NumberField from "../components/NumberField.jsx";
import TimeField from "../components/TimeField.jsx";
import { useLanguage } from "../language.jsx";
import { hasCaffeine } from "../questions.js";
import { toHours } from "../time.js";

const HABITS = ["last_meal", "last_caffeine", "coffee_cups", "tea_cups", "alcohol_drinks", "moderate_min_week"];
const NUMBERS = [
  { name: "coffee_cups", min: 0, max: 10, step: 0.5 },
  { name: "tea_cups", min: 0, max: 10, step: 0.5 },
  { name: "alcohol_drinks", min: 0, max: 10, step: 0.5 },
  { name: "moderate_min_week", min: 0, max: 2000, step: 30 },
];
const TASKS = ["T1", "T3"];

const pick = (person) => Object.fromEntries(HABITS.map((name) => [name, person[name]]));

export default function WhatIf({ person }) {
  const { t, number, errorText } = useLanguage();
  const { state } = useLocation();
  const [habits, setHabits] = useState({ ...pick(person), ...state?.changes });
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState(null);
  const set = (name, value) => setHabits({ ...habits, [name]: value });

  useEffect(() => {
    let current = true;
    const wrong = NUMBERS.find(
      ({ name, min, max }) => habits[name] === "" || !(Number(habits[name]) >= min && Number(habits[name]) <= max)
    );
    if (wrong) {
      setError({ code: "range", field: wrong.name, min: wrong.min, max: wrong.max });
      return undefined;
    }
    const timer = setTimeout(() => {
      const changes = { ...habits };
      NUMBERS.forEach(({ name }) => (changes[name] = Number(habits[name])));
      getWhatIf(person, changes).then(
        (data) => {
          if (!current) return;
          setAnswer(data);
          setError(null);
        },
        (e) => current && setError(e)
      );
    }, 200);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [habits, person]);

  return (
    <main className="page">
      <h1>{t.whatIf.title}</h1>
      <p className="lead">{t.whatIf.lead}</p>
      <div className="compare">
        <div className="controls">
          <div className="number">
            <span>{t.fields.last_meal.label}</span>
            <TimeField
              compact
              label={t.fields.last_meal.label}
              from={toHours(person.first_meal) + 0.25}
              value={habits.last_meal}
              onChange={(value) => set("last_meal", value)}
            />
          </div>
          {hasCaffeine(habits) && (
            <div className="number">
              <span>{t.fields.last_caffeine.label}</span>
              <TimeField
                compact
                label={t.fields.last_caffeine.label}
                value={habits.last_caffeine}
                onChange={(value) => set("last_caffeine", value)}
              />
            </div>
          )}
          {NUMBERS.map((field) => (
            <NumberField
              key={field.name}
              field={field}
              value={habits[field.name]}
              onChange={(value) => set(field.name, value)}
            />
          ))}
          <button className="plain" type="button" onClick={() => setHabits(pick(person))}>
            {t.whatIf.reset}
          </button>
        </div>
        <div className="outcome" aria-live="polite">
          <p className="error">{errorText(error)}</p>
          {answer && (
            <>
              {TASKS.map((task) => (
                <div className="pair" key={task}>
                  <h2>{t.tasks[task]}</h2>
                  {["before", "after"].map((when) => (
                    <div key={when}>
                      <span>{t.whatIf[when]}</span>
                      <Level level={answer[when][task].level} />
                      <small>{t.whatIf.score(number(answer[when][task].score.toFixed(2)))}</small>
                    </div>
                  ))}
                </div>
              ))}
              <div className="pair">
                <h2>{t.tasks.T2}</h2>
                {["before", "after"].map((when) => (
                  <div key={when}>
                    <span>{t.whatIf[when]}</span>
                    <b className="big">{t.whatIf.hours(number(answer[when].T2.hours))}</b>
                  </div>
                ))}
              </div>
              <p className="note">{t.whatIf.note}</p>
            </>
          )}
        </div>
      </div>
    </main>
  );
}
