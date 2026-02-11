'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRegions, useSelectedRegions } from '@/hooks/useRegions';
import { useCurrentConditions } from '@/hooks/useWeatherData';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { formatTemperature, formatWindSpeed, formatPrecipitation, formatHumidity } from '@/lib/utils';
export default function ComparePage() {
  const { data: regions } = useRegions();
  const { selectedRegions, toggleRegion, clearSelection, isSelected } = useSelectedRegions();
  const [comparisonVariable, setComparisonVariable] = useState('temperature');

  const variableOptions = [
    { value: 'temperature', label: 'Temperature' },
    { value: 'wind_speed', label: 'Wind Speed' },
    { value: 'precipitation', label: 'Precipitation' },
    { value: 'humidity', label: 'Humidity' },
  ];

  const ComparisonCard = ({ region }: { region: any }) => {
    const { data: conditions, isLoading } = useCurrentConditions(region.id);
    
    const getValue = () => {
      if (!conditions) return 'N/A';
      
      switch (comparisonVariable) {
        case 'temperature':
          return conditions.temperature ? formatTemperature(conditions.temperature.value, conditions.temperature.units) : 'N/A';
        case 'wind_speed':
          return conditions.wind_speed ? formatWindSpeed(conditions.wind_speed.value, conditions.wind_speed.units) : 'N/A';
        case 'precipitation':
          return conditions.precipitation ? formatPrecipitation(conditions.precipitation.value, conditions.precipitation.units) : 'N/A';
        case 'humidity':
          return conditions.humidity ? formatHumidity(conditions.humidity.value) : 'N/A';
        default:
          return 'N/A';
      }
    };

    return (
      <div className="bg-white overflow-hidden shadow rounded-lg">
        <div className="p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-medium text-gray-900">{region.name}</h3>
              <p className="text-sm text-gray-500 capitalize">{region.type.replace('_', ' ')}</p>
              <p className="text-sm text-gray-500">{region.country}</p>
            </div>
            <div className="text-right">
              {isLoading ? (
                <LoadingSpinner size="sm" />
              ) : (
                <div className="text-2xl font-bold text-gray-900">
                  {getValue()}
                </div>
              )}
            </div>
          </div>
          
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <p className="text-xs text-gray-500">Area</p>
              <p className="text-sm font-medium">{region.area ? `${region.area.toLocaleString()} km²` : 'N/A'}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">State</p>
              <p className="text-sm font-medium">{region.metadata?.state_name || region.metadata?.state_abbrev || 'N/A'}</p>
            </div>
          </div>
          
          <div className="flex space-x-2">
            <Link href={`/regions/${region.id}`} className="flex-1">
              <Button variant="outline" size="sm" className="w-full">
                View Details
              </Button>
            </Link>
            <Button 
              variant="ghost" 
              size="sm"
              onClick={() => toggleRegion(region.id)}
            >
              {isSelected(region.id) ? 'Remove' : 'Add'}
            </Button>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white shadow rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">Compare Regions</h1>
        <p className="text-gray-600">
          Compare current weather conditions across different regions side by side.
        </p>
      </div>

      {/* Controls */}
      <div className="bg-white shadow rounded-lg p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <Select
              label="Compare Variable"
              options={variableOptions}
              value={comparisonVariable}
              onChange={(e) => setComparisonVariable(e.target.value)}
            />
          </div>
          <div className="flex items-end">
            <div className="flex space-x-2">
              <Button
                variant="outline"
                size="sm"
                onClick={clearSelection}
                disabled={selectedRegions.length === 0}
              >
                Clear Selection
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={selectedRegions.length < 2}
                onClick={() => {
                  // Navigate to detailed comparison
                  window.location.href = `/query?regions=${selectedRegions.join(',')}&variables=${comparisonVariable}`;
                }}
              >
                Detailed Comparison
              </Button>
            </div>
          </div>
        </div>
      </div>

      {/* Region Selection */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Select Regions to Compare</h2>
        
        {regions && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {regions.regions.map((region) => (
              <ComparisonCard key={region.id} region={region} />
            ))}
          </div>
        )}
      </div>

      {/* Selected Regions Comparison */}
      {selectedRegions.length > 0 && (
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">
            Comparison Results ({selectedRegions.length} regions)
          </h2>
          
          <div className="space-y-4">
            {selectedRegions.map((regionId) => {
              const region = regions?.regions.find(r => r.id === regionId);
              if (!region) return null;
              
              return (
                <div key={regionId} className="border border-gray-200 rounded-lg p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-lg font-medium text-gray-900">{region.name}</h3>
                      <p className="text-sm text-gray-500">{region.country}</p>
                    </div>
                    <div className="text-right">
                      <div className="text-2xl font-bold text-gray-900">
                        {/* This would show the actual comparison value */}
                        {comparisonVariable === 'temperature' ? '72°F' : 'N/A'}
                      </div>
                      <div className="text-sm text-gray-500">
                        {comparisonVariable.replace('_', ' ')}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
