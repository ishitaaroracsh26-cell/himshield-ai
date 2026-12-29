import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/context/AuthContext'
import { RealtimeProvider } from '@/context/RealtimeContext'
import { FilterProvider } from '@/context/FilterContext'
import { AppShell } from '@/components/layout/AppShell'
import { CommandCenterPage } from '@/pages/CommandCenterPage'
import { GisMapPage } from '@/pages/GisMapPage'
import { CorridorsPage } from '@/pages/CorridorsPage'
import { WeatherPage } from '@/pages/WeatherPage'
import { DistrictsPage } from '@/pages/DistrictsPage'
import { DistrictDetailPage } from '@/pages/DistrictDetailPage'
import { IncidentsPage } from '@/pages/IncidentsPage'
import { AlertsPage } from '@/pages/AlertsPage'
import { CopilotPage } from '@/pages/CopilotPage'
import { DataSourcesPage } from '@/pages/DataSourcesPage'
import { AdminPage } from '@/pages/AdminPage'
import { AuthPage } from '@/pages/AuthPage'

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <RealtimeProvider>
          <FilterProvider>
            <AppShell>
              <Routes>
                <Route path="/" element={<CommandCenterPage />} />
                <Route path="/map" element={<GisMapPage />} />
                <Route path="/corridors" element={<CorridorsPage />} />
                <Route path="/weather" element={<WeatherPage />} />
                <Route path="/districts" element={<DistrictsPage />} />
                <Route path="/districts/:districtId" element={<DistrictDetailPage />} />
                <Route path="/incidents" element={<IncidentsPage />} />
                <Route path="/alerts" element={<AlertsPage />} />
                <Route path="/copilot" element={<CopilotPage />} />
                <Route path="/sources" element={<DataSourcesPage />} />
                <Route path="/admin" element={<AdminPage />} />
                <Route path="/auth" element={<AuthPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </AppShell>
          </FilterProvider>
        </RealtimeProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
