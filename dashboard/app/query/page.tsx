'use client';

import React, { useState } from 'react';
import { useRegions, useSelectedRegions } from '@/hooks/useRegions';
import { useWeatherData, useWeatherQuery, useWeatherVariables, useQueryHistory } from '@/hooks/useWeatherData';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { DateRangePicker } from '@/components/ui/DateRangePicker';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { formatTemperature, formatWindSpeed, formatPrecipitation, formatDateTime } from '@/lib/utils';

export default function QueryBuilderPage() {
  const { data: regions } = useRegions();
  const { selectedRegions, toggleRegion, clearSelection, isSelected } = useSelectedRegions();
  const { query, setRegions, setVariables, setDateRange, setFrequency, isValid } = useWeatherQuery();
  const { addToHistory } = useQueryHistory();
  const { variables, getVariableById } = useWeatherVariables();
  
  const [executedQuery, setExecutedQuery] = useState<any>(null);
  const [isExecuting, setIsExecuting] = useState(false);

  const { data: weatherData, isLoading: weatherLoading } = useWeatherData({
    region_ids: selectedRegions.length > 0 ? selectedRegions : query.region_ids,
    variables: query.variables,
    start_date: query.start_date,
    end_date: query.end_date,
    frequency: query.frequency,
  });

  const variableOptions = variables.map(v => ({ value: v.id, label: v.name }));
  const frequencyOptions = [
    { value: 'hourly', label: 'Hourly' },
    { value: 'daily', label: 'Daily' },
    { value: 'weekly', label: 'Weekly' },
    { value: 'monthly', label: 'Monthly' },
  ];

  const handleExecuteQuery = async () => {
    if (!isValid) return;
    
    setIsExecuting(true);
    try {
      // Update query with selected regions
      setRegions(selectedRegions);
      
      // Add to history
      addToHistory({
        region_ids: selectedRegions,
        variables: query.variables,
        start_date: query.start_date,
        end_date: query.end_date,
        frequency: query.frequency,
      });
      
      setExecutedQuery({
        region_ids: selectedRegions,
        variables: query.variables,
        start_date: query.start_date,
        end_date: query.end_date,
        frequency: query.frequency,
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const estimateDataSize = () => {
    if (!selectedRegions.length || !query.variables.length) return '0 data points';
    
    const days = Math.ceil((new Date(query.end_date).getTime() - new Date(query.start_date).getTime()) / (1000 * 60 * 60 * 24));
    let pointsPerDay = 1;
    
    switch (query.frequency) {
      case 'hourly': pointsPerDay = 24; break;
      case 'daily': pointsPerDay = 1; break;
      case 'weekly': pointsPerDay = 1/7; break;
      case 'monthly': pointsPerDay = 1/30; break;
    }
    
    const totalPoints = Math.ceil(selectedRegions.length * query.variables.length * days * pointsPerDay);
    return `${totalPoints.toLocaleString()} data points (~${Math.ceil(totalPoints * 0.1)} KB)`;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white shadow rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">Advanced Query Builder</h1>
        <p className="text-gray-600">
          Build custom queries to analyze weather data across multiple regions and time periods.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Query Builder */}
        <div className="lg:col-span-2 space-y-6">
          {/* Step 1: Region Selection */}
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Step 1: Select Regions</h2>
            
            {regions && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-gray-600">
                    {selectedRegions.length} region{selectedRegions.length !== 1 ? 's' : ''} selected
                  </p>
                  {selectedRegions.length > 0 && (
                    <Button variant="ghost" size="sm" onClick={clearSelection}>
                      Clear All
                    </Button>
                  )}
                </div>
                
                <div className="grid grid-cols-1 gap-2 max-h-64 overflow-y-auto">
                  {regions.regions.map((region) => (
                    <div
                      key={region.id}
                      className={`p-3 border rounded-lg cursor-pointer transition-colors ${
                        isSelected(region.id)
                          ? 'border-blue-500 bg-blue-50'
                          : 'border-gray-200 hover:border-gray-300'
                      }`}
                      onClick={() => toggleRegion(region.id)}
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <h3 className="text-sm font-medium text-gray-900">{region.name}</h3>
                          <p className="text-xs text-gray-500 capitalize">{region.type.replace('_', ' ')} • {region.country}</p>
                        </div>
                        <div className="text-xs text-gray-500">
                          {region.area ? `${region.area.toLocaleString()} km²` : ''}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Step 2: Variables */}
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Step 2: Select Variables</h2>
            
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                {variables.map((variable) => (
                  <label
                    key={variable.id}
                    className={`p-3 border rounded-lg cursor-pointer transition-colors ${
                      query.variables.includes(variable.id)
                        ? 'border-blue-500 bg-blue-50'
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <div className="flex items-center">
                      <input
                        type="checkbox"
                        checked={query.variables.includes(variable.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setVariables([...query.variables, variable.id]);
                          } else {
                            setVariables(query.variables.filter(v => v !== variable.id));
                          }
                        }}
                        className="mr-3 h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                      />
                      <div>
                        <div className="text-sm font-medium text-gray-900">{variable.name}</div>
                        <div className="text-xs text-gray-500">{variable.units}</div>
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            </div>
          </div>

          {/* Step 3: Date Range & Frequency */}
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Step 3: Date Range & Frequency</h2>
            
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
              <div>
                <Select
                  label="Frequency"
                  options={frequencyOptions}
                  value={query.frequency}
                  onChange={(e) => setFrequency(e.target.value as any)}
                />
              </div>
            </div>
          </div>

          {/* Preview & Execute */}
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Preview & Execute</h2>
            
            <div className="space-y-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <h3 className="text-sm font-medium text-gray-900 mb-2">Query Preview</h3>
                <div className="text-sm text-gray-600 space-y-1">
                  <p><strong>Regions:</strong> {selectedRegions.length} selected</p>
                  <p><strong>Variables:</strong> {query.variables.length} selected</p>
                  <p><strong>Date Range:</strong> {query.start_date} to {query.end_date}</p>
                  <p><strong>Frequency:</strong> {query.frequency}</p>
                  <p><strong>Estimated Size:</strong> {estimateDataSize()}</p>
                </div>
              </div>
              
              <Button
                onClick={handleExecuteQuery}
                disabled={!isValid || selectedRegions.length === 0 || isExecuting}
                loading={isExecuting}
                className="w-full"
              >
                Execute Query
              </Button>
            </div>
          </div>
        </div>

        {/* Results */}
        <div className="space-y-6">
          {/* Query History */}
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Recent Queries</h2>
            <div className="space-y-3">
              <div className="p-3 border border-gray-200 rounded-lg">
                <p className="text-sm font-medium text-gray-900">Houston Temperature (Oct 15-22)</p>
                <p className="text-xs text-gray-500">2 hours ago</p>
              </div>
              <div className="p-3 border border-gray-200 rounded-lg">
                <p className="text-sm font-medium text-gray-900">New York vs Chicago Wind Speed</p>
                <p className="text-xs text-gray-500">Yesterday</p>
              </div>
              <div className="p-3 border border-gray-200 rounded-lg">
                <p className="text-sm font-medium text-gray-900">Texas Regions Precipitation</p>
                <p className="text-xs text-gray-500">3 days ago</p>
              </div>
            </div>
          </div>

          {/* Results */}
          {executedQuery && (
            <div className="bg-white shadow rounded-lg p-6">
              <h2 className="text-lg font-medium text-gray-900 mb-4">Query Results</h2>
              
              {weatherLoading ? (
                <div className="flex items-center justify-center h-32">
                  <LoadingSpinner size="lg" />
                </div>
              ) : weatherData && weatherData.data.length > 0 ? (
                <div className="space-y-4">
                  <div className="bg-gray-50 p-4 rounded-lg">
                    <h3 className="text-sm font-medium text-gray-900 mb-2">Summary</h3>
                    <div className="text-sm text-gray-600 space-y-1">
                      <p><strong>Data Points:</strong> {weatherData.summary.total_data_points || weatherData.data.length}</p>
                      <p><strong>Timestamps:</strong> {weatherData.summary.total_timestamps}</p>
                      <p><strong>Coverage:</strong> {weatherData.summary.data_coverage?.toFixed(1) || 'N/A'}%</p>
                      <p><strong>Variables:</strong> {weatherData.summary.variables_processed?.join(', ') || weatherData.summary.variables?.join(', ') || 'N/A'}</p>
                    </div>
                  </div>
                  
                  <div className="space-y-2">
                    <h3 className="text-sm font-medium text-gray-900">Sample Data</h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full text-xs">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-2 py-1 text-left">Time</th>
                            <th className="px-2 py-1 text-left">Variable</th>
                            <th className="px-2 py-1 text-left">Mean</th>
                            <th className="px-2 py-1 text-left">Coverage</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200">
                          {weatherData.data.slice(0, 5).map((point, index) => (
                            <tr key={index}>
                              <td className="px-2 py-1">{formatDateTime(point.timestamp).split(',')[0]}</td>
                              <td className="px-2 py-1">{point.variable}</td>
                              <td className="px-2 py-1">{point.mean.toFixed(1)} {point.units}</td>
                              <td className="px-2 py-1">{point.coverage_percentage.toFixed(0)}%</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                  
                  <div className="flex space-x-2">
                    <Button variant="outline" size="sm" className="flex-1">
                      Export CSV
                    </Button>
                    <Button variant="outline" size="sm" className="flex-1">
                      Export JSON
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="text-center py-8">
                  <svg className="mx-auto h-8 w-8 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                  </svg>
                  <h3 className="mt-2 text-sm font-medium text-gray-900">No results</h3>
                  <p className="mt-1 text-sm text-gray-500">Try adjusting your query parameters.</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
