export type Citation = {
  source: string;
  ref?: string | null;
  title?: string | null;
  snippet?: string | null;
};

export type FindingType = "product" | "order" | "policy" | "metric" | "chart";

export type Finding = {
  type: FindingType;
  title: string;
  data: Record<string, unknown>;
};

export type PendingAction = {
  id?: string | null;
  action: string;
  payload: Record<string, unknown>;
  requires_approval: boolean;
};

export type ToolCallTrace = {
  tool: string;
  args: Record<string, unknown>;
  status: "ok" | "error";
  latency_ms: number;
  result_summary: string;
};

export type Approval = {
  id: string;
  user_id: string;
  session_id: string;
  action: string;
  payload: Record<string, unknown>;
  status: string;
  result: Record<string, unknown> | null;
  created_at: string | null;
  decided_at: string | null;
};

export type ChatResult = {
  answer: string;
  session_id: string;
  agent: string;
  intent: string;
  citations: Citation[];
  findings: Finding[];
  pending_action: PendingAction | null;
  requires_approval: boolean;
  handoff: string[];
  confidence: number;
  handoff_suggested?: boolean;
  tool_trace?: ToolCallTrace[];
  error_code?: string | null;
  error_message?: string | null;
};

export type ChatContext = {
  page?: "home" | "product" | "order" | "ops";
  product_id?: string;
  order_id?: string;
};

export type ChatMessageView = {
  role: string;
  content: string;
};

export type ChatState = {
  session_id: string;
  has_state: boolean;
  next: string[];
  request: Record<string, unknown> | null;
  messages: ChatMessageView[];
  final: ChatResult | null;
};

export type ChatResume = ChatResult & {
  resumed: boolean;
};

export type Me = {
  sub: string;
  name: string;
  email: string | null;
  role: string;
  customer_id: string | null;
};

export type Product = {
  id: string;
  title: string;
  brand: string;
  category: string;
  price: number;
  stock: number;
  attrs: Record<string, unknown>;
  description: string;
  image_url?: string | null;
};

export type ProductList = {
  items: Product[];
  total: number;
  page: number;
  page_size: number;
};

export type Category = {
  name: string;
  count: number;
};

export type OrderItem = {
  product_id: string;
  title?: string | null;
  quantity: number;
  unit_price: number;
};

export type Shipment = {
  carrier: string;
  tracking_no: string;
  status: string;
};

export type Order = {
  id: string;
  status: string;
  total_amount: number;
  created_at: string;
  items: OrderItem[];
  shipment?: Shipment | null;
};

export type AnalyticsSummary = {
  days: number;
  gmv: number;
  orders: number;
  avg_order_value: number;
};

export type AnalyticsOverview = {
  summary: AnalyticsSummary;
  categories: { category: string; gmv: number }[];
  refunds: {
    days: number;
    refund_tickets: number;
    orders: number;
    refund_rate: number;
  };
  trend: { date: string; gmv: number }[];
};

export type SupportHandoffResponse = {
  ticket_id: string;
  status: string;
  queue_position: number;
  message: string;
};
