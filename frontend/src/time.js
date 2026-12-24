export const DAY_START = 5;

export function toHours(time) {
  const [hour, minute] = time.split(":").map(Number);
  const value = hour + minute / 60;
  return value < DAY_START ? value + 24 : value;
}

export function toTime(value) {
  const minutes = Math.round(value * 60) % 1440;
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;
}
