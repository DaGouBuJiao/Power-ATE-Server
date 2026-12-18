export function pdNumber(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value !== 'string' || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim())) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}
export function requirePdInteger(context, value, min, max, label, step = 1) {
  const number = pdNumber(value);
  if (number !== null && Number.isInteger(number) && number >= min && number <= max && number % step === 0) return number;
  context.requestError.value = `${label}须为 ${min}–${max} 范围内的整数${step > 1 ? `，步进 ${step}` : ''}`;
  return null;
}
