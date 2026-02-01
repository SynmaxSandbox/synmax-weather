'use client';

import { useState, useEffect, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { weatherApiClient } from '@/lib/api-client';
import { RegionListResponse, RegionInfo } from '@/types/weather';

export function useRegions(regionType?: string, country?: string) {
  return useQuery({
    queryKey: ['regions', regionType, country],
    queryFn: () => weatherApiClient.getRegions(regionType, country),
    staleTime: 5 * 60 * 1000, // 5 minutes
    cacheTime: 10 * 60 * 1000, // 10 minutes
  });
}

export function useRegion(regionId: string) {
  return useQuery({
    queryKey: ['region', regionId],
    queryFn: () => weatherApiClient.getRegion(regionId),
    enabled: !!regionId,
    staleTime: 5 * 60 * 1000,
    cacheTime: 10 * 60 * 1000,
  });
}

export function useRegionBounds(regionId: string) {
  return useQuery({
    queryKey: ['region-bounds', regionId],
    queryFn: () => weatherApiClient.getRegionBounds(regionId),
    enabled: !!regionId,
    staleTime: 10 * 60 * 1000, // 10 minutes
    cacheTime: 30 * 60 * 1000, // 30 minutes
  });
}

export function useRegionCentroid(regionId: string) {
  return useQuery({
    queryKey: ['region-centroid', regionId],
    queryFn: () => weatherApiClient.getRegionCentroid(regionId),
    enabled: !!regionId,
    staleTime: 10 * 60 * 1000,
    cacheTime: 30 * 60 * 1000,
  });
}

export function useRegionArea(regionId: string) {
  return useQuery({
    queryKey: ['region-area', regionId],
    queryFn: () => weatherApiClient.getRegionArea(regionId),
    enabled: !!regionId,
    staleTime: 10 * 60 * 1000,
    cacheTime: 30 * 60 * 1000,
  });
}

export function usePointInRegion(longitude: number, latitude: number, regionId?: string) {
  return useQuery({
    queryKey: ['point-in-region', longitude, latitude, regionId],
    queryFn: () => weatherApiClient.checkPointInRegion(longitude, latitude, regionId),
    enabled: longitude !== undefined && latitude !== undefined,
    staleTime: 5 * 60 * 1000,
    cacheTime: 10 * 60 * 1000,
  });
}

export function useRegionStatistics() {
  return useQuery({
    queryKey: ['region-statistics'],
    queryFn: () => weatherApiClient.getRegionStatistics(),
    staleTime: 10 * 60 * 1000,
    cacheTime: 30 * 60 * 1000,
  });
}

// Hook for managing region filters
export function useRegionFilters() {
  const [filters, setFilters] = useState({
    regionType: '',
    country: '',
    search: '',
  });

  const updateFilter = useCallback((key: keyof typeof filters, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  }, []);

  const clearFilters = useCallback(() => {
    setFilters({
      regionType: '',
      country: '',
      search: '',
    });
  }, []);

  return {
    filters,
    updateFilter,
    clearFilters,
  };
}

// Hook for managing selected regions
export function useSelectedRegions() {
  const [selectedRegions, setSelectedRegions] = useState<string[]>([]);

  const toggleRegion = useCallback((regionId: string) => {
    setSelectedRegions(prev => 
      prev.includes(regionId) 
        ? prev.filter(id => id !== regionId)
        : [...prev, regionId]
    );
  }, []);

  const selectRegion = useCallback((regionId: string) => {
    setSelectedRegions(prev => 
      prev.includes(regionId) ? prev : [...prev, regionId]
    );
  }, []);

  const deselectRegion = useCallback((regionId: string) => {
    setSelectedRegions(prev => prev.filter(id => id !== regionId));
  }, []);

  const clearSelection = useCallback(() => {
    setSelectedRegions([]);
  }, []);

  const selectAll = useCallback((regionIds: string[]) => {
    setSelectedRegions(regionIds);
  }, []);

  return {
    selectedRegions,
    toggleRegion,
    selectRegion,
    deselectRegion,
    clearSelection,
    selectAll,
    isSelected: (regionId: string) => selectedRegions.includes(regionId),
  };
}
