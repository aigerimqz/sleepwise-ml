import { useLanguage } from "../language.jsx";
import { LANGUAGES } from "../texts.js";

export default function LanguageSwitch() {
  const { lang, setLang, t } = useLanguage();
  return (
    <div className="languages" role="group" aria-label={t.language}>
      {LANGUAGES.map(({ code, short, name }) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-label={name}
          aria-pressed={code === lang}
          onClick={() => setLang(code)}
        >
          {short}
        </button>
      ))}
    </div>
  );
}
