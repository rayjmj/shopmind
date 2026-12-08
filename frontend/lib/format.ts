export function formatCurrency(value: number): string {
  return new Intl.NumberFormat("zh-CN", {
    style: "currency",
    currency: "CNY",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(date);
}

export function formatAttr(value: unknown): string {
  if (Array.isArray(value)) return value.join(" / ");
  if (typeof value === "boolean") return value ? "是" : "否";
  return String(value);
}

const ORDER_STATUS: Record<string, string> = {
  pending: "待付款",
  paid: "待发货",
  shipped: "运输中",
  delivered: "已完成",
  cancelled: "已取消",
  refunded: "已退款",
};

export function orderStatusLabel(status: string): string {
  return ORDER_STATUS[status] ?? status;
}
