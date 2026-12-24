import { useLocation } from "react-router-dom";
import { visibleQuestions } from "../questions.js";

const STARS = Array.from({ length: 110 }, (_, i) => ({
  x: (i * 61.8) % 100,
  y: (i * 37.3) % 62,
  r: i % 9 === 0 ? 2 : i % 3 === 0 ? 1.3 : 0.8,
})).filter((s) => s.x > 56 || s.y < 9);
const ORDER = visibleQuestions({ coffee_cups: 1, tea_cups: 0 }).map((q) => q.id);

function nightProgress(pathname) {
  const id = pathname.split("/check/")[1];
  if (id) return (ORDER.indexOf(id) + 1) / (ORDER.length + 1);
  return pathname === "/" ? 0 : 1;
}

export default function Sky() {
  const { pathname } = useLocation();
  const p = nightProgress(pathname);
  const wide = pathname === "/" || pathname.startsWith("/check");

  return (
    <div className={wide ? "sky" : "sky calm"} style={{ "--p": p, "--rise": 34 - Math.sin((p * Math.PI) / 1.5) * 22 }} aria-hidden="true">
      <div className="night" />
      {STARS.map((s, i) => (
        <i key={i} className="star" style={{ left: `${s.x}%`, top: `${s.y}%`, width: s.r * 2, height: s.r * 2 }} />
      ))}
      <div className="moon" />
      <svg className="land" viewBox="0 0 1440 420" preserveAspectRatio="xMidYMax slice">
        <path fill="#2d4fb0" d="M0 190 250 95l170 85 220-125 230 130 190-80 380 105v220H0z" />
        <path fill="#25368f" d="M0 260c190-60 370-55 570-10s400 40 580-15c110-30 200-30 290-10v195H0z" />
        <g>
          <path fill="#120d3d" d="M1010 312v-46h150v46z" />
          <path fill="#1d1657" d="M1000 268c14-42 48-62 85-62s71 20 85 62z" />
          <path fill="none" stroke="#e8bdf2" strokeWidth="3" d="M1004 270h162" strokeDasharray="8 6" />
          <path fill="#ffd98f" d="M1070 312v-34h30v34z" />
          <path fill="none" stroke="#120d3d" strokeWidth="5" d="M1074 206h22" />
        </g>
        <path fill="#17124d" d="M0 325c260-50 470-10 720-12s480-45 720-8v115H0z" />
      </svg>
    </div>
  );
}
