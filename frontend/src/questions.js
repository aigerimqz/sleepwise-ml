export const START_ANSWERS = {
  sex: "",
  age: 21,
  height_cm: 168,
  weight_kg: 62,
  first_meal: "09:00",
  last_meal: "20:00",
  meals_per_day: 4,
  coffee_cups: 1,
  tea_cups: 1,
  last_caffeine: "16:00",
  alcohol_drinks: 0,
  moderate_min_week: 90,
  vigorous_min_week: 0,
  sitting_hours_day: 8,
};

export const EXAMPLE = {
  sex: "female",
  age: 21,
  height_cm: 165,
  weight_kg: 58,
  first_meal: "09:00",
  last_meal: "22:30",
  meals_per_day: 4,
  coffee_cups: 2,
  tea_cups: 0,
  last_caffeine: "18:00",
  alcohol_drinks: 0,
  moderate_min_week: 60,
  vigorous_min_week: 0,
  sitting_hours_day: 9,
};

export const hasCaffeine = (a) => Number(a.coffee_cups) + Number(a.tea_cups) > 0;

const QUESTIONS = [
  {
    id: "sex",
    kind: "choice",
    field: "sex",
    options: ["female", "male"],
  },
  {
    id: "age",
    fields: [{ name: "age", min: 18, max: 60, step: 1 }],
  },
  {
    id: "body",
    fields: [
      { name: "height_cm", min: 130, max: 220, step: 1 },
      { name: "weight_kg", min: 35, max: 250, step: 1 },
    ],
  },
  {
    id: "first-meal",
    kind: "time",
    field: "first_meal",
  },
  {
    id: "last-meal",
    kind: "time",
    field: "last_meal",
  },
  {
    id: "meals",
    fields: [{ name: "meals_per_day", min: 1, max: 15, step: 1 }],
  },
  {
    id: "caffeine",
    fields: [
      { name: "coffee_cups", min: 0, max: 10, step: 0.5 },
      { name: "tea_cups", min: 0, max: 10, step: 0.5 },
    ],
  },
  {
    id: "last-caffeine",
    kind: "time",
    field: "last_caffeine",
    show: hasCaffeine,
  },
  {
    id: "alcohol",
    fields: [{ name: "alcohol_drinks", min: 0, max: 10, step: 0.5 }],
  },
  {
    id: "activity",
    fields: [
      { name: "moderate_min_week", min: 0, max: 2000, step: 30 },
      { name: "vigorous_min_week", min: 0, max: 1000, step: 30 },
    ],
  },
  {
    id: "sitting",
    fields: [{ name: "sitting_hours_day", min: 0, max: 18, step: 0.5 }],
  },
];

export const visibleQuestions = (answers) => QUESTIONS.filter((q) => !q.show || q.show(answers));

export function toPerson(answers) {
  return Object.fromEntries(
    Object.entries(answers).map(([key, value]) => [
      key,
      ["sex", "first_meal", "last_meal", "last_caffeine"].includes(key) ? value : Number(value),
    ])
  );
}
