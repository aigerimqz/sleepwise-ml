import { useLanguage } from "../language.jsx";

export default function About() {
  const { t, number } = useLanguage();
  const text = t.about;
  return (
    <main className="page about">
      <h1>{text.title}</h1>
      <p className="lead">{text.lead}</p>
      <h2>{text.data}</h2>
      <p>{text.dataText}</p>
      <h2>{text.quality}</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">{text.model}</th>
            <th scope="col">{text.test}</th>
            <th scope="col">{text.baseline}</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">{t.tasks.T1}</th>
            <td>ROC-AUC {number("0.59")}</td>
            <td>{number("0.50")}</td>
          </tr>
          <tr>
            <th scope="row">{t.tasks.T3}</th>
            <td>ROC-AUC {number("0.61")}</td>
            <td>{number("0.50")}</td>
          </tr>
          <tr>
            <th scope="row">{t.tasks.T2}</th>
            <td>{text.error(number("1.05"))}</td>
            <td>{text.hours(number("1.07"))}</td>
          </tr>
        </tbody>
      </table>
      <p>{text.qualityText}</p>
      <h2>{text.limits}</h2>
      <p>{text.limitsText}</p>
      <h2>{text.answers}</h2>
      <p>{text.answersText}</p>
    </main>
  );
}
