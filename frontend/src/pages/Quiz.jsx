import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import NumberField from "../components/NumberField.jsx";
import TimeField from "../components/TimeField.jsx";
import { useLanguage } from "../language.jsx";
import { toPerson, visibleQuestions } from "../questions.js";
import { toHours, toTime } from "../time.js";

function findError(question, answers) {
  if (question.kind === "choice" && !answers[question.field]) return { code: "choose" };
  for (const { name, min, max } of question.fields ?? []) {
    const value = Number(answers[name]);
    if (answers[name] === "" || Number.isNaN(value) || value < min || value > max) {
      return { code: "range", field: name, min, max };
    }
  }
  if (question.id === "age" && !Number.isInteger(Number(answers.age))) return { code: "whole_age" };
  if (question.id === "meals" && !Number.isInteger(Number(answers.meals_per_day))) {
    return { code: "whole_meals" };
  }
  return null;
}

export default function Quiz({ answers, setAnswers, setPerson }) {
  const { t, errorText } = useLanguage();
  const { id } = useParams();
  const navigate = useNavigate();
  const [error, setError] = useState(null);
  const title = useRef(null);
  const questions = visibleQuestions(answers);
  const index = questions.findIndex((q) => q.id === id);
  const question = questions[index];

  useEffect(() => {
    setError(null);
    title.current?.focus();
  }, [id]);

  if (!question || (index > 0 && !answers.sex)) return <Navigate to="/check/sex" />;

  function change(name, value) {
    const next = { ...answers, [name]: value };
    if (toHours(next.last_meal) <= toHours(next.first_meal)) {
      next.last_meal = toTime(Math.min(toHours(next.first_meal) + 1, 28.75));
    }
    setAnswers(next);
    setError(null);
  }

  function goNext(e) {
    e.preventDefault();
    const problem = findError(question, answers);
    if (problem) {
      setError(problem);
      return;
    }
    if (index + 1 < questions.length) {
      navigate(`/check/${questions[index + 1].id}`);
    } else {
      setPerson(toPerson(answers));
      navigate("/result");
    }
  }

  const last = index + 1 === questions.length;
  const text = t.questions[id];

  return (
    <main className="scene">
      <form className="question" onSubmit={goNext} noValidate>
        <p className="count">{t.quiz.count(index + 1, questions.length)}</p>
        <h1 ref={title} tabIndex={-1}>{text.title}</h1>
        {text.hint && <p className="hint">{text.hint}</p>}

        {question.kind === "choice" && (
          <div className="choices" role="radiogroup" aria-label={text.title}>
            {question.options.map((value) => (
              <label key={value} className="choice">
                <input
                  type="radio"
                  name={question.field}
                  value={value}
                  checked={answers[question.field] === value}
                  onChange={() => change(question.field, value)}
                />
                <span>{text.options[value]}</span>
              </label>
            ))}
          </div>
        )}

        {question.kind === "time" && (
          <TimeField
            label={text.title}
            value={answers[question.field]}
            from={question.id === "last-meal" ? toHours(answers.first_meal) + 0.25 : undefined}
            onChange={(value) => change(question.field, value)}
          />
        )}

        {question.fields && (
          <div className="numbers">
            {question.fields.map((field) => (
              <NumberField
                key={field.name}
                field={field}
                value={answers[field.name]}
                onChange={(value) => change(field.name, value)}
              />
            ))}
          </div>
        )}

        <p className="error" role="alert">{errorText(error)}</p>
        <div className="actions">
          <button className="primary" type="submit">{last ? t.quiz.finish : t.quiz.next}</button>
          <button
            className="plain"
            type="button"
            onClick={() => navigate(index === 0 ? "/" : `/check/${questions[index - 1].id}`)}
          >
            {t.quiz.back}
          </button>
        </div>
      </form>
    </main>
  );
}
