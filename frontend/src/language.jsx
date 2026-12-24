import { createContext, useContext, useLayoutEffect, useState } from "react";
import { LANGUAGES, TEXTS } from "./texts.js";

const KEY = "sleepwise-language";
const Language = createContext(null);

function readSaved() {
  try {
    const saved = localStorage.getItem(KEY);
    return LANGUAGES.some(({ code }) => code === saved) ? saved : "en";
  } catch {
    return "en";
  }
}

export function LanguageProvider({ children }) {
  const [lang, setLang] = useState(readSaved);

  useLayoutEffect(() => {
    document.documentElement.lang = lang;
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      return;
    }
  }, [lang]);

  return <Language value={{ lang, setLang }}>{children}</Language>;
}

export function useLanguage() {
  const { lang, setLang } = useContext(Language);
  const t = TEXTS[lang];

  function number(value) {
    return lang === "en" ? String(value) : String(value).replace(".", ",");
  }

  function errorText(error) {
    if (!error) return "";
    const text = t.errors[error.code];
    return typeof text === "function" ? text(t.fields[error.field].label, error.min, error.max) : text;
  }

  return { lang, setLang, t, number, errorText };
}
