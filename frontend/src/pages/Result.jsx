import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getPrediction } from "../api.js";
import DayLine from "../components/DayLine.jsx";
import Level from "../components/Level.jsx";
import { useLanguage } from "../language.jsx";

function Risk({ task, data }) {
  const { t } = useLanguage();
  return (
    <article className="risk">
      <h2>{t.tasks[task]}</h2>
      <p>{t.result.about[task]}</p>
      <Level level={data.level} />
      <h3>{t.result.factors}</h3>
      <ul>
        {data.factors.map((factor) => (
          <li key={factor.code}>
            <span>{t.factors[factor.code]}</span>
            <span className={factor.direction}>{t.result.directions[factor.direction]}</span>
          </li>
        ))}
      </ul>
    </article>
  );
}

export default function Result({ person }) {
  const { t, number, errorText } = useLanguage();
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  function load() {
    setError(null);
    getPrediction(person).then(setResult, setError);
  }

  useEffect(load, [person]);

  if (error) {
    return (
      <main className="page">
        <h1>{t.result.failed}</h1>
        <p className="error" role="alert">{errorText(error)}</p>
        <div className="actions">
          <button className="primary" onClick={load}>{t.result.retry}</button>
          <Link className="plain" to="/check/sex">{t.result.check}</Link>
        </div>
      </main>
    );
  }
  if (!result) return <main className="page"><p className="lead" role="status">{t.result.loading}</p></main>;

  return (
    <main className="page">
      <h1>{t.result.title(number(result.T2.hours))}</h1>
      <p className="lead">{t.result.lead}</p>
      <DayLine person={person} />
      <div className="risks">
        <Risk task="T1" data={result.T1} />
        <Risk task="T3" data={result.T3} />
      </div>
      {person.age <= 30 && <p className="note">{t.result.young}</p>}
      <section className="next">
        <h2>{t.result.change}</h2>
        <p>{result.tips.length ? t.result.withTips : t.result.noTips}</p>
        <div className="tips">
          {result.tips.map((tip) => (
            <Link key={tip.code} to="/what-if" state={{ changes: tip.changes }}>
              <b>{t.tips[tip.code]}</b>
              <small>{t.result.evidence[tip.evidence]}</small>
            </Link>
          ))}
        </div>
        <Link className="primary" to="/what-if">{t.result.own}</Link>
      </section>
    </main>
  );
}
