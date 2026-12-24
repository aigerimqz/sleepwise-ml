import { useNavigate } from "react-router-dom";
import { useLanguage } from "../language.jsx";
import { EXAMPLE } from "../questions.js";

export default function Welcome({ restart, setPerson }) {
  const { t } = useLanguage();
  const navigate = useNavigate();
  return (
    <main className="scene">
      <h1>{t.welcome.title}</h1>
      <p className="lead">{t.welcome.lead}</p>
      <div className="actions">
        <button
          className="primary"
          onClick={() => {
            restart();
            navigate("/check/sex");
          }}
        >
          {t.welcome.start}
        </button>
        <button
          className="plain"
          onClick={() => {
            setPerson(EXAMPLE);
            navigate("/result");
          }}
        >
          {t.welcome.example}
        </button>
      </div>
    </main>
  );
}
