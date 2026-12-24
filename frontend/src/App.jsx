import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import LanguageSwitch from "./components/LanguageSwitch.jsx";
import Sky from "./components/Sky.jsx";
import { useLanguage } from "./language.jsx";
import About from "./pages/About.jsx";
import Quiz from "./pages/Quiz.jsx";
import Result from "./pages/Result.jsx";
import Welcome from "./pages/Welcome.jsx";
import WhatIf from "./pages/WhatIf.jsx";
import { START_ANSWERS } from "./questions.js";

const KEY = "sleepwise";

function readSaved() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
}

export default function App() {
  const { t } = useLanguage();
  const saved = readSaved();
  const [answers, setAnswers] = useState(saved.answers ?? START_ANSWERS);
  const [person, setPerson] = useState(saved.person ?? null);
  const { pathname } = useLocation();

  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify({ answers, person }));
    } catch {
      return;
    }
  }, [answers, person]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  function restart() {
    setAnswers(START_ANSWERS);
    setPerson(null);
  }

  return (
    <>
      <Sky />
      <header className="top">
        <NavLink to="/" className="brand">SleepWise</NavLink>
        <nav aria-label={t.menu}>
          {person && <NavLink to="/result">{t.nav.result}</NavLink>}
          {person && <NavLink to="/what-if">{t.nav.whatIf}</NavLink>}
          <NavLink to="/about">{t.nav.about}</NavLink>
        </nav>
        <LanguageSwitch />
      </header>
      <Routes>
        <Route path="/" element={<Welcome restart={restart} setPerson={setPerson} />} />
        <Route
          path="/check/:id"
          element={<Quiz answers={answers} setAnswers={setAnswers} setPerson={setPerson} />}
        />
        <Route path="/result" element={person ? <Result person={person} /> : <Navigate to="/" />} />
        <Route path="/what-if" element={person ? <WhatIf person={person} /> : <Navigate to="/" />} />
        <Route path="/about" element={<About />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </>
  );
}
