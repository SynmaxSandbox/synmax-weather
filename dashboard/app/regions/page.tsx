'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRegions, useRegionFilters } from '@/hooks/useRegions';
import { useCurrentConditions } from '@/hooks/useWeatherData';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { formatTemperature, formatWindSpeed, formatPrecipitation } from '@/lib/utils';

export default function RegionsPage() {
  const { filters, updateFilter } = useRegionFilters();
  const { data: regions, isLoading } = useRegions(filters.regionType || undefined, filters.country || undefined);
  
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');

  const regionTypeOptions = [
    { value: '', label: 'All Types' },
    { value: 'synmax_sub_region', label: 'SynMax Sub-Region' },
    { value: 'metropolitan', label: 'Metropolitan' },
    { value: 'trading_hub', label: 'Trading Hub' },
    { value: 'port', label: 'Port' },
    { value: 'custom', label: 'Custom' },
  ];

  const countryOptions = [
    { value: '', label: 'All Countries' },
    { value: 'US', label: 'United States' },
  ];

  const RegionCard = ({ region }: { region: any }) => {
    const { data: conditions, isLoading: conditionsLoading } = useCurrentConditions(region.id);
    
    return (
      <div className="bg-white overflow-hidden shadow rounded-lg hover:shadow-md transition-shadow">
        <div className="p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-medium text-gray-900">{region.name}</h3>
              <p className="text-sm text-gray-500 capitalize">{region.type.replace('_', ' ')}</p>
              <p className="text-sm text-gray-500">{region.country}</p>
            </div>
            <div className="text-right">
              {conditionsLoading ? (
                <LoadingSpinner size="sm" />
              ) : conditions ? (
                <div>
                  <div className="text-2xl font-bold text-gray-900">
                    {formatTemperature(conditions.temperature?.value || 0, conditions.temperature?.units || 'F')}
                  </div>
                  <div className="text-sm text-gray-500">
                    {conditions.wind_speed && formatWindSpeed(conditions.wind_speed.value, conditions.wind_speed.units)}
                  </div>
                  <div className="text-sm text-gray-500">
                    {conditions.precipitation && formatPrecipitation(conditions.precipitation.value, conditions.precipitation.units)}
                  </div>
                </div>
              ) : (
                <div className="text-sm text-gray-400">No data</div>
              )}
            </div>
          </div>
          
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <p className="text-xs text-gray-500">Area</p>
              <p className="text-sm font-medium">
                {region.area ? `${region.area.toLocaleString()} km²` :
                 region.metadata?.area_km2 ? `${region.metadata.area_km2.toLocaleString()} km²` : 'N/A'}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500">State</p>
              <p className="text-sm font-medium">{region.metadata?.state_name || region.metadata?.state_abbrev || 'N/A'}</p>
            </div>
          </div>
          
          <div className="flex space-x-2">
            <Link href={`/regions/${region.id}`} className="flex-1">
              <Button variant="primary" size="sm" className="w-full">
                View Details
              </Button>
            </Link>
            <Button variant="outline" size="sm">
              Compare
            </Button>
          </div>
        </div>
      </div>
    );
  };

  const RegionListItem = ({ region }: { region: any }) => {
    const { data: conditions, isLoading: conditionsLoading } = useCurrentConditions(region.id);
    
    return (
      <div className="bg-white border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow">
        <div className="flex items-center justify-between">
          <div className="flex-1">
            <div className="flex items-center space-x-4">
              <div>
                <h3 className="text-lg font-medium text-gray-900">{region.name}</h3>
                <p className="text-sm text-gray-500 capitalize">{region.type.replace('_', ' ')} • {region.country}</p>
              </div>
              <div className="text-sm text-gray-500">
                <p>{region.area ? `${region.area.toLocaleString()} km²` :
                   region.metadata?.area_km2 ? `${Math.round(region.metadata.area_km2).toLocaleString()} km²` : ''}</p>
                <p>{region.metadata?.state_name || region.metadata?.state_abbrev || ''}</p>
              </div>
            </div>
          </div>
          
          <div className="flex items-center space-x-4">
            {conditionsLoading ? (
              <LoadingSpinner size="sm" />
            ) : conditions ? (
              <div className="text-right">
                <div className="text-xl font-bold text-gray-900">
                  {formatTemperature(conditions.temperature?.value || 0, conditions.temperature?.units || 'F')}
                </div>
                <div className="text-sm text-gray-500">
                  {conditions.wind_speed && formatWindSpeed(conditions.wind_speed.value, conditions.wind_speed.units)}
                </div>
              </div>
            ) : (
              <div className="text-sm text-gray-400">No data</div>
            )}
            
            <div className="flex space-x-2">
              <Link href={`/regions/${region.id}`}>
                <Button variant="outline" size="sm">
                  View
                </Button>
              </Link>
              <Button variant="ghost" size="sm">
                Compare
              </Button>
            </div>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Regions</h1>
          <p className="text-gray-600">Explore weather data for different geographic regions</p>
        </div>
        <div className="flex items-center space-x-2">
          <Button
            variant={viewMode === 'grid' ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setViewMode('grid')}
          >
            Grid
          </Button>
          <Button
            variant={viewMode === 'list' ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setViewMode('list')}
          >
            List
          </Button>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white shadow rounded-lg p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <Select
              label="Region Type"
              options={regionTypeOptions}
              value={filters.regionType}
              onChange={(e) => updateFilter('regionType', e.target.value)}
            />
          </div>
          <div>
            <Select
              label="Country"
              options={countryOptions}
              value={filters.country}
              onChange={(e) => updateFilter('country', e.target.value)}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Search
            </label>
            <input
              type="text"
              placeholder="Search regions..."
              className="block w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              value={filters.search}
              onChange={(e) => updateFilter('search', e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Results */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-medium text-gray-900">
            {isLoading ? 'Loading regions...' : `${regions?.total || 0} regions found`}
          </h2>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="bg-white overflow-hidden shadow rounded-lg p-6">
                <div className="animate-pulse">
                  <div className="h-4 bg-gray-200 rounded w-3/4 mb-2"></div>
                  <div className="h-3 bg-gray-200 rounded w-1/2 mb-4"></div>
                  <div className="h-8 bg-gray-200 rounded"></div>
                </div>
              </div>
            ))}
          </div>
        ) : regions && regions.regions.length > 0 ? (
          <div className={
            viewMode === 'grid' 
              ? 'grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3'
              : 'space-y-4'
          }>
            {regions.regions
              .filter(region => 
                !filters.search || 
                region.name.toLowerCase().includes(filters.search.toLowerCase()) ||
                region.country.toLowerCase().includes(filters.search.toLowerCase())
              )
              .map((region) => (
                viewMode === 'grid' ? (
                  <RegionCard key={region.id} region={region} />
                ) : (
                  <RegionListItem key={region.id} region={region} />
                )
              ))}
          </div>
        ) : (
          <div className="text-center py-12">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            <h3 className="mt-2 text-sm font-medium text-gray-900">No regions found</h3>
            <p className="mt-1 text-sm text-gray-500">Try adjusting your filters or search terms.</p>
          </div>
        )}
      </div>
    </div>
  );
}
