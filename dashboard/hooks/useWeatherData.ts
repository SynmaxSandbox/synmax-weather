'use client';

import { useState, useEffect, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { weatherApiClient } from '@/lib/api-client';
import { WeatherDataResponse, CurrentConditions, QueryRequest } from '@/types/weather';

export function useWeatherData(request: QueryRequest) {
  return useQuery({
    queryKey: ['weather-data', request],
    queryFn: () => weatherApiClient.getWeatherData(request),
    enabled: request.region_ids.length > 0 && request.variables.length > 0,
    staleTime: 2 * 60 * 1000, // 2 minutes
    cacheTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useCurrentConditions(regionId: string) {
  return useQuery({
    queryKey: ['current-conditions', regionId],
    queryFn: () => weatherApiClient.getCurrentConditions(regionId),
    enabled: !!regionId,
    staleTime: 30 * 1000, // 30 seconds
    cacheTime: 2 * 60 * 1000, // 2 minutes
    refetchInterval: 60 * 1000, // Refetch every minute
  });
}

// Hook for managing weather query parameters
export function useWeatherQuery() {
  const [query, setQuery] = useState<QueryRequest>({
    region_ids: [],
    variables: ['temperature'],
    start_date: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
    frequency: 'hourly',
  });

  const updateQuery = useCallback((updates: Partial<QueryRequest>) => {
    setQuery(prev => ({ ...prev, ...updates }));
  }, []);

  const resetQuery = useCallback(() => {
    setQuery({
      region_ids: [],
      variables: ['temperature'],
      start_date: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
      end_date: new Date().toISOString().split('T')[0],
      frequency: 'hourly',
    });
  }, []);

  const addRegion = useCallback((regionId: string) => {
    setQuery(prev => ({
      ...prev,
      region_ids: prev.region_ids.includes(regionId) 
        ? prev.region_ids 
        : [...prev.region_ids, regionId]
    }));
  }, []);

  const removeRegion = useCallback((regionId: string) => {
    setQuery(prev => ({
      ...prev,
      region_ids: prev.region_ids.filter(id => id !== regionId)
    }));
  }, []);

  const setRegions = useCallback((regionIds: string[]) => {
    setQuery(prev => ({ ...prev, region_ids: regionIds }));
  }, []);

  const addVariable = useCallback((variable: string) => {
    setQuery(prev => ({
      ...prev,
      variables: prev.variables.includes(variable) 
        ? prev.variables 
        : [...prev.variables, variable]
    }));
  }, []);

  const removeVariable = useCallback((variable: string) => {
    setQuery(prev => ({
      ...prev,
      variables: prev.variables.filter(v => v !== variable)
    }));
  }, []);

  const setVariables = useCallback((variables: string[]) => {
    setQuery(prev => ({ ...prev, variables }));
  }, []);

  const setDateRange = useCallback((startDate: string, endDate: string) => {
    setQuery(prev => ({ 
      ...prev, 
      start_date: startDate, 
      end_date: endDate 
    }));
  }, []);

  const setFrequency = useCallback((frequency: QueryRequest['frequency']) => {
    setQuery(prev => ({ ...prev, frequency }));
  }, []);

  return {
    query,
    updateQuery,
    resetQuery,
    addRegion,
    removeRegion,
    setRegions,
    addVariable,
    removeVariable,
    setVariables,
    setDateRange,
    setFrequency,
    isValid: query.region_ids.length > 0 && query.variables.length > 0,
  };
}

// Hook for managing weather variables
export function useWeatherVariables() {
  const variables = [
    { id: 'temperature', name: 'Temperature', units: '°F', category: 'temperature' as const },
    { id: 'wind_speed', name: 'Wind Speed', units: 'mph', category: 'wind' as const },
    { id: 'wind_direction', name: 'Wind Direction', units: 'degrees', category: 'wind' as const },
    { id: 'precipitation', name: 'Precipitation', units: 'in', category: 'precipitation' as const },
    { id: 'humidity', name: 'Humidity', units: '%', category: 'humidity' as const },
    { id: 'pressure', name: 'Pressure', units: 'hPa', category: 'pressure' as const },
    { id: 'cloud_cover', name: 'Cloud Cover', units: '%', category: 'cloud' as const },
  ];

  const getVariableById = useCallback((id: string) => {
    return variables.find(v => v.id === id);
  }, [variables]);

  const getVariablesByCategory = useCallback((category: string) => {
    return variables.filter(v => v.category === category);
  }, [variables]);

  return {
    variables,
    getVariableById,
    getVariablesByCategory,
  };
}

// Hook for managing query history
export function useQueryHistory() {
  const [history, setHistory] = useState<QueryRequest[]>([]);

  useEffect(() => {
    const saved = localStorage.getItem('weather-query-history');
    if (saved) {
      try {
        setHistory(JSON.parse(saved));
      } catch (error) {
        console.error('Failed to parse query history:', error);
      }
    }
  }, []);

  const addToHistory = useCallback((query: QueryRequest) => {
    setHistory(prev => {
      const newHistory = [query, ...prev.filter(q => 
        JSON.stringify(q) !== JSON.stringify(query)
      )].slice(0, 10); // Keep only last 10 queries
      
      localStorage.setItem('weather-query-history', JSON.stringify(newHistory));
      return newHistory;
    });
  }, []);

  const clearHistory = useCallback(() => {
    setHistory([]);
    localStorage.removeItem('weather-query-history');
  }, []);

  return {
    history,
    addToHistory,
    clearHistory,
  };
}
