'use client';

import React from 'react';
import Link from 'next/link';
import { useRegions, useRegionStatistics } from '@/hooks/useRegions';
import { useCurrentConditions } from '@/hooks/useWeatherData';
import { useWeatherQuery } from '@/hooks/useWeatherData';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { DateRangePicker } from '@/components/ui/DateRangePicker';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { formatTemperature, formatWindSpeed, formatPrecipitation, formatHumidity } from '@/lib/utils';

export default function HomePage() {
  const { data: stats, isLoading: statsLoading } = useRegionStatistics();
  const { data: regions, isLoading: regionsLoading } = useRegions();
  const { query, setRegions, setVariables, setDateRange, isValid } = useWeatherQuery();

  // Featured regions (first 4 regions)
  const featuredRegions = regions?.regions.slice(0, 4) || [];

  const handleQuickQuery = () => {
    if (isValid) {
      // Navigate to query results page
      window.location.href = `/query?regions=${query.region_ids.join(',')}&variables=${query.variables.join(',')}&start=${query.start_date}&end=${query.end_date}&frequency=${query.frequency}`;
    }
  };

  const StatCard = ({ title, value, subtitle, icon }: {
    title: string;
    value: string | number;
    subtitle?: string;
    icon?: React.ReactNode;
  }) => (
    <div className="bg-white overflow-hidden shadow rounded-lg">
      <div className="p-5">
        <div className="flex items-center">
          <div className="flex-shrink-0">
            {icon}
          </div>
          <div className="ml-5 w-0 flex-1">
            <dl>
              <dt className="text-sm font-medium text-gray-500 truncate">{title}</dt>
              <dd className="text-lg font-medium text-gray-900">{value}</dd>
              {subtitle && (
                <dd className="text-sm text-gray-500">{subtitle}</dd>
              )}
            </dl>
          </div>
        </div>
      </div>
    </div>
  );

  const RegionCard = ({ region }: { region: any }) => {
    const { data: conditions, isLoading } = useCurrentConditions(region.id);
    
    return (
      <div className="bg-white overflow-hidden shadow rounded-lg hover:shadow-md transition-shadow">
        <div className="p-5">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-medium text-gray-900">{region.name}</h3>
              <p className="text-sm text-gray-500 capitalize">{region.type.replace('_', ' ')}</p>
              <p className="text-sm text-gray-500">{region.country}</p>
            </div>
            <div className="text-right">
              {isLoading ? (
                <LoadingSpinner size="sm" />
              ) : conditions ? (
                <div>
                  <div className="text-2xl font-bold text-gray-900">
                    {formatTemperature(conditions.temperature?.value || 0, conditions.temperature?.units || 'F')}
                  </div>
                  <div className="text-sm text-gray-500">
                    {conditions.wind_speed && formatWindSpeed(conditions.wind_speed.value, conditions.wind_speed.units)}
                  </div>
                </div>
              ) : (
                <div className="text-sm text-gray-400">No data</div>
              )}
            </div>
          </div>
          <div className="mt-4">
            <Link href={`/regions/${region.id}`}>
              <Button variant="outline" size="sm" className="w-full">
                View Details
              </Button>
            </Link>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Welcome Section */}
      <div className="bg-white shadow rounded-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">
          Welcome to Weather Dashboard
        </h1>
        <p className="text-gray-600">
          Explore weather data across different regions and time periods. Get insights into temperature, wind, precipitation, and more.
        </p>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Regions"
          value={statsLoading ? '...' : stats?.total_regions || 0}
          icon={
            <svg className="h-6 w-6 text-blue-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          }
        />
        <StatCard
          title="Data Coverage"
          value="98.2%"
          subtitle="Last updated 2 min ago"
          icon={
            <svg className="h-6 w-6 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
        <StatCard
          title="Active Connections"
          value="12.5K"
          subtitle="Real-time updates"
          icon={
            <svg className="h-6 w-6 text-purple-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          }
        />
        <StatCard
          title="Last Update"
          value="2 min ago"
          subtitle="All systems operational"
          icon={
            <svg className="h-6 w-6 text-yellow-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
      </div>

      {/* Quick Query Builder */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Quick Query Builder</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Select
              label="Select Region"
              placeholder="Choose a region..."
              options={regions?.regions.map(r => ({ value: r.id, label: r.name })) || []}
              value={query.region_ids[0] || ''}
              onChange={(e) => setRegions(e.target.value ? [e.target.value] : [])}
            />
          </div>
          <div>
            <Select
              label="Variable"
              placeholder="Choose variable..."
              options={[
                { value: 'temperature', label: 'Temperature' },
                { value: 'wind_speed', label: 'Wind Speed' },
                { value: 'precipitation', label: 'Precipitation' },
                { value: 'humidity', label: 'Humidity' },
              ]}
              value={query.variables[0] || ''}
              onChange={(e) => setVariables(e.target.value ? [e.target.value] : [])}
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
          <div className="flex items-end">
            <Button
              onClick={handleQuickQuery}
              disabled={!isValid}
              className="w-full"
            >
              Query Data
            </Button>
          </div>
        </div>
      </div>

      {/* Featured Regions */}
      <div>
        <h2 className="text-lg font-medium text-gray-900 mb-4">Featured Regions</h2>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {regionsLoading ? (
            Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="bg-white overflow-hidden shadow rounded-lg p-5">
                <div className="animate-pulse">
                  <div className="h-4 bg-gray-200 rounded w-3/4 mb-2"></div>
                  <div className="h-3 bg-gray-200 rounded w-1/2 mb-4"></div>
                  <div className="h-8 bg-gray-200 rounded"></div>
                </div>
              </div>
            ))
          ) : (
            featuredRegions.map((region) => (
              <RegionCard key={region.id} region={region} />
            ))
          )}
        </div>
      </div>

      {/* Recent Queries */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-4">Recent Queries</h2>
        <div className="space-y-3">
          <div className="flex items-center justify-between py-2 border-b border-gray-200">
            <div>
              <p className="text-sm font-medium text-gray-900">Houston Temperature (Oct 15-22)</p>
              <p className="text-sm text-gray-500">2 hours ago</p>
            </div>
            <Button variant="ghost" size="sm">
              Re-run
            </Button>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-gray-200">
            <div>
              <p className="text-sm font-medium text-gray-900">New York vs Chicago Wind Speed</p>
              <p className="text-sm text-gray-500">Yesterday</p>
            </div>
            <Button variant="ghost" size="sm">
              Re-run
            </Button>
          </div>
          <div className="flex items-center justify-between py-2">
            <div>
              <p className="text-sm font-medium text-gray-900">Texas Regions Precipitation</p>
              <p className="text-sm text-gray-500">3 days ago</p>
            </div>
            <Button variant="ghost" size="sm">
              Re-run
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}