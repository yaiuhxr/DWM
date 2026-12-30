export interface User {
  id: string
  email: string
  full_name: string
  role: string
  active_dataset_id: string | null
  created_at: string
}

export interface Dataset {
  id: string
  name: string
  description: string | null
  source_filename: string | null
  is_synthetic: boolean
  status: string
  row_count: number
  raw_row_count: number
  duplicate_count: number
  invalid_row_count: number
  unique_customers: number
  unique_orders: number
  unique_brands: number
  date_min: string | null
  date_max: string | null
  currency: string
  quality_report: QualityReport | null
  data_version: number
  created_at: string
}

export interface QualityReport {
  raw_row_count: number
  valid_row_count: number
  duplicate_count: number
  invalid_row_count: number
  invalid_reasons: Record<string, number>
  missing_values_detected: Record<string, number>
  imputed_values: Record<string, number>
  matched_columns: Record<string, string>
  unmatched_columns: string[]
  unique_customers: number
  unique_orders: number
  unique_brands: number
  unique_products: number
  date_min: string
  date_max: string
  total_net_revenue: number
  total_profit: number
  status_breakdown: Record<string, number>
  quality_score: number
  warnings: string[]
}

export interface FilterOptions {
  dataset_id: string
  dataset_name: string
  is_synthetic: boolean
  date_min: string | null
  date_max: string | null
  brands: string[]
  states: string[]
  categories: string[]
  platforms: string[]
  colours: string[]
  sizes: string[]
  segments: string[]
}

export interface TrendPoint {
  period: string
  revenue: number
  profit: number
  orders: number
  units: number
}

export interface OverviewResponse {
  dataset: { id: string; name: string; is_synthetic: boolean; currency: string; row_count: number }
  kpis: {
    total_revenue: number
    total_profit: number
    profit_margin_pct: number
    total_customers: number
    total_orders: number
    completed_orders: number
    average_order_value: number
    total_products_sold: number
    repeat_purchase_rate_pct: number
    return_rate_pct: number
    best_performing_brand: string
    best_brand_revenue: number
    revenue_growth_pct: number
    revenue_growth_label: string
  }
  trends: { daily: TrendPoint[]; monthly: TrendPoint[]; yearly: TrendPoint[] }
  brand_comparison: { brand_name: string; revenue: number; profit: number; units: number; orders: number; share_pct: number }[]
  segment_distribution: { segment_name: string; customers: number; customer_share_pct: number; revenue: number; revenue_share_pct: number; profit: number; color: string }[]
  top_products: { product_id: string; product_name: string; brand_name: string; tshirt_category: string; revenue: number; profit: number; units: number }[]
  geo_sales: { state: string; revenue: number; profit: number; orders: number; customers: number; share_pct: number }[]
  payment_distribution: { payment_method: string; orders: number; revenue: number; share_pct: number }[]
  category_performance: { category: string; revenue: number; profit: number; margin_pct: number; units: number; return_rate_pct: number }[]
  customer_acquisition: { period: string; new_customers: number; cumulative: number }[]
  has_ml_model: boolean
}

export interface ClusterProfile {
  cluster_id: number
  segment_name: string
  description: string
  color: string
  customer_count: number
  customer_share_pct: number
  total_revenue: number
  revenue_share_pct: number
  total_profit: number
  profit_share_pct: number
  avg_recency_days: number
  avg_frequency: number
  avg_monetary: number
  avg_order_value: number
  top_brand: string
  top_category: string
  top_state: string
  recommended_action: string
}

export interface MLModelData {
  id: string
  dataset_id: string
  version: number
  algorithm: string
  is_active: boolean
  status: string
  selected_k: number
  recommended_k: number
  k_mode: string
  outlier_method: string
  random_state: number
  n_init: number
  max_iter: number
  inertia: number
  silhouette_score: number
  calinski_harabasz: number
  davies_bouldin: number
  iterations_run: number
  training_time_ms: number
  customer_count: number
  reference_date: string | null
  scaler_params: { features: string[]; mean: number[]; scale: number[]; pca_explained_variance_ratio: number[] } | null
  elbow_data: { k: number; inertia: number; silhouette: number; calinski_harabasz: number; davies_bouldin: number }[]
  centroids: { cluster_id: number; segment_name: string; color: string; recency_days: number; frequency: number; monetary: number; recency_scaled: number; frequency_scaled: number; monetary_scaled: number }[]
  cluster_profiles: ClusterProfile[]
  preprocessing_summary: Record<string, any>
  created_at: string
}

export interface ScatterPoint {
  customer_id: string
  cluster_id: number
  segment_name: string
  color: string
  recency_days: number
  frequency: number
  monetary: number
  recency_scaled: number
  frequency_scaled: number
  monetary_scaled: number
  pca_x: number
  pca_y: number
  rfm_score: string
  preferred_brand: string
  state: string
  distance_to_centroid: number
}

export interface InsightItem {
  id: string
  category: string
  severity: 'positive' | 'opportunity' | 'warning' | 'info'
  title: string
  description: string
  evidence: { label: string; value: string }[]
  recommendation: string
  epistemic_note: string
}

export interface BackgroundJob {
  id: string
  dataset_id: string | null
  job_type: string
  title: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress: number
  stage_message: string | null
  result: Record<string, any> | null
  error_message: string | null
  created_at: string
  completed_at: string | null
}

export interface ReportRecord {
  id: string
  dataset_id: string | null
  title: string
  template_id: string
  export_format: string
  orientation: string
  theme: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress: number
  file_name: string | null
  file_size_bytes: number
  page_count: number
  qa_summary: Record<string, any> | null
  error_message: string | null
  created_at: string
  completed_at: string | null
}
