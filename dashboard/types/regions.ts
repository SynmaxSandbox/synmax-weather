// Region-specific types

export interface RegionBounds {
  min_longitude: number;
  min_latitude: number;
  max_longitude: number;
  max_latitude: number;
}

export interface RegionCentroid {
  longitude: number;
  latitude: number;
}

export interface RegionArea {
  area_km2: number;
}

export interface RegionFilter {
  region_type?: string;
  country?: string;
  search?: string;
}

export interface RegionStatistics {
  total_regions: number;
  regions_by_type: Record<string, number>;
  regions_by_country: Record<string, number>;
  total_area_km2: number;
  average_area_km2: number;
}

export interface PointInRegionRequest {
  longitude: number;
  latitude: number;
  region_id?: string;
}

export interface PointInRegionResponse {
  longitude: number;
  latitude: number;
  region_id?: string;
  is_in_region?: boolean;
  containing_regions?: Array<{
    id: string;
    name: string;
    type: string;
  }>;
  count?: number;
}

// Map-specific types for Deck.gl
export interface RegionPolygon {
  id: string;
  name: string;
  type: string;
  country: string;
  coordinates: number[][][]; // GeoJSON polygon coordinates
  properties: {
    area: number;
    centroid: [number, number];
  };
}

export interface MapViewState {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch?: number;
  bearing?: number;
}

export interface MapInteractionState {
  hoveredRegion?: string;
  selectedRegions: string[];
  isSelecting: boolean;
}
