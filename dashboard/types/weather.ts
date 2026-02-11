// Weather data types matching the weather-data API structure

export interface WeatherDataPoint {
  timestamp: string;
  region_id?: string;
  region_name?: string;
  variable: string;
  mean: number;
  median: number;
  variance: number;
  units: string;
  valid_points?: number;
  total_points?: number;
  coverage_percentage: number;
}

export interface WeatherDataResponse {
  query_info: {
    start_date: string;
    end_date: string;
    region_id: string;
    variables: string[];
    frequency?: string;
  };
  region_info: {
    id: string;
    name: string;
    type: string;
    country: string;
    area?: number;
    centroid?: number[];
    bounds?: number[];
    geometry?: any;
    metadata?: Record<string, any>;
  };
  data: WeatherDataPoint[];
  summary: {
    total_timestamps: number;
    total_data_points?: number;
    variables_processed?: string[];
    variables?: string[];
    data_coverage?: number;
    date_range?: {
      start: string;
      end: string;
    };
    statistics_by_variable?: Record<string, {
      mean_of_means: number;
      mean_of_medians: number;
      mean_of_variances: number;
      units: string;
      data_points: number;
    }>;
  };
  metadata?: {
    query_time: string;
    engine_version: string;
    data_source: string;
    cache_hit?: boolean;
  };
}

export interface RegionInfo {
  id: string;
  name: string;
  type: 'metropolitan' | 'trading_hub' | 'port' | 'synmax_sub_region' | 'custom' | string;
  country: string;
  // Geometry (optional - only included when include_geometry=true)
  geometry?: {
    type: string;
    coordinates: any;
  };
  // Metadata from backend
  metadata?: {
    state_abbrev?: string;
    state_name?: string;
    population?: number;
    area_km2?: number;
    source?: string;
    gcs_loaded?: boolean;
    hub_type?: string;
    port_type?: string;
    description?: string;
    [key: string]: any;
  };
  // Legacy fields for backward compatibility with mock data
  area?: number;
  centroid?: number[]; // [longitude, latitude]
  bounds?: number[]; // [min_lon, min_lat, max_lon, max_lat]
  description?: string;
  population?: number;
  timezone?: string;
}

export interface RegionListResponse {
  regions: RegionInfo[];
  total: number;
  region_type?: string;
  country?: string;
}

export interface CurrentConditions {
  region_id: string;
  timestamp: string;
  temperature?: {
    value: number;
    units: string;
  };
  wind_speed?: {
    value: number;
    units: string;
  };
  wind_direction?: {
    value: number; // degrees
    units: string;
  };
  precipitation?: {
    value: number;
    units: string;
  };
  humidity?: {
    value: number;
    units: string;
  };
  pressure?: {
    value: number;
    units: string;
  };
  cloud_cover?: {
    value: number;
    units: string;
  };
}

export interface QueryRequest {
  region_ids: string[];
  variables: string[];
  start_date: string;
  end_date: string;
  frequency: 'hourly' | 'daily' | 'weekly' | 'monthly';
}

export interface WeatherVariable {
  id: string;
  name: string;
  units: string;
  description: string;
  category: 'temperature' | 'wind' | 'precipitation' | 'pressure' | 'humidity' | 'cloud';
}

export interface DashboardStats {
  total_regions: number;
  total_data_points: number;
  data_coverage_percentage: number;
  last_update: string;
  active_connections: number;
}

export interface WebSocketMessage {
  type: 'data_update' | 'connection_status' | 'error';
  payload: any;
  timestamp: string;
}

export interface ConnectionStatus {
  connected: boolean;
  reconnecting: boolean;
  last_connected?: string;
  error?: string;
}
