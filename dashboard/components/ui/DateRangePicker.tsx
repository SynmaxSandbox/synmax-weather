'use client';

import React, { useState } from 'react';
import { cn } from '@/lib/utils';
import { getDateRangePresets } from '@/lib/utils';

export interface DateRange {
  start: Date;
  end: Date;
}

export interface DateRangePickerProps {
  value: DateRange;
  onChange: (range: DateRange) => void;
  className?: string;
  label?: string;
  error?: string;
  presets?: boolean;
}

const DateRangePicker: React.FC<DateRangePickerProps> = ({
  value,
  onChange,
  className,
  label,
  error,
  presets = true,
}) => {
  const [showPresets, setShowPresets] = useState(false);
  const presetsList = getDateRangePresets();

  const handlePresetSelect = (preset: DateRange) => {
    onChange(preset);
    setShowPresets(false);
  };

  const formatDate = (date: Date) => {
    return date.toISOString().split('T')[0];
  };

  const handleStartChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const start = new Date(e.target.value);
    onChange({ start, end: value.end });
  };

  const handleEndChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const end = new Date(e.target.value);
    onChange({ start: value.start, end });
  };

  return (
    <div className={cn('w-full', className)}>
      {label && (
        <label className="block text-sm font-medium text-gray-700 mb-1">
          {label}
        </label>
      )}
      
      <div className="relative">
        <div className="flex items-center space-x-2">
          <div className="flex-1">
            <input
              type="date"
              value={formatDate(value.start)}
              onChange={handleStartChange}
              className={cn(
                'block w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500',
                error && 'border-red-300 focus:border-red-500 focus:ring-red-500'
              )}
            />
          </div>
          
          <span className="text-gray-500 text-sm">to</span>
          
          <div className="flex-1">
            <input
              type="date"
              value={formatDate(value.end)}
              onChange={handleEndChange}
              className={cn(
                'block w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500',
                error && 'border-red-300 focus:border-red-500 focus:ring-red-500'
              )}
            />
          </div>
          
          {presets && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setShowPresets(!showPresets)}
                className="px-3 py-2 text-sm border border-gray-300 rounded-md bg-white hover:bg-gray-50 focus:outline-none focus:ring-1 focus:ring-blue-500"
              >
                Presets
              </button>
              
              {showPresets && (
                <div className="absolute right-0 mt-1 w-48 bg-white border border-gray-300 rounded-md shadow-lg z-10">
                  <div className="py-1">
                    {presetsList.map((preset, index) => (
                      <button
                        key={index}
                        onClick={() => handlePresetSelect(preset)}
                        className="block w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-100"
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
        
        {error && (
          <p className="mt-1 text-sm text-red-600">{error}</p>
        )}
      </div>
    </div>
  );
};

export { DateRangePicker };
