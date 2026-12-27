import React, { createContext, useContext, useState } from 'react';
import type { DateRangeValue, UserPreferences } from '@/types/climate';

interface DashboardContextValue {
  dateRange: DateRangeValue;
  setDateRange: (range: DateRangeValue) => void;
  preferences: UserPreferences;
  updatePreferences: (patch: Partial<UserPreferences>) => void;
  searchQuery: string;
  setSearchQuery: (q: string) => void;
}

const DEFAULT_DATE_RANGE: DateRangeValue = {
  startDate: '2021-01-01',
  endDate: '2026-12-18',
  preset: 'annual',
};

const DEFAULT_PREFERENCES: UserPreferences = {
  compactDensity: false,
  animationsEnabled: true,
  enable3DEarth: true,
  unit: 'mm',
};

const DashboardContext = createContext<DashboardContextValue | null>(null);

export function DashboardPreferencesProvider({ children }: { children: React.ReactNode }) {
  const [dateRange, setDateRange] = useState<DateRangeValue>(DEFAULT_DATE_RANGE);
  const [preferences, setPreferences] = useState<UserPreferences>(DEFAULT_PREFERENCES);
  const [searchQuery, setSearchQuery] = useState('');

  const updatePreferences = (patch: Partial<UserPreferences>) => {
    setPreferences((prev) => ({ ...prev, ...patch }));
  };

  return (
    <DashboardContext.Provider
      value={{
        dateRange,
        setDateRange,
        preferences,
        updatePreferences,
        searchQuery,
        setSearchQuery,
      }}
    >
      {children}
    </DashboardContext.Provider>
  );
}

export function useDashboardPreferences() {
  const ctx = useContext(DashboardContext);
  if (!ctx) {
    throw new Error('useDashboardPreferences must be used within DashboardPreferencesProvider');
  }
  return ctx;
}
