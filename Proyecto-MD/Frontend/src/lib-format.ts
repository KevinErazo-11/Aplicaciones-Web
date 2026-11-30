const money = new Intl.NumberFormat("es-EC", { style: "currency", currency: "USD" });
const date = new Intl.DateTimeFormat("es-EC", { dateStyle: "medium", timeZone: "UTC" });
const localDate = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Guayaquil" });

const cantidad = new Intl.NumberFormat("es-EC", { maximumFractionDigits: 4 });
const costoUnitario = new Intl.NumberFormat("es-EC", {
  style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 4,
});
export function formatQuantity(value: string | number) {
  return cantidad.format(Number(value));
}
export function formatUnitCost(value: string | number) {
  return costoUnitario.format(Number(value));
}

export function formatUsd(value: string | number) {
  return money.format(Number(value));
}

export function formatDateOnly(value: string) {
  return date.format(new Date(`${value}T00:00:00Z`));
}

export function ecuadorToday() {
  return localDate.format(new Date());
}
