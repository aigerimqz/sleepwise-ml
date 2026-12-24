import { START_ANSWERS } from "./questions.js";

function readError(body) {
  const error = Array.isArray(body.detail) ? body.detail[0] : null;
  const field = error?.loc?.at(-1);
  if (error?.type === "meal_order") return { code: "meal_order" };
  return field in START_ANSWERS ? { code: "field", field } : { code: "unread" };
}

async function post(path, data) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  } catch {
    throw { code: "offline" };
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw readError(body);
  return body;
}

export const getPrediction = (person) => post("/predict", person);
export const getWhatIf = (person, changes) => post("/whatif", { person, changes });
