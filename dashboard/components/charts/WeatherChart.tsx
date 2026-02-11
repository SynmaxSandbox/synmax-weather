'use client';

import React from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Area,
  AreaChart,
  ComposedChart,
  Bar,
} from 'recharts';
import { WeatherDataPoint } from '@/types/weather';
import { format, parseISO } from 'date-fns';

interface WeatherChartProps {
  data: WeatherDataPoint[];
  variable: string;
  title?: string;
  chartType?: 'line' | 'area' | 'bar';
  showVariance?: boolean;
  height?: number;
}

const VARIABLE_CONFIG: Record<string, { color: string; label: string; unit: string }> = {
  temperature: { color: '#ef4444', label: 'Temperature', unit: '°F' },
  wind_speed: { color: '#3b82f6', label: 'Wind Speed', unit: 'mph' },
  wind_direction: { color: '#8b5cf6', label: 'Wind Direction', unit: '°' },
  precipitation: { color: '#06b6d4', label: 'Precipitation', unit: 'in' },
  humidity: { color: '#10b981', label: 'Humidity', unit: '%' },
  pressure: { color: '#f59e0b', label: 'Pressure', unit: 'hPa' },
  cloud_cover: { color: '#6b7280', label: 'Cloud Cover', unit: '%' },
};

function formatTimestamp(timestamp: string, frequency: string = 'hourly'): string {
  try {
    const date = parseISO(timestamp);
    if (frequency === 'daily' || frequency === '1D') {
      return format(date, 'MMM d');
    }
    return format(date, 'MMM d HH:mm');
  } catch {
    return timestamp;
  }
}

export function WeatherChart({
  data,
  variable,
  title,
  chartType = 'line',
  showVariance = false,
  height = 300,
}: WeatherChartProps) {
  const config = VARIABLE_CONFIG[variable] || { color: '#3b82f6', label: variable, unit: '' };

  // Transform data for the chart
  const chartData = data.map((point) => ({
    timestamp: point.timestamp,
    formattedTime: formatTimestamp(point.timestamp),
    mean: point.mean,
    median: point.median,
    variance: point.variance,
    coverage: point.coverage_percentage,
    units: point.units || config.unit,
  }));

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <div className="bg-white border border-gray-200 rounded-lg shadow-lg p-3">
          <p className="font-medium text-gray-900">{data.formattedTime}</p>
          <div className="mt-1 space-y-1">
            <p className="text-sm">
              <span className="text-gray-500">Mean:</span>{' '}
              <span className="font-medium">{data.mean?.toFixed(2)} {data.units}</span>
            </p>
            <p className="text-sm">
              <span className="text-gray-500">Median:</span>{' '}
              <span className="font-medium">{data.median?.toFixed(2)} {data.units}</span>
            </p>
            {showVariance && (
              <p className="text-sm">
                <span className="text-gray-500">Variance:</span>{' '}
                <span className="font-medium">{data.variance?.toFixed(2)}</span>
              </p>
            )}
            <p className="text-sm">
              <span className="text-gray-500">Coverage:</span>{' '}
              <span className="font-medium">{data.coverage?.toFixed(1)}%</span>
            </p>
          </div>
        </div>
      );
    }
    return null;
  };

  if (chartData.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg">
        <p className="text-gray-500">No data available</p>
      </div>
    );
  }

  const commonProps = {
    data: chartData,
    margin: { top: 10, right: 30, left: 0, bottom: 0 },
  };

  return (
    <div className="w-full">
      {title && (
        <h3 className="text-lg font-medium text-gray-900 mb-4">{title}</h3>
      )}
      <ResponsiveContainer width="100%" height={height}>
        {chartType === 'area' ? (
          <AreaChart {...commonProps}>
            <defs>
              <linearGradient id={`gradient-${variable}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={config.color} stopOpacity={0.3} />
                <stop offset="95%" stopColor={config.color} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey="formattedTime"
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
            />
            <YAxis
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
              tickFormatter={(value) => `${value}`}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend />
            <Area
              type="monotone"
              dataKey="mean"
              name={`${config.label} (Mean)`}
              stroke={config.color}
              fill={`url(#gradient-${variable})`}
              strokeWidth={2}
            />
          </AreaChart>
        ) : chartType === 'bar' ? (
          <ComposedChart {...commonProps}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey="formattedTime"
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
            />
            <YAxis
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend />
            <Bar
              dataKey="mean"
              name={`${config.label} (Mean)`}
              fill={config.color}
              opacity={0.8}
            />
          </ComposedChart>
        ) : (
          <LineChart {...commonProps}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey="formattedTime"
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
            />
            <YAxis
              tick={{ fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: '#e5e7eb' }}
              tickFormatter={(value) => `${value}`}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend />
            <Line
              type="monotone"
              dataKey="mean"
              name={`${config.label} (Mean)`}
              stroke={config.color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="median"
              name={`${config.label} (Median)`}
              stroke={config.color}
              strokeWidth={2}
              strokeDasharray="5 5"
              dot={false}
              opacity={0.6}
            />
          </LineChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

// Multi-variable chart for comparing different metrics
interface MultiVariableChartProps {
  data: WeatherDataPoint[];
  height?: number;
}

export function MultiVariableChart({ data, height = 400 }: MultiVariableChartProps) {
  // Group data by timestamp
  const groupedData = data.reduce((acc, point) => {
    const existing = acc.find(d => d.timestamp === point.timestamp);
    if (existing) {
      existing[point.variable] = point.mean;
    } else {
      acc.push({
        timestamp: point.timestamp,
        formattedTime: formatTimestamp(point.timestamp),
        [point.variable]: point.mean,
      });
    }
    return acc;
  }, [] as any[]);

  // Get unique variables
  const variables = [...new Set(data.map(d => d.variable))];

  if (groupedData.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg">
        <p className="text-gray-500">No data available</p>
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={groupedData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
        <XAxis
          dataKey="formattedTime"
          tick={{ fontSize: 12 }}
          tickLine={false}
          axisLine={{ stroke: '#e5e7eb' }}
        />
        <YAxis
          tick={{ fontSize: 12 }}
          tickLine={false}
          axisLine={{ stroke: '#e5e7eb' }}
        />
        <Tooltip />
        <Legend />
        {variables.map((variable) => {
          const config = VARIABLE_CONFIG[variable] || { color: '#3b82f6', label: variable };
          return (
            <Line
              key={variable}
              type="monotone"
              dataKey={variable}
              name={config.label}
              stroke={config.color}
              strokeWidth={2}
              dot={false}
            />
          );
        })}
      </LineChart>
    </ResponsiveContainer>
  );
}

export default WeatherChart;
