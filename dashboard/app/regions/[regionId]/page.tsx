'use client';

import React, { useState } from 'react';
import { useParams } from 'next/navigation';
import { useRegion, useRegionBounds, useRegionArea } from '@/hooks/useRegions';
import { useCurrentConditions, useWeatherData, useWeatherQuery } from '@/hooks/useWeatherData';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { DateRangePicker } from '@/components/ui/DateRangePicker';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { formatTemperature, formatWindSpeed, formatPrecipitation, formatHumidity, formatPressure, formatDateTime } from '@/lib/utils';

export default function RegionDetailPage() {
  const params = useParams();
  const regionId = params.regionId as string;
  
  const { data: region, isLoading: regionLoading } = useRegion(regionId);
  const { data: bounds } = useRegionBounds(regionId);
  const { data: area } = useRegionArea(regionId);
  const { data: conditions, isLoading: conditionsLoading } = useCurrentConditions(regionId);
  
  const { query, setVariables, setDateRange, isValid } = useWeatherQuery();
  const { data: weatherData, isLoading: weatherLoading } = useWeatherData({
    region_ids: [regionId],
    variables: query.variables,
    start_date: query.start_date,
    end_date: query.end_date,
    frequency: query.frequency,
  });

  const [selectedVariable, setSelectedVariable] = useState('temperature');

  const variableOptions = [
    { value: 'temperature', label: 'Temperature' },
    { value: 'wind_speed', label: 'Wind Speed' },
    { value: 'precipitation', label: 'Precipitation' },
    { value: 'humidity', label: 'Humidity' },
    { value: 'pressure', label: 'Pressure' },
  ];

  const frequencyOptions = [
    { value: 'hourly', label: 'Hourly' },
    { value: 'daily', label: 'Daily' },
    { value: 'weekly', label: 'Weekly' },
    { value: 'monthly', label: 'Monthly' },
  ];

  if (regionLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (!region) {
    return (
      <div className="text-center py-12">
        <h3 className="mt-2 text-sm font-medium text-gray-900">Region not found</h3>
        <p className="mt-1 text-sm text-gray-500">The region you're looking for doesn't exist.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white shadow rounded-lg p-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{region.name}</h1>
            <p className="text-gray-600 capitalize">{region.type.replace('_', ' ')} • {region.country}</p>
            <p className="text-sm text-gray-500">{region.description}</p>
          </div>
          <div className="text-right">
            {conditionsLoading ? (
              <LoadingSpinner size="sm" />
            ) : conditions ? (
              <div>
                <div className="text-3xl font-bold text-gray-900">
                  {formatTemperature(conditions.temperature?.value || 0, conditions.temperature?.units || 'F')}
                </div>
                <div className="text-sm text-gray-500">
                  Last updated: {formatDateTime(conditions.timestamp)}
                </div>
              </div>
            ) : (
              <div className="text-sm text-gray-400">No current data</div>
            )}
          </div>
        </div>
      </div>

      {/* Region Info */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bg-white overflow-hidden shadow rounded-lg p-6">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <svg className="h-6 w-6 text-blue-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
            </div>
            <div className="ml-5 w-0 flex-1">
              <dl>
                <dt className="text-sm font-medium text-gray-500 truncate">Area</dt>
                <dd className="text-lg font-medium text-gray-900">{region.area.toLocaleString()} km²</dd>
              </dl>
            </div>
          </div>
        </div>

        <div className="bg-white overflow-hidden shadow rounded-lg p-6">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <svg className="h-6 w-6 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
              </svg>
            </div>
            <div className="ml-5 w-0 flex-1">
              <dl>
                <dt className="text-sm font-medium text-gray-500 truncate">Population</dt>
                <dd className="text-lg font-medium text-gray-900">{region.population?.toLocaleString() || 'N/A'}</dd>
              </dl>
            </div>
          </div>
        </div>

        <div className="bg-white overflow-hidden shadow rounded-lg p-6">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <svg className="h-6 w-6 text-purple-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <div className="ml-5 w-0 flex-1">
              <dl>
                <dt className="text-sm font-medium text-gray-500 truncate">Timezone</dt>
                <dd className="text-lg font-medium text-gray-900">{region.timezone || 'N/A'}</dd>
              </dl>
            </div>
          </div>
        </div>

        <div className="bg-white overflow-hidden shadow rounded-lg p-6">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <svg className="h-6 w-6 text-yellow-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <div className="ml-5 w-0 flex-1">
              <dl>
                <dt className="text-sm font-medium text-gray-500 truncate">Centroid</dt>
                <dd className="text-lg font-medium text-gray-900">
                  {region.centroid[1].toFixed(2)}°N, {Math.abs(region.centroid[0]).toFixed(2)}°W
                </dd>
              </dl>
            </div>
          </div>
        </div>
      </div>

      {/* Current Conditions */}
      {conditions && (
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Current Conditions</h2>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            {conditions.temperature && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {formatTemperature(conditions.temperature.value, conditions.temperature.units)}
                </div>
                <div className="text-sm text-gray-500">Temperature</div>
              </div>
            )}
            {conditions.wind_speed && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {formatWindSpeed(conditions.wind_speed.value, conditions.wind_speed.units)}
                </div>
                <div className="text-sm text-gray-500">Wind Speed</div>
              </div>
            )}
            {conditions.precipitation && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {formatPrecipitation(conditions.precipitation.value, conditions.precipitation.units)}
                </div>
                <div className="text-sm text-gray-500">Precipitation</div>
              </div>
            )}
            {conditions.humidity && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {formatHumidity(conditions.humidity.value)}
                </div>
                <div className="text-sm text-gray-500">Humidity</div>
              </div>
            )}
            {conditions.pressure && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {formatPressure(conditions.pressure.value, conditions.pressure.units)}
                </div>
                <div className="text-sm text-gray-500">Pressure</div>
              </div>
            )}
            {conditions.cloud_cover && (
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {conditions.cloud_cover.value}%
                </div>
                <div className="text-sm text-gray-500">Cloud Cover</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Historical Data */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Historical Data</h2>
        
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 mb-6">
          <div>
            <Select
              label="Variable"
              options={variableOptions}
              value={selectedVariable}
              onChange={(e) => {
                setSelectedVariable(e.target.value);
                setVariables([e.target.value]);
              }}
            />
          </div>
          <div>
            <Select
              label="Frequency"
              options={frequencyOptions}
              value={query.frequency}
              onChange={(e) => query.setFrequency(e.target.value as any)}
            />
          </div>
          <div>
            <DateRangePicker
              label="Date Range"
              value={{
                start: new Date(query.start_date),
                end: new Date(query.end_date),
              }}
              onChange={(range) => setDateRange(
                range.start.toISOString().split('T')[0],
                range.end.toISOString().split('T')[0]
              )}
            />
          </div>
        </div>

        {weatherLoading ? (
          <div className="flex items-center justify-center h-64">
            <LoadingSpinner size="lg" />
          </div>
        ) : weatherData && weatherData.data.length > 0 ? (
          <div>
            <div className="mb-4">
              <h3 className="text-md font-medium text-gray-900">Data Summary</h3>
              <p className="text-sm text-gray-500">
                {weatherData.summary.total_data_points} data points from {weatherData.summary.total_timestamps} timestamps
              </p>
              <p className="text-sm text-gray-500">
                Coverage: {weatherData.summary.data_coverage.toFixed(1)}%
              </p>
            </div>
            
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Timestamp
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Mean
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Median
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Variance
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Coverage
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {weatherData.data.slice(0, 10).map((point, index) => (
                    <tr key={index}>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {formatDateTime(point.timestamp)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {point.mean.toFixed(2)} {point.units}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {point.median.toFixed(2)} {point.units}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {point.variance.toFixed(2)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {point.coverage_percentage.toFixed(1)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            
            {weatherData.data.length > 10 && (
              <div className="mt-4 text-center">
                <Button variant="outline" size="sm">
                  Show More ({weatherData.data.length - 10} more rows)
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center py-12">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </svg>
            <h3 className="mt-2 text-sm font-medium text-gray-900">No historical data</h3>
            <p className="mt-1 text-sm text-gray-500">Try adjusting your query parameters.</p>
          </div>
        )}
      </div>
    </div>
  );
}
