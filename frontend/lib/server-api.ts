import { cookies } from "next/headers";

import type {
  AnalyticsOverview,
  Category,
  Order,
  Product,
  ProductList,
} from "@/lib/types";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8001";

/** Server Component 直接访问后端，并手动转发会话 Cookie。 */
export async function serverFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T | null> {
  try {
    const cookieStore = await cookies();
    const headers = new Headers(init.headers);
    const cookieHeader = cookieStore
      .getAll()
      .map((item) => `${item.name}=${item.value}`)
      .join("; ");
    if (cookieHeader) {
      headers.set("cookie", cookieHeader);
    }
    const res = await fetch(`${BACKEND_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export function getProducts(params: URLSearchParams): Promise<ProductList | null> {
  return serverFetch<ProductList>(`/products?${params.toString()}`);
}

export function getProduct(id: string): Promise<Product | null> {
  return serverFetch<Product>(`/products/${encodeURIComponent(id)}`);
}

export function getCategories(): Promise<Category[] | null> {
  return serverFetch<Category[]>("/categories");
}

export function getOrders(): Promise<Order[] | null> {
  return serverFetch<Order[]>("/orders");
}

export function getOrder(id: string): Promise<Order | null> {
  return serverFetch<Order>(`/orders/${encodeURIComponent(id)}`);
}

export function getAnalyticsOverview(
  days = 30,
): Promise<AnalyticsOverview | null> {
  return serverFetch<AnalyticsOverview>(`/analytics/overview?days=${days}`);
}
